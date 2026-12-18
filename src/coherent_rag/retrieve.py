"""Hybrid retriever: dense (FAISS) + sparse (BM25), fused with RRF.

Build order step 2. Retrieval must run against chunk text pulled from the
registry so results carry ``chunk_id`` + ``content_hash`` for citations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from .registry import Registry


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    text: str
    content_hash: str
    score: float
    dense_rank: int | None = None
    sparse_rank: int | None = None


def rrf_fuse(
    dense_ids: list[str],
    sparse_ids: list[str],
    *,
    k: int = 60,
) -> dict[str, float]:
    """Reciprocal rank fusion over two ranked id lists (ranks are 1-based)."""
    scores: dict[str, float] = {}
    for ranked in (dense_ids, sparse_ids):
        for rank, cid in enumerate(ranked, 1):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
    return scores


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text.lower())


class HybridRetriever:
    """Dense FAISS + BM25 retriever over the registry corpus."""

    def __init__(self, registry: Registry, *, embed_model: str = "BAAI/bge-small-en-v1.5",
                 contextual_header: bool = True):
        self.registry = registry
        self.contextual_header = contextual_header
        self.embed_model = embed_model
        self._chunks: list = []

    def build_index(self) -> None:
        """Load chunks from the registry and build FAISS + BM25 indexes."""
        import faiss
        from rank_bm25 import BM25Okapi
        from sentence_transformers import SentenceTransformer

        self._chunks = self.registry.list_chunks()
        # Contextual header: index "<doc title>\n<chunk>" (retrieval sweep: recall@5 89.2% -> 92.3% on real docs).
        # Only the INDEXED text changes; returned text and hashes are the raw chunk, so the cache is unaffected.
        idx_text = [self._indexed(c) for c in self._chunks]
        self._bm25 = BM25Okapi([_tokens(t) for t in idx_text])
        if getattr(self, "_model", None) is None:  # reuse across rebuilds (mutation replay)
            self._model = SentenceTransformer(self.embed_model)
        vecs = self._model.encode(idx_text, normalize_embeddings=True)
        self._index = faiss.IndexFlatIP(vecs.shape[1])  # exact search; corpus is tiny
        self._index.add(np.asarray(vecs, dtype="float32"))

    def _indexed(self, c) -> str:
        if not self.contextual_header:
            return c.text
        return re.sub(r"[_\-]", " ", c.doc_id.rsplit(".", 1)[0]) + "\n" + c.text

    _QUERY_PREFIX = "Represent this sentence for searching relevant passages: "  # bge convention

    def _dense_ids(self, query: str, n: int) -> list[str]:
        q = self._model.encode([self._QUERY_PREFIX + query], normalize_embeddings=True)
        _, idx = self._index.search(np.asarray(q, dtype="float32"), min(n, len(self._chunks)))
        return [self._chunks[i].chunk_id for i in idx[0]]

    def _sparse_ids(self, query: str, n: int) -> list[str]:
        scores = self._bm25.get_scores(_tokens(query))
        order = np.argsort(-scores, kind="stable")[:n]
        return [self._chunks[i].chunk_id for i in order]

    def search(
        self, query: str, *, k: int = 5, mode: str = "hybrid", pool: int = 20
    ) -> list[RetrievedChunk]:
        """Return top-k results with hashes attached. ``mode``: hybrid | dense | sparse."""
        dense = self._dense_ids(query, pool) if mode != "sparse" else []
        sparse = self._sparse_ids(query, pool) if mode != "dense" else []
        scores = rrf_fuse(dense, sparse)
        by_id = {c.chunk_id: c for c in self._chunks}
        top = sorted(scores, key=lambda cid: (-scores[cid], cid))[:k]
        return [
            RetrievedChunk(
                chunk_id=cid, text=by_id[cid].text, content_hash=by_id[cid].content_hash,
                score=scores[cid],
                dense_rank=dense.index(cid) + 1 if cid in dense else None,
                sparse_rank=sparse.index(cid) + 1 if cid in sparse else None,
            )
            for cid in top
        ]
