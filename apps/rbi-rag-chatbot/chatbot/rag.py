from __future__ import annotations

import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any

import numpy as np

LOGGER = logging.getLogger(__name__)
HERE = Path(__file__).resolve().parent
CORPUS_PATH = HERE / "data" / "rbi_guidelines.json"
REPO_ROOT = HERE.parents[2]
CACHE_ROOT = Path(os.environ.get("RBI_CHATBOT_CACHE_DIR", HERE.parent / ".cache"))
# Reuse the server's warmed model cache by default so a clean checkout does not
# need a second download before the demo can answer a question.
SERVER_CACHE_ROOT = Path(
    os.environ.get("RBI_CHATBOT_SERVER_CACHE_DIR", REPO_ROOT / "docket" / "server" / ".cache")
)
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
RERANK_MODEL = "ms-marco-TinyBERT-L-2-v2"
RRF_K = 60
SPARSE_TOP = 10
DENSE_TOP = 10
FINAL_TOP = 5
TOKEN_RE = re.compile(r"[a-z0-9]+(?:\([0-9]+\))?", re.IGNORECASE)


def _has_model_files(path: Path) -> bool:
    try:
        return path.is_dir() and any(path.iterdir())
    except OSError:
        return False


def _model_cache(name: str) -> Path:
    """Prefer the app cache, then fall back to the warmed ``docket/server`` cache."""
    primary = CACHE_ROOT / name
    if _has_model_files(primary):
        return primary
    fallback = SERVER_CACHE_ROOT / name
    if _has_model_files(fallback):
        return fallback
    return primary


def _tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


