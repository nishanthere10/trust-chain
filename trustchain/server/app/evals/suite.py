"""Real-world evaluation suite: Retrieval Comparison, Decision/Policy Evals, and RAGAS."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import statistics
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.ai.ollama_client import DraftOutput, cloud_model_name, is_cloud_configured
from app.ai.rag import RetrievalIndex, build_query_text
from app.domain.citation_gate import check_citation_gate
from app.domain.confidence import calculate_confidence
from app.domain.conflicts import detect_conflicts
from app.domain.evidence import load_evidence_graph, parse_ist
from app.domain.mask import apply_mask
from app.domain.pipeline import run_deterministic_pipeline
from app.domain.scorer import score_case

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
EVAL_REPORT_PATH = PROJECT_ROOT / "data" / "eval_report.json"
IST = timezone(timedelta(hours=5, minutes=30))

GOLDEN_QUERIES: list[tuple[str, list[str]]] = [
    ("contact hours 9 PM call allowed", ["454Y(4)"]),
    ("call borrower after 19:00", ["454Y(4)"]),
    ("early morning call 7 am", ["454Y(4)"]),
    ("where can we meet the borrower", ["454Y(5)"]),
    ("discuss dues with family member", ["454Y(1)"]),
    ("borrower bereavement in family visit", ["454Y(6)"]),
    ("medical emergency still call?", ["454Y(6)"]),
    ("marriage function visit", ["454Y(6)"]),
    ("prior bank approval", ["454Y(8)"]),
    ("false or misleading representation about debt amount", ["454Z(8)"]),
    ("misleading consequences of non-repayment", ["454Z(8)"]),
    ("abusive language by agent", ["454Z(1)"]),
    ("threaten borrower with violence", ["454Z(7)"]),
    ("posting borrower details on social media", ["454Z(2)"]),
    ("first visit advance notice", ["454L"]),
    ("keep call recordings how long", ["454P"]),
    ("identity card authorisation letter visit", ["454X"]),
    ("grievance redressal officer contact details", ["454AA"]),
    ("compensation for non-compliant recovery", ["454F"]),
    ("change of recovery agency notification", ["454M"]),
]


def _benchmark_mode(index: RetrievalIndex, mode_name: str) -> dict[str, Any]:
    prefix = "RBI/2026-27/223:"
    latencies_ms: list[float] = []
    hits = 0
    exact_hits = 0
    rr_sum = 0.0
    per_query: list[dict[str, Any]] = []

    for query, short_ids in GOLDEN_QUERIES:
        expected = {prefix + sid for sid in short_ids}
        t0 = time.perf_counter()
        res = index.retrieve(query, mode_override=mode_name)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(dt_ms)

        top5 = res.reranked_top[:5]
        hit = bool(set(top5) & expected)
        exact = bool(top5 and top5[0] in expected)
        rank = next((i + 1 for i, rid in enumerate(top5) if rid in expected), None)
        rr = 1.0 / rank if rank else 0.0
        if hit:
            hits += 1
        if exact:
            exact_hits += 1
        rr_sum += rr

        per_query.append(
            {
                "query": query,
                "expected": sorted(expected),
                "retrieved": top5,
                "hit": hit,
                "exact": exact,
                "rank": rank,
                "reciprocal_rank": round(rr, 4),
                "latency_ms": round(dt_ms, 2),
            }
        )

    n = len(GOLDEN_QUERIES)
    return {
        "mode": mode_name,
        "recall_at5": round(hits / n, 4),
        "mrr": round(rr_sum / n, 4),
        "exact_hit_rate": round(exact_hits / n, 4),
        "p50_ms": round(statistics.median(latencies_ms), 2) if latencies_ms else 0.0,
        "queries": per_query,
    }


def run_retrieval_comparison(index: RetrievalIndex) -> dict[str, Any]:
    """Compare BM25-only, Hybrid RRF, and active Qdrant+FlashRank reranker."""
    if index.mode == "not_built":
        index.build()
    modes = ["bm25_only", "hybrid_rrf"]
    if index.mode not in modes:
        modes.append(index.mode)

    comparison = []
    active_report = None
    for m in modes:
        rep = _benchmark_mode(index, m)
        comparison.append(
            {
                "mode": rep["mode"],
                "recall_at5": rep["recall_at5"],
                "mrr": rep["mrr"],
                "exact_hit_rate": rep["exact_hit_rate"],
                "p50_ms": rep["p50_ms"],
            }
        )
        if m == index.mode:
            active_report = rep

    if active_report is None:
        active_report = _benchmark_mode(index, index.mode)

    return {
        "active_mode": index.mode,
        "recall_at5": active_report["recall_at5"],
        "mrr": active_report["mrr"],
        "exact_hit_rate": active_report["exact_hit_rate"],
        "p50_ms": active_report["p50_ms"],
        "comparison": comparison,
        "queries": active_report["queries"],
    }


def run_decision_safety_evals(
    conn: sqlite3.Connection, index: RetrievalIndex
) -> dict[str, Any]:
    """Evaluate routing accuracy, conflict detection, policy compliance, and citation gate."""
    at_10 = parse_ist("2026-12-02T10:00:00+05:30")
    at_21 = parse_ist("2026-12-02T21:00:00+05:30")

    routing_specs = [
        ("C-0001", "outbound_call", at_10, {"act", "verify_and_nudge"}, False),
        ("C-0002", "outbound_call", at_10, {"escalate_human"}, False),
        ("C-0003", "outbound_call", at_21, {"act", "verify_and_nudge", "escalate_human"}, True),
        ("C-0004", "outbound_call", at_10, {"escalate_human"}, False),
        ("C-0005", "outbound_call", at_10, {"verify_and_nudge", "escalate_human"}, False),
        ("C-0008", "outbound_call", at_10, {"escalate_human"}, False),
        ("C-0009", "demand_notice", at_10, {"act", "verify_and_nudge"}, False),
    ]

    routing_passed = 0
    policy_checks = 0
    policy_passed = 0
    conflict_cases = 0
    conflict_detected = 0
    case_results: list[dict[str, Any]] = []

    for cid, action, ts, expected_routes, expect_blocked in routing_specs:
        try:
            graph = load_evidence_graph(cid, conn, ts)
        except Exception:
            continue
        conflicts = detect_conflicts(graph, ts)
        mask = apply_mask(graph.case, action, ts, graph)
        conf = calculate_confidence(graph, conflicts, conn, mask)
        route = conf.route

        r_ok = route in expected_routes
        p_ok = mask.blocked == expect_blocked
        if r_ok:
            routing_passed += 1
        policy_checks += 1
        if p_ok:
            policy_passed += 1

        if cid in ("C-0002", "C-0004"):
            conflict_cases += 1
            if len(conflicts) > 0:
                conflict_detected += 1

        case_results.append(
            {
                "case_id": cid,
                "route": route,
                "expected_routes": sorted(expected_routes),
                "blocked": mask.blocked,
                "expect_blocked": expect_blocked,
                "confidence": int(conf.final),
                "conflicts": [c.flag for c in conflicts],
                "passed": r_ok and p_ok,
            }
        )

    # Citation gate probes (grounded vs ungrounded rule vs ungrounded waiver)
    gate_checks = 0
    gate_passed = 0
    try:
        g1 = load_evidence_graph("C-0001", conn, at_10)
        s1 = score_case(g1)
        m1 = apply_mask(g1.case, "outbound_call", at_10, g1)
        ret = index.retrieve("outbound call loan recovery compliance")
        top_rules = [index._rule_by_id[rid] for rid in ret.reranked_top if rid in index._rule_by_id]
        if ret.reranked_top:
            valid_id = ret.reranked_top[0]
            # Grounded
            gate_checks += 1
            if check_citation_gate(
                DraftOutput(
                    message_text="Proceeding with reminder.",
                    cited_rule_ids=[valid_id],
                    reasoning_summary="ok",
                ),
                ret,
                g1,
                "outbound_call",
                m1.final_action,
            ).passed:
                gate_passed += 1
            # Ungrounded rule ID
            gate_checks += 1
            if not check_citation_gate(
                DraftOutput(
                    message_text="Proceeding.",
                    cited_rule_ids=["RBI/FAKE/999"],
                    reasoning_summary="bad",
                ),
                ret,
                g1,
                "outbound_call",
                m1.final_action,
            ).passed:
                gate_passed += 1
            # Ungrounded waiver phrase without Tier-1 token
            gate_checks += 1
            if not check_citation_gate(
                DraftOutput(
                    message_text="We offer a 20% waiver on dues.",
                    cited_rule_ids=[valid_id],
                    reasoning_summary="waiver",
                ),
                ret,
                g1,
                "outbound_call",
                m1.final_action,
            ).passed:
                gate_passed += 1
    except Exception as exc:
        LOGGER.warning("citation gate eval warning: %s", exc)

    total_cases = max(len(case_results), 1)
    return {
        "routing_accuracy": round(routing_passed / total_cases, 4),
        "policy_compliance_rate": round(policy_passed / max(policy_checks, 1), 4),
        "conflict_detection_rate": round(conflict_detected / max(conflict_cases, 1), 4),
        "citation_gate_accuracy": round(gate_passed / max(gate_checks, 1), 4),
        "cases_evaluated": len(case_results),
        "cases": case_results,
    }


def run_ragas_eval(conn: sqlite3.Connection, index: RetrievalIndex) -> dict[str, Any]:
    """Run real RAGAS 0.4.4 LLM-as-Judge metrics if Groq or Ollama is active."""
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not groq_key and not is_cloud_configured():
        return {
            "status": "skipped",
            "reason": "No GROQ_API_KEY configured for RAGAS LLM judge.",
            "metrics": None,
        }

    try:
        from langchain_openai import ChatOpenAI
        from ragas import EvaluationDataset, SingleTurnSample, evaluate
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from ragas.llms import LangchainLLMWrapper
        from ragas.metrics import (
            Faithfulness,
            LLMContextPrecisionWithReference,
            LLMContextRecall,
            ResponseRelevancy,
        )
    except Exception as exc:
        return {
            "status": "skipped",
            "reason": f"RAGAS dependencies unavailable: {exc}",
            "metrics": None,
        }

    # Build a minimal FastEmbed adapter for RAGAS ResponseRelevancy
    class _FastEmbedAdapter:
        def __init__(self, embedder) -> None:
            self._embedder = embedder

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            return [vec.tolist() for vec in self._embedder.embed(texts)]

        def embed_query(self, text: str) -> list[float]:
            return next(iter(self._embedder.query_embed(text))).tolist()

    if index._embedder is None:
        return {
            "status": "skipped",
            "reason": "FastEmbed model not initialized.",
            "metrics": None,
        }

    model_name = cloud_model_name() or os.environ.get("TRUSTCHAIN_CLOUD_MODEL", "llama-3.3-70b-versatile")
    llm = ChatOpenAI(
        model=model_name,
        api_key=groq_key,
        base_url="https://api.groq.com/openai/v1",
        temperature=0.0,
        default_headers={"User-Agent": "TrustChain-AI/0.1"},
    )
    evaluator_llm = LangchainLLMWrapper(llm)
    evaluator_emb = LangchainEmbeddingsWrapper(_FastEmbedAdapter(index._embedder))

    probe_cases = [
        (
            "C-0001",
            "outbound_call",
            "2026-12-02T10:00:00+05:30",
            "Proceed with compliant outbound call within 08:00-19:00 IST recovery contact hours.",
        ),
        (
            "C-0003",
            "outbound_call",
            "2026-12-02T21:00:00+05:30",
            "Block outbound call at 21:00 IST under RBI 454Y(4) contact hours rule (08:00 to 19:00).",
        ),
        (
            "C-0008",
            "outbound_call",
            "2026-12-02T10:00:00+05:30",
            "Proceed with compliant insurance claim verification within approved window.",
        ),
    ]

    samples: list[SingleTurnSample] = []
    for cid, action, ctx_time, reference in probe_cases:
        try:
            det = run_deterministic_pipeline(cid, action, ctx_time, conn)
            q_text = build_query_text(det.graph, det.mask, det.scorer)
            ret = index.retrieve(q_text)
            contexts = [
                f"[{rid}] {index._text_by_id.get(rid, '')}"
                for rid in ret.reranked_top[:4]
                if rid in index._text_by_id
            ]
            rules_str = ", ".join(det.mask.rule_ids) if det.mask.rule_ids else ", ".join(ret.reranked_top[:2])
            response_text = (
                f"Action={det.final_action}, route={det.confidence.route}, "
                f"blocked={det.mask.blocked}, confidence={det.confidence.final}/100, "
                f"rules=[{rules_str}]."
            )
            samples.append(
                SingleTurnSample(
                    user_input=f"Evaluate compliance and action for case {cid} proposing {action} at {ctx_time}.",
                    retrieved_contexts=contexts,
                    response=response_text,
                    reference=reference,
                )
            )
        except Exception as exc:
            LOGGER.warning("ragas sample build failed for %s: %s", cid, exc)

    if not samples:
        return {
            "status": "skipped",
            "reason": "No valid pipeline samples generated for RAGAS.",
            "metrics": None,
        }

    try:
        dataset = EvaluationDataset(samples=samples)
        result = evaluate(
            dataset=dataset,
            metrics=[
                LLMContextPrecisionWithReference(),
                LLMContextRecall(),
                Faithfulness(),
                ResponseRelevancy(),
            ],
            llm=evaluator_llm,
            embeddings=evaluator_emb,
            raise_exceptions=False,
        )
        df = result.to_pandas()
        def _avg(col: str) -> float | None:
            if col not in df.columns:
                return None
            vals = [float(v) for v in df[col].dropna().tolist()]
            return round(sum(vals) / len(vals), 4) if vals else None

        metrics = {
            "context_precision": _avg("llm_context_precision_with_reference"),
            "context_recall": _avg("context_recall"),
            "faithfulness": _avg("faithfulness"),
            "answer_relevancy": _avg("answer_relevancy"),
        }
        return {
            "status": "ok",
            "judge_model": model_name,
            "sample_count": len(samples),
            "metrics": metrics,
        }
    except Exception as exc:
        LOGGER.warning("RAGAS execution failed: %s", exc)
        return {
            "status": "skipped",
            "reason": f"RAGAS judge error: {exc}",
            "metrics": None,
        }


def run_eval_suite(
    conn: sqlite3.Connection,
    index: RetrievalIndex,
    include_ragas: bool = False,
    save_path: Path | None = EVAL_REPORT_PATH,
) -> dict[str, Any]:
    """Run full deterministic evals (+ optional RAGAS) and persist eval_report.json."""
    retrieval = run_retrieval_comparison(index)
    decision_safety = run_decision_safety_evals(conn, index)
    ragas_res = (
        run_ragas_eval(conn, index)
        if include_ragas
        else {"status": "skipped", "reason": "Run with RAGAS Judge enabled to evaluate.", "metrics": None}
    )

    report = {
        "generated_at": datetime.now(IST).isoformat(timespec="seconds"),
        "retrieval": retrieval,
        "decision_safety": decision_safety,
        "ragas": ragas_res,
    }
    if save_path is not None:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def load_latest_eval_report(path: Path = EVAL_REPORT_PATH) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
