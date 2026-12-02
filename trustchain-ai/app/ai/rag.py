"""Hybrid 2-stage retrieval over the RBI rule corpus backed by embedded Qdrant.

Stage 1: Qdrant local persistent hybrid search (dense FastEmbed + sparse IDF + RRF)
         with in-memory bm25s + FastEmbed fallback.
Stage 2: FlashRank cross-encoder + deterministic policy reranker.
Fallbacks: ``hybrid_reranked``, ``hybrid_rrf``, ``bm25_only``, ``keyword_only``.
"""
from __future__ import annotations

import json
import logging
import re
import uuid
import zlib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from app.domain.evidence import EvidenceGraph

LOGGER = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CORPUS_PATH = PROJECT_ROOT / "data" / "rbi_guidelines.json"
QDRANT_PATH = PROJECT_ROOT / "data" / "qdrant_db"
QDRANT_COLLECTION = "rbi_rules"
CACHE_DIR = PROJECT_ROOT / ".cache" / "fastembed"
FLASHRANK_CACHE_DIR = PROJECT_ROOT / ".cache" / "flashrank"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
EMBED_DIM = 384
RERANK_MODEL = "ms-marco-TinyBERT-L-2-v2"

RRF_K = 60
SPARSE_TOP = 10
DENSE_TOP = 10
RERANK_POOL = 10
FINAL_TOP = 5

CLAUSE_FAMILY_RE = re.compile(r"\b454[a-z]{1,2}\b", re.IGNORECASE)
MODAL_RE = re.compile(r"\b(shall|must|prohibit|never|only)\b", re.IGNORECASE)
GENERIC_PARAS = {"454F", "454K"}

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


_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
    "he", "in", "is", "it", "its", "of", "on", "or", "that", "the", "to",
    "was", "were", "will", "with", "any", "all", "such", "under", "not",
})


def _sparse_indices_values(text: str) -> tuple[list[int], list[float]]:
    """Deterministic sparse token-frequency vector for Qdrant IDF sparse index."""
    counts = Counter(tok for tok in _tokens(text) if tok not in _STOPWORDS)
    if not counts:
        return [], []
    pairs = sorted(
        (zlib.crc32(tok.encode("utf-8")), float(freq))
        for tok, freq in counts.items()
    )
    # Deduplicate rare CRC32 collisions deterministically
    merged: dict[int, float] = {}
    for idx, val in pairs:
        merged[idx] = merged.get(idx, 0.0) + val
    ordered = sorted(merged.items())
    return [idx for idx, _ in ordered], [val for _, val in ordered]


def _rule_point_id(rule_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, rule_id))


