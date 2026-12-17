"""Chunking and hashed ingest into the registry.

Build order step 1. Keep chunk IDs stable across edits so the registry can
detect content-hash changes and bump versions deterministically.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .registry import Registry


@dataclass(frozen=True)
class IngestStats:
    documents: int
    chunks: int
    changed_chunks: int


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    """Split ``text`` into overlapping chunks of roughly ``chunk_size`` characters."""
    raise NotImplementedError("V1 step 1: implement deterministic chunking")


def chunk_id_for(doc_id: str, index: int) -> str:
    """Stable chunk id derived from document id and position."""
    return f"{doc_id}::c{index:04d}"


def ingest_document(
    registry: Registry,
    doc_id: str,
    text: str,
    *,
    chunk_size: int = 800,
    overlap: int = 120,
) -> IngestStats:
    """Chunk one document and upsert every chunk; returns stats including changed count."""
    raise NotImplementedError("V1 step 1: chunk and upsert into Registry")


def ingest_directory(
    registry: Registry,
    directory: str | Path,
    *,
    chunk_size: int = 800,
    overlap: int = 120,
    glob: str = "**/*.md",
) -> IngestStats:
    """Ingest all matching files in ``directory``; ``doc_id`` is the relative path."""
    raise NotImplementedError("V1 step 1: iterate files and call ingest_document")
