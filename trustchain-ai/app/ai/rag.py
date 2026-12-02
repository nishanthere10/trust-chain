"""Hybrid retrieval over the 26-rule corpus: bm25s + FastEmbed + RRF.

Phase A is RRF-only (design.md §4.1). FlashRank and the policy reranker are V2
and must not appear here. Fallbacks: ``bm25_only`` when dense fails,
``keyword_only`` when bm25s is unavailable too.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from app.domain.evidence import EvidenceGraph

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CORPUS_PATH = PROJECT_ROOT / "data" / "rbi_guidelines.json"
CACHE_DIR = PROJECT_ROOT / ".cache" / "fastembed"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"

RRF_K = 60
SPARSE_TOP = 10
DENSE_TOP = 10
FINAL_TOP = 5

WORD_RE = re.compile(r"[a-z0-9]+(?:\([0-9]+\))?")
ACTION_PHRASE = {
    "outbound_call": "outbound call",
    "whatsapp_message": "whatsapp message",
    "sms": "sms message",
    "email": "email",
    "in_person_visit": "in person visit",
    "demand_notice": "demand notice",
    "human_review": "human review",
    "no_action": "no action",
}


@dataclass
class RetrievalResult:
    mode: str
    sparse_top: list[str] = field(default_factory=list)
    dense_top: list[str] = field(default_factory=list)
    fused_top: list[str] = field(default_factory=list)
    reranked_top: list[str] = field(default_factory=list)
    scores: dict[str, float] = field(default_factory=dict)


def _tokens(text: str) -> list[str]:
    return WORD_RE.findall(text.lower())


class RetrievalIndex:
    """Built once at startup; single-process app, no locking needed."""

    def __init__(self, corpus_path: Path = CORPUS_PATH) -> None:
        self.corpus_path = corpus_path
        self.rules: list[dict] = []
        self.rule_ids: list[str] = []
        self.texts: list[str] = []
        self._bm25 = None
        self._dense: np.ndarray | None = None
        self._embedder = None
        self.mode = "not_built"

    def build(self) -> None:
        self.rules = json.loads(self.corpus_path.read_text(encoding="utf-8"))
        self.rule_ids = [rule["rule_id"] for rule in self.rules]
        self.texts = [
            f"{rule['title']} {rule['text_verbatim']}" for rule in self.rules
        ]

        bm25_ok = self._build_bm25()
        dense_ok = self._build_dense()

        if bm25_ok and dense_ok:
            self.mode = "hybrid_rrf"
        elif bm25_ok:
            self.mode = "bm25_only"
        else:
            self.mode = "keyword_only"
        LOGGER.info("retrieval index built: mode=%s rules=%d", self.mode, len(self.rules))

    def _build_bm25(self) -> bool:
        try:
            import bm25s

            tokens = bm25s.tokenize(
                self.texts, lower=True, stopwords="english", show_progress=False
            )
            retriever = bm25s.BM25()
            retriever.index(tokens)
            self._bm25 = retriever
            return True
        except Exception as exc:  # pragma: no cover - environment dependent
            LOGGER.warning("bm25s unavailable: %s", exc)
            self._bm25 = None
            return False

    def _build_dense(self) -> bool:
        try:
            from fastembed import TextEmbedding

            embedder = TextEmbedding(model_name=EMBED_MODEL, cache_dir=str(CACHE_DIR))
            vectors = np.array(list(embedder.embed(self.texts)), dtype=np.float32)
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            self._dense = vectors / np.maximum(norms, 1e-12)
            self._embedder = embedder
            return True
        except Exception as exc:  # pragma: no cover - environment dependent
            LOGGER.warning("fastembed unavailable: %s", exc)
            self._dense = None
            self._embedder = None
            return False

    def _sparse(self, query: str) -> list[str]:
        if self._bm25 is None:
            return []
        import bm25s

        tokens = bm25s.tokenize(
            [query], lower=True, stopwords="english", show_progress=False
        )
        results, _ = self._bm25.retrieve(
            tokens,
            k=min(SPARSE_TOP, len(self.rules)),
            show_progress=False,
        )
        indices = np.asarray(results[0]).reshape(-1)
        return [self.rule_ids[int(index)] for index in indices]

    def _dense_top(self, query: str) -> list[str]:
        if self._dense is None or self._embedder is None:
            return []
        query_vector = np.array(
            next(iter(self._embedder.query_embed(query))), dtype=np.float32
        )
        norm = np.linalg.norm(query_vector)
        query_vector = query_vector / max(float(norm), 1e-12)
        scores = self._dense @ query_vector
        order = np.argsort(-scores, kind="stable")
        return [self.rule_ids[int(index)] for index in order[:DENSE_TOP]]

    def _keyword(self, query: str) -> list[str]:
        query_tokens = set(_tokens(query))
        if not query_tokens:
            return self.rule_ids[:FINAL_TOP]
        scored: list[tuple[float, str]] = []
        for rule, text in zip(self.rules, self.texts):
            text_tokens = set(_tokens(text))
            union = query_tokens | text_tokens
            overlap = len(query_tokens & text_tokens) / max(len(union), 1)
            scored.append((overlap, rule["rule_id"]))
        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        return [rule_id for _, rule_id in scored[:FINAL_TOP]]

    def retrieve(self, query: str) -> RetrievalResult:
        """Retrieve top rules for a query. Same input -> same output."""
        if self.mode == "not_built":
            self.build()

        if self.mode == "keyword_only":
            keyword_top = self._keyword(query)
            return RetrievalResult(
                mode=self.mode,
                fused_top=keyword_top,
                reranked_top=keyword_top[:FINAL_TOP],
                scores={rule_id: 1.0 for rule_id in keyword_top},
            )

        sparse_top = self._sparse(query)
        dense_top = self._dense_top(query) if self.mode == "hybrid_rrf" else []

        scores: dict[str, float] = {}
        for ranked in (sparse_top, dense_top):
            for rank, rule_id in enumerate(ranked, start=1):
                scores[rule_id] = scores.get(rule_id, 0.0) + 1.0 / (RRF_K + rank)

        ordered = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
        fused_top = [rule_id for rule_id, _ in ordered]
        return RetrievalResult(
            mode=self.mode,
            sparse_top=sparse_top,
            dense_top=dense_top,
            fused_top=fused_top,
            reranked_top=fused_top[:FINAL_TOP],
            scores={rule_id: round(score, 4) for rule_id, score in ordered},
        )


def build_query_text(graph: EvidenceGraph, mask, scorer) -> str:
    """Build the deterministic retrieval query (8–25 tokens).

    Recipe, in order: the post-mask action phrase, the domain amount field, up
    to three scorer reason codes, every conflict flag, a fixed domain phrase,
    and a distress phrase when a distress/fraud note exists. Underscores become
    spaces.
    """
    action = ACTION_PHRASE.get(mask.final_action, mask.final_action.replace("_", " "))
    amount = graph.config.amount_field.replace("_", " ")
    reasons = " ".join(code.replace("_", " ") for code in scorer.reason_codes[:3])
    flags = " ".join(
        sorted(
            {
                item.value
                for item in graph.by_field("payment_status")
                if isinstance(item.value, str)
            }
        )
    )
    domain_phrase = (
        "loan recovery compliance"
        if graph.config.name == "loan_recovery"
        else "insurance claim compliance"
    )
    parts = [action, amount, reasons, flags, domain_phrase]
    if graph.by_field(graph.config.distress_flag_field):
        parts.append("distress medical hardship")
    return " ".join(part for part in parts if part).strip()
