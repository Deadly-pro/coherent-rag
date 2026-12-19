"""Chunking and hashed ingest into the registry.

Build order step 1. Keep chunk IDs stable across edits so the registry can
detect content-hash changes and bump versions deterministically.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .registry import Registry


MAX_FILE_BYTES = 2_000_000


@dataclass(frozen=True)
class IngestStats:
    documents: int
    chunks: int
    changed_chunks: int
    skipped_files: int = 0


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    """Pack blank-line-separated blocks (paragraphs, tables, headings) into chunks.

    Blocks are never split unless one alone exceeds ``chunk_size``; only then is it
    hard-split with ``overlap`` characters shared between pieces. Deterministic: same text
    in, same chunks out. ponytail: an edit that changes a chunk's length can shift later
    chunk boundaries; upgrade to per-section chunk ids if mutation tests show churn.
    """
    blocks: list[str] = []
    for b in (b.strip() for b in re.split(r"\n\s*\n", text)):
        if not b:
            continue
        # keep a heading attached to the block it introduces
        if blocks and blocks[-1].startswith("#") and "\n" not in blocks[-1]:
            b = f"{blocks.pop()}\n\n{b}"
        blocks.append(b)
    chunks: list[str] = []
    cur = ""
    for block in blocks:
        if len(block) > chunk_size:
            if cur:
                chunks.append(cur)
                cur = ""
            step = chunk_size - overlap
            chunks += [block[i : i + chunk_size] for i in range(0, len(block), step)]
        elif cur and len(cur) + 2 + len(block) > chunk_size:
            chunks.append(cur)
            cur = block
        else:
            cur = f"{cur}\n\n{block}" if cur else block
    if cur:
        chunks.append(cur)
    return chunks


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
    changed = 0
    chunks = chunk_text(text, chunk_size, overlap)
    for i, chunk in enumerate(chunks):
        cid = chunk_id_for(doc_id, i)
        before = registry.get_chunk(cid)
        after = registry.upsert_chunk(cid, doc_id, chunk)
        changed += before is None or before.version != after.version
    return IngestStats(documents=1, chunks=len(chunks), changed_chunks=changed)


def ingest_directory(
    registry: Registry,
    directory: str | Path,
    *,
    chunk_size: int = 800,
    overlap: int = 120,
    glob: str = "**/*.md",
) -> IngestStats:
    """Ingest all matching files in ``directory``; ``doc_id`` is the relative path."""
    root = Path(directory)
    docs = chunks = changed = skipped = 0
    for path in sorted(root.glob(glob)):
        if (path.is_symlink() and not path.resolve().is_relative_to(root.resolve())) or path.stat().st_size > MAX_FILE_BYTES:
            skipped += 1  # symlink pointing outside the corpus root, or an oversized file
            continue
        st = ingest_document(
            registry, path.relative_to(root).as_posix(), path.read_text(),
            chunk_size=chunk_size, overlap=overlap,
        )
        docs, chunks, changed = docs + 1, chunks + st.chunks, changed + st.changed_chunks
    return IngestStats(docs, chunks, changed, skipped)