class RAGIndex:
    """Local BM25 + optional dense retrieval, RRF, and FlashRank reranking."""

    def __init__(
        self,
        corpus_path: Path = CORPUS_PATH,
        *,
        enable_dense: bool | None = None,
        enable_reranker: bool | None = None,
    ) -> None:
        self.corpus_path = Path(corpus_path)
        self.enable_dense = enable_dense
        self.enable_reranker = enable_reranker
        self.rules: list[dict[str, Any]] = []
        self.rule_ids: list[str] = []
        self.texts: list[str] = []
        self._text_by_id: dict[str, str] = {}
        self._bm25 = None
        self._embedder = None
        self._vectors: np.ndarray | None = None
        self._ranker = None
        self.mode = "not_built"
        self.stage_reasons: dict[str, str] = {}
        self.built = False

    def build(self) -> None:
        rules = json.loads(self.corpus_path.read_text(encoding="utf-8"))
        if not isinstance(rules, list) or not rules:
            raise ValueError("RBI corpus must be a non-empty JSON array")
        if any(not isinstance(rule, dict) or not rule.get("rule_id") for rule in rules):
            raise ValueError("Every RBI corpus entry must have a rule_id")
        ids = [str(rule["rule_id"]) for rule in rules]
        if len(set(ids)) != len(ids):
            raise ValueError("RBI corpus contains duplicate rule_id values")

        self.rules = rules
        self.rule_ids = ids
        self.texts = [
            f"{rule.get('title', '')} {rule.get('text_verbatim', '')}".strip()
            for rule in rules
        ]
        self._text_by_id = dict(zip(self.rule_ids, self.texts))
        self._build_bm25()

        dense_enabled = self.enable_dense
        if dense_enabled is None:
            dense_enabled = os.environ.get("RBI_CHATBOT_DENSE", "true").lower() not in {
                "0", "false", "no"
            }
        if dense_enabled:
            self._build_dense()
        else:
            self.stage_reasons["dense"] = "disabled_by_configuration"

        reranker_enabled = self.enable_reranker
        if reranker_enabled is None:
            reranker_enabled = os.environ.get("RBI_CHATBOT_RERANKER", "true").lower() not in {
                "0", "false", "no"
            }
        if reranker_enabled and (self._bm25 is not None or self._vectors is not None):
            self._build_reranker()
        elif not reranker_enabled:
            self.stage_reasons["rerank"] = "disabled_by_configuration"
        else:
            self.stage_reasons["rerank"] = "no_available_retriever"

        if self._bm25 is not None and self._vectors is not None:
            self.mode = "hybrid_reranked" if self._ranker is not None else "hybrid_rrf"
        elif self._bm25 is not None:
            self.mode = "bm25_reranked" if self._ranker is not None else "bm25_only"
        elif self._vectors is not None:
            self.mode = "dense_reranked" if self._ranker is not None else "dense_only"
        else:
            self.mode = "lexical_only"
        self.built = True
        LOGGER.info("chatbot retrieval ready: mode=%s rules=%d", self.mode, len(self.rules))

    def _build_bm25(self) -> None:
        try:
            import bm25s

            tokens = bm25s.tokenize(
                self.texts, lower=True, stopwords="english", show_progress=False
            )
            index = bm25s.BM25()
            index.index(tokens)
            self._bm25 = index
        except Exception as exc:
            LOGGER.warning("BM25 unavailable; using lexical fallback: %s", exc)
            self._bm25 = None

    def _build_dense(self) -> None:
        try:
            from fastembed import TextEmbedding

            cache = _model_cache("fastembed")
            cache.mkdir(parents=True, exist_ok=True)
            embedder = TextEmbedding(model_name=EMBED_MODEL, cache_dir=str(cache))
            vectors = np.asarray(list(embedder.embed(self.texts)), dtype=np.float32)
            norms = np.linalg.norm(vectors, axis=1, keepdims=True)
            self._vectors = vectors / np.maximum(norms, 1e-12)
            self._embedder = embedder
        except Exception as exc:
            LOGGER.warning("Dense retrieval unavailable; continuing without embeddings: %s", exc)
            self._vectors = None
            self._embedder = None
            self.stage_reasons["dense"] = "model_unavailable_at_startup"

    def _build_reranker(self) -> None:
        try:
            from flashrank import Ranker

            cache = _model_cache("flashrank")
            cache.mkdir(parents=True, exist_ok=True)
            self._ranker = Ranker(model_name=RERANK_MODEL, cache_dir=str(cache))
        except Exception as exc:
            LOGGER.warning("FlashRank unavailable; continuing with RRF order: %s", exc)
            self._ranker = None
            self.stage_reasons["rerank"] = "model_unavailable_at_startup"

    def _sparse(self, query: str) -> list[str]:
        if self._bm25 is None:
            query_tokens = set(_tokens(query))
            ranked = []
            for rule, text in zip(self.rules, self.texts):
                terms = set(_tokens(text))
                score = len(query_tokens & terms) / max(len(query_tokens | terms), 1)
                ranked.append((score, str(rule["rule_id"])))
            ranked.sort(key=lambda item: (-item[0], item[1]))
            return [rule_id for _, rule_id in ranked[:SPARSE_TOP]]

        import bm25s

        tokens = bm25s.tokenize(
            [query], lower=True, stopwords="english", show_progress=False
        )
        indices, _ = self._bm25.retrieve(
            tokens, k=min(SPARSE_TOP, len(self.rule_ids)), show_progress=False
        )
        return [
            self.rule_ids[int(index)]
            for index in np.asarray(indices[0]).reshape(-1)
            if 0 <= int(index) < len(self.rule_ids)
        ]

    def _dense(self, query: str) -> list[str]:
        if self._embedder is None or self._vectors is None:
            return []
        vector = np.asarray(next(iter(self._embedder.query_embed(query))), dtype=np.float32)
        vector /= max(float(np.linalg.norm(vector)), 1e-12)
        scores = self._vectors @ vector
        order = np.argsort(-scores, kind="stable")[:DENSE_TOP]
        return [self.rule_ids[int(index)] for index in order]

    def _rerank(
        self, query: str, fused: list[str], rrf_scores: dict[str, float]
    ) -> tuple[list[str], dict[str, float]]:
        if self._ranker is None or not fused:
            return fused[:FINAL_TOP], rrf_scores

        from flashrank import RerankRequest

        by_id = {str(rule["rule_id"]): rule for rule in self.rules}
        passages = [
            {"id": rule_id, "text": self._text_by_id[rule_id]}
            for rule_id in fused[:DENSE_TOP]
        ]
        ranked = self._ranker.rerank(RerankRequest(query=query, passages=passages))
        max_rrf = max(rrf_scores.values(), default=1.0) or 1.0
        combined = {
            str(item["id"]): round(
                0.5 * (rrf_scores.get(str(item["id"]), 0.0) / max_rrf)
                + 0.5 * float(item["score"]),
                4,
            )
            for item in ranked
            if str(item["id"]) in by_id
        }
        ordered = sorted(combined.items(), key=lambda item: (-item[1], item[0]))
        return [rule_id for rule_id, _ in ordered[:FINAL_TOP]], combined

    def retrieve(self, query: str) -> dict[str, Any]:
        if not self.built:
            self.build()
        if not query.strip():
            raise ValueError("query must not be empty")

        started = time.perf_counter()
        sparse_started = time.perf_counter()
        sparse = self._sparse(query)
        sparse_ms = (time.perf_counter() - sparse_started) * 1000

        dense: list[str] = []
        dense_ms: float | None = None
        if self._embedder is not None:
            dense_started = time.perf_counter()
            dense = self._dense(query)
            dense_ms = (time.perf_counter() - dense_started) * 1000

        fusion_started = time.perf_counter()
        rrf_scores: dict[str, float] = {}
        for ranking in (sparse, dense):
            for rank, rule_id in enumerate(ranking, start=1):
                rrf_scores[rule_id] = rrf_scores.get(rule_id, 0.0) + 1.0 / (RRF_K + rank)
        fused = [
            rule_id
            for rule_id, _ in sorted(rrf_scores.items(), key=lambda item: (-item[1], item[0]))
        ]
        fusion_ms = (time.perf_counter() - fusion_started) * 1000

        rerank_ms: float | None = None
        if self._ranker is not None:
            rerank_started = time.perf_counter()
            try:
                final_ids, final_scores = self._rerank(query, fused, rrf_scores)
                rerank_ms = (time.perf_counter() - rerank_started) * 1000
            except Exception as exc:
                LOGGER.warning("FlashRank failed for this query; using RRF order: %s", exc)
                self.stage_reasons["rerank"] = "failed_for_query_rrf_order_used"
                self._ranker = None
                self.mode = "hybrid_rrf" if dense else "bm25_only"
                rerank_ms = (time.perf_counter() - rerank_started) * 1000
                final_ids, final_scores = fused[:FINAL_TOP], rrf_scores
        else:
            final_ids, final_scores = fused[:FINAL_TOP], rrf_scores

        by_id = {str(rule["rule_id"]): rule for rule in self.rules}
        hits = [
            {**by_id[rule_id], "rank_score": round(float(final_scores.get(rule_id, 0.0)), 4)}
            for rule_id in final_ids
            if rule_id in by_id
        ]
        retrieval_ms = (time.perf_counter() - started) * 1000
        return {
            "mode": self.mode,
            "hits": hits,
            "stage_durations_ms": {
                "sparse": round(sparse_ms, 3),
                "dense": round(dense_ms, 3) if dense_ms is not None else None,
                "rrf": round(fusion_ms, 3),
                "rerank": round(rerank_ms, 3) if rerank_ms is not None else None,
                "retrieval": round(retrieval_ms, 3),
            },
            "stage_methods": {
                "sparse": "bm25s" if self._bm25 is not None else "keyword_overlap_fallback",
                "dense": EMBED_MODEL if self._embedder is not None else None,
                "fusion": "reciprocal_rank_fusion",
                "rerank": RERANK_MODEL if self._ranker is not None else None,
            },
            "stage_reasons": dict(self.stage_reasons),
            "candidate_counts": {
                "sparse": len(sparse),
                "dense": len(dense),
                "fused": len(fused),
                "reranked": len(hits),
            },
        }
