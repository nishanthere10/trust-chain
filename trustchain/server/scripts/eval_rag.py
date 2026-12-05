#!/usr/bin/env python3
"""Run the 20-query golden set + deterministic safety & optional RAGAS evals.

GATE: recall_at5 == 1.0 -> else exit 1 with failing queries printed.
Writes data/rag_eval.json and data/eval_report.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ragas", action="store_true", help="Run RAGAS LLM-as-Judge evals")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))

    from app.ai.rag import RetrievalIndex
    from app.db import get_conn, init_db
    from app.evals.suite import run_eval_suite

    init_db()
    conn = get_conn()
    index = RetrievalIndex(qdrant_path=":memory:")
    index.build()
    try:
        report = run_eval_suite(conn, index, include_ragas=args.ragas)
    finally:
        index.close()
        conn.close()

    retrieval = report["retrieval"]
    safety = report["decision_safety"]
    recall_at5 = retrieval["recall_at5"]
    mrr = retrieval["mrr"]
    exact_hit_rate = retrieval["exact_hit_rate"]

    if recall_at5 < 1.0:
        print("GATE FAILED: recall@5 < 1.0", file=sys.stderr)
        for q in retrieval["queries"]:
            if not q["hit"]:
                print(f"  FAIL: '{q['query']}' expected={q['expected']} got={q['retrieved']}", file=sys.stderr)
        return 1

    print(f"GATE PASSED: recall@5 = {recall_at5}")
    print(f"MRR = {mrr:.4f}")
    print(f"Exact hit rate = {exact_hit_rate:.4f}")
    print(
        f"Decision safety: routing={safety['routing_accuracy']:.4f} "
        f"policy={safety['policy_compliance_rate']:.4f} "
        f"gate={safety['citation_gate_accuracy']:.4f}"
    )

    rag_eval_path = root / "data" / "rag_eval.json"
    rag_eval_path.parent.mkdir(parents=True, exist_ok=True)
    rag_eval_path.write_text(
        json.dumps(
            {
                "recall_at5": recall_at5,
                "mrr": mrr,
                "exact_hit_rate": exact_hit_rate,
                "queries": retrieval["queries"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {rag_eval_path}")
    print(f"RAGAS: {report['ragas']['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