class RetrievalIndex:
    """Embedded Qdrant + BM25s + FlashRank retrieval index."""

    def __init__(
        self,
        corpus_path: Path = CORPUS_PATH,
        qdrant_path: Path | str | None = QDRANT_PATH,
    ) -> None:
        self.corpus_path = corpus_path
        self.qdrant_path = qdrant_path
        self.rules: list[dict] = []
        self.rule_ids: list[str] = []
        self.texts: list[str] = []
        self._rule_by_id: dict[str, dict] = {}
        self._text_by_id: dict[str, str] = {}
        self._bm25 = None
        self._dense: np.ndarray | None = None
        self._embedder = None
        self._ranker = None
        self._qdrant = None
        self._pack_corpora: dict[str, list[dict]] = {}
        self._pack_vectors: dict[str, np.ndarray] = {}
        self._pack_bm25: dict[str, object] = {}
        self.mode = "not_built"

    def close(self) -> None:
        """Release any open Qdrant local storage lock cleanly."""
        if self._qdrant is not None:
            try:
                self._qdrant.close()
            except Exception as exc:  # pragma: no cover - defensive
                LOGGER.warning("qdrant close warning: %s", exc)
            finally:
                self._qdrant = None

    def build(self) -> None:
        self.rules = [
            {**rule, "pack_id": rule.get("pack_id", "rbi_loan_recovery")}
            for rule in json.loads(self.corpus_path.read_text(encoding="utf-8"))
        ]
        self.rule_ids = [rule["rule_id"] for rule in self.rules]
        self.texts = [
            f"{rule['title']} {rule['text_verbatim']}" for rule in self.rules
        ]
        self._rule_by_id = {rule["rule_id"]: rule for rule in self.rules}
        self._text_by_id = dict(zip(self.rule_ids, self.texts))
        self._load_pack_corpora()

        bm25_ok = self._build_bm25()
        dense_ok = self._build_dense()
        qdrant_ok = self._build_qdrant() if dense_ok else False
        ranker_ok = self._build_reranker() if (bm25_ok and dense_ok) else False

        if qdrant_ok and ranker_ok:
            self.mode = "qdrant_hybrid_reranked"
        elif bm25_ok and dense_ok and ranker_ok:
            self.mode = "hybrid_reranked"
        elif bm25_ok and dense_ok:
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

    def _build_reranker(self) -> bool:
        try:
            from flashrank import Ranker

            FLASHRANK_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            self._ranker = Ranker(
                model_name=RERANK_MODEL, cache_dir=str(FLASHRANK_CACHE_DIR)
            )
            return True
        except Exception as exc:  # pragma: no cover - environment dependent
            LOGGER.warning("flashrank unavailable: %s", exc)
            self._ranker = None
            return False

    def _build_qdrant(self) -> bool:
        if self.qdrant_path is None or self._dense is None:
            self._qdrant = None
            return False
        try:
            from qdrant_client import QdrantClient, models

            if isinstance(self.qdrant_path, Path):
                self.qdrant_path.mkdir(parents=True, exist_ok=True)
                client = QdrantClient(path=str(self.qdrant_path))
            else:
                client = QdrantClient(str(self.qdrant_path))

            if not client.collection_exists(QDRANT_COLLECTION):
                client.create_collection(
                    collection_name=QDRANT_COLLECTION,
                    vectors_config={
                        "dense": models.VectorParams(
                            size=int(self._dense.shape[1]),
                            distance=models.Distance.COSINE,
                        )
                    },
                    sparse_vectors_config={
                        "sparse": models.SparseVectorParams(
                            modifier=models.Modifier.IDF
                        )
                    },
                )

            points: list[models.PointStruct] = []
            for idx, (rule, text) in enumerate(zip(self.rules, self.texts)):
                sp_idx, sp_val = _sparse_indices_values(text)
                points.append(
                    models.PointStruct(
                        id=_rule_point_id(rule["rule_id"]),
                        vector={
                            "dense": self._dense[idx].tolist(),
                            "sparse": models.SparseVector(
                                indices=sp_idx, values=sp_val
                            ),
                        },
                        payload=dict(rule),
                    )
                )
            if points:
                client.upsert(collection_name=QDRANT_COLLECTION, points=points)
            self._qdrant = client
            return True
        except Exception as exc:  # pragma: no cover - environment dependent
            LOGGER.warning("qdrant unavailable, using in-memory fallback: %s", exc)
            self._qdrant = None
            return False

    @staticmethod
    def _policy_bonus(query: str, rule: dict, *, is_rbi: bool = True) -> float:
        q_lower = query.lower()
        bonus = 0.0
        para = str(rule.get("para", "")).lower()
        rule_id = str(rule.get("rule_id", "")).lower()
        if (para and para in q_lower) or (rule_id and rule_id in q_lower):
            bonus += 1.0
        if is_rbi:
            family_match = CLAUSE_FAMILY_RE.search(para)
            if family_match and family_match.group(0).lower() in q_lower:
                bonus += 0.5
        title_tokens = set(_tokens(rule.get("title", "")))
        query_tokens = set(_tokens(query))
        if title_tokens & query_tokens:
            bonus += 0.25
        if MODAL_RE.search(rule.get("text_verbatim", "")):
            bonus += 0.1
        if is_rbi and rule.get("para") in GENERIC_PARAS and not (title_tokens & query_tokens):
            bonus -= 0.2
        return bonus

    def _rerank(
        self, query: str, fused_top: list[str], rrf_scores: dict[str, float]
    ) -> tuple[list[str], dict[str, float]]:
        pool = fused_top[:RERANK_POOL]
        if self._ranker is None or not pool:
            return fused_top[:FINAL_TOP], {
                rid: round(score, 4) for rid, score in rrf_scores.items()
            }

        from flashrank import RerankRequest

        passages = [{"id": rid, "text": self._text_by_id[rid]} for rid in pool]
        ranked = self._ranker.rerank(RerankRequest(query=query, passages=passages))
        max_rrf = max((rrf_scores.get(rid, 0.0) for rid in pool), default=1.0) or 1.0

        combined: dict[str, float] = {}
        for item in ranked:
            rid = str(item["id"])
            ce_score = float(item["score"])
            norm_rrf = rrf_scores.get(rid, 0.0) / max_rrf
            bonus = self._policy_bonus(query, self._rule_by_id[rid])
            combined[rid] = round(0.5 * norm_rrf + 0.5 * ce_score + bonus, 4)

        ordered = sorted(combined.items(), key=lambda pair: (-pair[1], pair[0]))
        reranked_top = [rid for rid, _ in ordered[:FINAL_TOP]]
        return reranked_top, {rid: score for rid, score in ordered}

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

    def _qdrant_dense_and_sparse(self, query: str) -> tuple[list[str], list[str]]:
        from qdrant_client import models

        query_vector = np.array(
            next(iter(self._embedder.query_embed(query))), dtype=np.float32
        )
        norm = np.linalg.norm(query_vector)
        query_vector = (query_vector / max(float(norm), 1e-12)).tolist()

        dense_resp = self._qdrant.query_points(
            collection_name=QDRANT_COLLECTION,
            query=query_vector,
            using="dense",
            limit=DENSE_TOP,
            with_payload=True,
        )
        dense_top = [
            str((pt.payload or {}).get("rule_id") or pt.id)
            for pt in dense_resp.points
            if str((pt.payload or {}).get("rule_id") or pt.id) in self._rule_by_id
        ]

        sparse_top = self._sparse(query)
        if not sparse_top:
            sp_idx, sp_val = _sparse_indices_values(query)
            if sp_idx:
                sp_resp = self._qdrant.query_points(
                    collection_name=QDRANT_COLLECTION,
                    query=models.SparseVector(indices=sp_idx, values=sp_val),
                    using="sparse",
                    limit=SPARSE_TOP,
                    with_payload=True,
                )
                sparse_top = [
                    str((pt.payload or {}).get("rule_id") or pt.id)
                    for pt in sp_resp.points
                    if str((pt.payload or {}).get("rule_id") or pt.id) in self._rule_by_id
                ]
        return dense_top, sparse_top

    def add_rule(self, rule: dict) -> dict:
        """Index a new policy rule into in-memory structures and Qdrant."""
        if self.mode == "not_built":
            self.build()
        rule_id = str(rule["rule_id"]).strip()
        text = f"{rule['title']} {rule['text_verbatim']}"
        clean = dict(rule)
        clean["rule_id"] = rule_id

        if rule_id in self._rule_by_id:
            idx = self.rule_ids.index(rule_id)
            self.rules[idx] = clean
            self.texts[idx] = text
        else:
            idx = len(self.rules)
            self.rules.append(clean)
            self.rule_ids.append(rule_id)
            self.texts.append(text)

        self._rule_by_id[rule_id] = clean
        self._text_by_id[rule_id] = text
        self._build_bm25()

        if self._embedder is not None:
            vec = np.array(next(iter(self._embedder.embed([text]))), dtype=np.float32)
            vec = vec / max(float(np.linalg.norm(vec)), 1e-12)
            if self._dense is None:
                self._dense = vec.reshape(1, -1)
            elif idx < len(self._dense):
                self._dense[idx] = vec
            else:
                self._dense = np.vstack([self._dense, vec.reshape(1, -1)])
            if self._qdrant is not None:
                from qdrant_client import models

                sp_idx, sp_val = _sparse_indices_values(text)
                self._qdrant.upsert(
                    collection_name=QDRANT_COLLECTION,
                    points=[
                        models.PointStruct(
                            id=_rule_point_id(rule_id),
                            vector={
                                "dense": vec.tolist(),
                                "sparse": models.SparseVector(
                                    indices=sp_idx, values=sp_val
                                ),
                            },
                            payload=clean,
                        )
                    ],
                )
        return clean

    def _cache_pack_vectors(self, pack_id: str) -> None:
        rules = self._pack_corpora.get(pack_id) or []
        if not rules:
            self._pack_vectors.pop(pack_id, None)
            self._pack_bm25.pop(pack_id, None)
            return
        texts = [f"{r.get('title', '')} {r.get('text_verbatim', r.get('text', ''))}" for r in rules]
        try:
            import bm25s

            tokens = bm25s.tokenize(texts, lower=True, stopwords="english", show_progress=False)
            retriever = bm25s.BM25()
            retriever.index(tokens)
            self._pack_bm25[pack_id] = retriever
        except Exception as exc:  # pragma: no cover - defensive
            LOGGER.debug("pack bm25s skipped: %s", exc)
            self._pack_bm25.pop(pack_id, None)

        if self._embedder is None:
            self._pack_vectors.pop(pack_id, None)
            return
        vecs = np.array(list(self._embedder.embed(texts)), dtype=np.float32)
        norms = np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-12)
        self._pack_vectors[pack_id] = vecs / norms

    def _load_pack_corpora(self) -> None:
        try:
            from app.domain.packs import PACK_REGISTRY

            for pack in PACK_REGISTRY.list_packs():
                if pack.rules:
                    self._pack_corpora[pack.pack_id] = [dict(r) for r in pack.rules]
                    self._cache_pack_vectors(pack.pack_id)
        except Exception as exc:  # pragma: no cover - defensive
            LOGGER.warning("pack corpus load skipped: %s", exc)

    def register_pack_rules(self, pack_id: str, rules: list[dict]) -> None:
        """Register or replace rules for a non-RBI domain pack."""
        self._pack_corpora[pack_id] = [
            {**dict(rule), "pack_id": pack_id} for rule in rules
        ]
        self._cache_pack_vectors(pack_id)

    def get_rules(self, pack_id: str | None = None) -> list[dict]:
        if not pack_id or pack_id in ("rbi_loan_recovery", "loan_recovery", "insurance_claim"):
            return list(self.rules)
        return list(self._pack_corpora.get(pack_id, ()))

    def _retrieve_pack(self, query: str, pack_id: str) -> RetrievalResult:
        rules = self._pack_corpora.get(pack_id, [])
        if not rules:
            return RetrievalResult(mode="pack_empty")
        texts = [f"{r.get('title', '')} {r.get('text_verbatim', r.get('text', ''))}" for r in rules]
        rule_ids = [str(r["rule_id"]) for r in rules]
        sparse_top: list[str] = []
        pack_bm25 = self._pack_bm25.get(pack_id)
        if pack_bm25 is not None:
            import bm25s

            q_tok = bm25s.tokenize([query], lower=True, stopwords="english", show_progress=False)
            if len(q_tok.ids[0]) > 0:
                indices, _scores = pack_bm25.retrieve(q_tok, k=min(SPARSE_TOP, len(rules)))
                sparse_top = [rule_ids[int(i)] for i in indices[0]]
        if not sparse_top:
            q_tokens = set(_tokens(query))
            sparse_ranked: list[tuple[float, str]] = []
            for rid, rule, text in zip(rule_ids, rules, texts):
                t_tokens = set(_tokens(text))
                overlap = len(q_tokens & t_tokens) / max(len(q_tokens | t_tokens), 1)
                overlap += 0.1 * self._policy_bonus(query, rule, is_rbi=False)
                sparse_ranked.append((overlap, rid))
            sparse_ranked.sort(key=lambda pair: (-pair[0], pair[1]))
            sparse_top = [rid for _, rid in sparse_ranked[:SPARSE_TOP]]

        dense_top: list[str] = []
        if self._embedder is not None:
            if pack_id not in self._pack_vectors:
                self._cache_pack_vectors(pack_id)
            doc_vecs = self._pack_vectors.get(pack_id)
            if doc_vecs is not None:
                q_vec = np.array(next(iter(self._embedder.query_embed(query))), dtype=np.float32)
                q_vec = q_vec / max(float(np.linalg.norm(q_vec)), 1e-12)
                order = np.argsort(-(doc_vecs @ q_vec), kind="stable")
                dense_top = [rule_ids[int(i)] for i in order[:DENSE_TOP]]

        rrf: dict[str, float] = {}
        for ranked in (sparse_top, dense_top):
            for rank, rid in enumerate(ranked, start=1):
                rrf[rid] = rrf.get(rid, 0.0) + 1.0 / (RRF_K + rank)
        ordered = sorted(rrf.items(), key=lambda pair: (-pair[1], pair[0]))
        fused_top = [rid for rid, _ in ordered]
        return RetrievalResult(
            mode="pack_hybrid" if dense_top else "pack_keyword",
            sparse_top=sparse_top,
            dense_top=dense_top,
            fused_top=fused_top,
            reranked_top=fused_top[:FINAL_TOP],
            scores={rid: round(sc, 4) for rid, sc in ordered},
        )

    def retrieve(
        self,
        query: str,
        mode_override: str | None = None,
        pack_id: str | None = None,
    ) -> RetrievalResult:
        """Retrieve top rules for a query. Same input -> same output."""
        if self.mode == "not_built":
            self.build()
        if pack_id and pack_id not in ("rbi_loan_recovery", "loan_recovery", "insurance_claim"):
            return self._retrieve_pack(query, pack_id)

        active_mode = mode_override or self.mode
        if active_mode == "keyword_only":
            keyword_top = self._keyword(query)
            return RetrievalResult(
                mode=active_mode,
                fused_top=keyword_top,
                reranked_top=keyword_top[:FINAL_TOP],
                scores={rule_id: 1.0 for rule_id in keyword_top},
            )

        if active_mode == "bm25_only":
            sparse_top = self._sparse(query)
            bm25_scores = {
                rid: round(1.0 / (RRF_K + rank), 4)
                for rank, rid in enumerate(sparse_top, start=1)
            }
            return RetrievalResult(
                mode="bm25_only",
                sparse_top=sparse_top,
                fused_top=sparse_top,
                reranked_top=sparse_top[:FINAL_TOP],
                scores=bm25_scores,
            )

        if (
            active_mode == "qdrant_hybrid_reranked"
            and self._qdrant is not None
            and self._embedder is not None
        ):
            dense_top, sparse_top = self._qdrant_dense_and_sparse(query)
        else:
            sparse_top = self._sparse(query)
            dense_top = self._dense_top(query) if self._dense is not None else []

        scores: dict[str, float] = {}
        for ranked in (sparse_top, dense_top):
            for rank, rule_id in enumerate(ranked, start=1):
                scores[rule_id] = scores.get(rule_id, 0.0) + 1.0 / (RRF_K + rank)
        ordered = sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
        fused_top = [rule_id for rule_id, _ in ordered]

        if active_mode == "hybrid_rrf":
            rrf_scores = {rid: round(sc, 4) for rid, sc in scores.items()}
            return RetrievalResult(
                mode="hybrid_rrf",
                sparse_top=sparse_top,
                dense_top=dense_top,
                fused_top=fused_top,
                reranked_top=fused_top[:FINAL_TOP],
                scores=rrf_scores,
            )

        reranked_top, final_scores = self._rerank(query, fused_top, scores)
        return RetrievalResult(
            mode=active_mode,
            sparse_top=sparse_top,
            dense_top=dense_top,
            fused_top=fused_top,
            reranked_top=reranked_top,
            scores=final_scores,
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
