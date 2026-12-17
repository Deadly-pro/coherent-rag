"""Hybrid retriever: dense (FAISS) + sparse (BM25), fused with RRF.

Build order step 2. Retrieval must run against chunk text pulled from the
registry so results carry ``chunk_id`` + ``content_hash`` for citations.
"""

from __future__ import annotations

from dataclasses import dataclass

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
    """Reciprocal rank fusion over two ranked id lists."""
    raise NotImplementedError("V1 step 2: implement RRF")


class HybridRetriever:
    """Dense FAISS + BM25 retriever over the registry corpus."""

    def __init__(self, registry: Registry, *, embed_model: str = "BAAI/bge-small-en-v1.5"):
        self.registry = registry
        self.embed_model = embed_model

    def build_index(self) -> None:
        """Load chunks from the registry and build FAISS + BM25 indexes."""
        raise NotImplementedError("V1 step 2: build dense and sparse indexes")

    def search(self, query: str, *, k: int = 5) -> list[RetrievedChunk]:
        """Return top-k fused results with hashes attached."""
        raise NotImplementedError("V1 step 2: hybrid search with RRF")
