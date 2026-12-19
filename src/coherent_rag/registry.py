"""Deterministic SQLite chunk registry and answer-cache validity gates.

Every chunk has a stable ``chunk_id``, a ``content_hash`` and a monotonic
``version``. A cached answer records the exact content hash of every chunk it
cites; it is VALID only while all of those chunks still exist with the same
hash. When a chunk changes, dependent answers are invalidated deterministically
in code (write-invalidate, borrowed from MSI), not by prompting a model.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS chunks (
    chunk_id     TEXT PRIMARY KEY,
    doc_id       TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    version      INTEGER NOT NULL,
    text         TEXT NOT NULL,
    updated_at   REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS doc_acl (
    doc_id TEXT NOT NULL,
    grp    TEXT NOT NULL,
    PRIMARY KEY (doc_id, grp)
);

CREATE TABLE IF NOT EXISTS answer_cache (
    cache_key    TEXT PRIMARY KEY,
    query_text   TEXT NOT NULL,
    cited_hashes TEXT NOT NULL,  -- JSON object: {chunk_id: content_hash}
    answer       TEXT NOT NULL,
    model        TEXT NOT NULL,
    cost_usd     REAL NOT NULL DEFAULT 0,
    created_at   REAL NOT NULL
);
"""


@dataclass(frozen=True)
class ChunkRecord:
    chunk_id: str
    doc_id: str
    content_hash: str
    version: int
    text: str
    updated_at: float


@dataclass(frozen=True)
class CachedAnswer:
    cache_key: str
    query_text: str
    cited_hashes: dict[str, str]
    answer: str
    model: str
    cost_usd: float
    created_at: float


class Registry:
    """Chunk registry + answer cache backed by a single SQLite file."""

    def __init__(self, path: str | Path = "data/registry.sqlite") -> None:
        self.path = Path(path)
        if self.path != Path(":memory:"):
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Registry":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @staticmethod
    def hash_text(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def upsert_chunk(self, chunk_id: str, doc_id: str, text: str) -> ChunkRecord:
        """Insert or update a chunk, bumping version only when content changes."""
        content_hash = self.hash_text(text)
        now = time.time()
        row = self._conn.execute(
            "SELECT content_hash, version, updated_at FROM chunks WHERE chunk_id = ?",
            (chunk_id,),
        ).fetchone()

        if row is None:
            version = 1
            self._conn.execute(
                "INSERT INTO chunks (chunk_id, doc_id, content_hash, version, text, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (chunk_id, doc_id, content_hash, version, text, now),
            )
        elif row["content_hash"] == content_hash:
            # No content change: keep version, refresh doc_id/text only if needed.
            if row["version"] == 0:  # pragma: no cover - defensive
                raise RuntimeError("invalid version state")
            self._conn.commit()
            return ChunkRecord(
                chunk_id=chunk_id,
                doc_id=doc_id,
                content_hash=content_hash,
                version=row["version"],
                text=text,
                updated_at=row["updated_at"],
            )
        else:
            version = row["version"] + 1
            self._conn.execute(
                "UPDATE chunks SET doc_id = ?, content_hash = ?, version = ?, text = ?,"
                " updated_at = ? WHERE chunk_id = ?",
                (doc_id, content_hash, version, text, now, chunk_id),
            )

        self._conn.commit()
        return ChunkRecord(chunk_id, doc_id, content_hash, version, text, now)

    def get_chunk(self, chunk_id: str) -> ChunkRecord | None:
        row = self._conn.execute(
            "SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)
        ).fetchone()
        if row is None:
            return None
        return ChunkRecord(
            chunk_id=row["chunk_id"],
            doc_id=row["doc_id"],
            content_hash=row["content_hash"],
            version=row["version"],
            text=row["text"],
            updated_at=row["updated_at"],
        )

    def list_chunks(self, doc_id: str | None = None) -> list[ChunkRecord]:
        if doc_id is None:
            rows = self._conn.execute("SELECT * FROM chunks ORDER BY chunk_id").fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM chunks WHERE doc_id = ? ORDER BY chunk_id", (doc_id,)
            ).fetchall()
        return [
            ChunkRecord(
                chunk_id=r["chunk_id"],
                doc_id=r["doc_id"],
                content_hash=r["content_hash"],
                version=r["version"],
                text=r["text"],
                updated_at=r["updated_at"],
            )
            for r in rows
        ]

    def set_acl(self, doc_id: str, groups: list[str]) -> None:
        """Replace a document's ACL. Empty list = hidden from every principal."""
        self._conn.execute("DELETE FROM doc_acl WHERE doc_id = ?", (doc_id,))
        self._conn.executemany("INSERT INTO doc_acl (doc_id, grp) VALUES (?, ?)", [(doc_id, g) for g in groups])
        self._conn.commit()

    def visible_doc_ids(self, groups) -> set[str]:
        """Documents with an ACL row for 'public' or any of ``groups``. Read at query time, so revocation needs no rebuild."""
        gs = ["public", *sorted(groups)]
        marks = ",".join("?" * len(gs))  # placeholders only; values are bound
        rows = self._conn.execute(f"SELECT DISTINCT doc_id FROM doc_acl WHERE grp IN ({marks})", gs).fetchall()
        return {r["doc_id"] for r in rows}

    def are_valid(self, cited_hashes: dict[str, str]) -> bool:
        """True iff every cited chunk exists and still has the cited hash."""
        for chunk_id, expected_hash in cited_hashes.items():
            row = self._conn.execute(
                "SELECT content_hash FROM chunks WHERE chunk_id = ?", (chunk_id,)
            ).fetchone()
            if row is None or row["content_hash"] != expected_hash:
                return False
        return True

    @staticmethod
    def cache_key(query_text: str, cited_hashes: dict[str, str]) -> str:
        payload = json.dumps(
            {"query": query_text, "cited": cited_hashes},
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get_cached_answer(
        self, query_text: str, cited_hashes: dict[str, str]
    ) -> CachedAnswer | None:
        """Return a cached answer only if it is still valid (all cited hashes current)."""
        key = self.cache_key(query_text, cited_hashes)
        row = self._conn.execute(
            "SELECT * FROM answer_cache WHERE cache_key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        stored = json.loads(row["cited_hashes"])
        if not self.are_valid(stored):
            # Stale: drop it lazily so it can never be served again.
            self._conn.execute("DELETE FROM answer_cache WHERE cache_key = ?", (key,))
            self._conn.commit()
            return None
        return CachedAnswer(
            cache_key=key,
            query_text=row["query_text"],
            cited_hashes=stored,
            answer=row["answer"],
            model=row["model"],
            cost_usd=row["cost_usd"],
            created_at=row["created_at"],
        )

    def store_answer(
        self,
        query_text: str,
        cited_hashes: dict[str, str],
        answer: str,
        model: str,
        cost_usd: float = 0.0,
    ) -> str:
        key = self.cache_key(query_text, cited_hashes)
        self._conn.execute(
            "INSERT OR REPLACE INTO answer_cache"
            " (cache_key, query_text, cited_hashes, answer, model, cost_usd, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                key,
                query_text,
                json.dumps(cited_hashes, sort_keys=True),
                answer,
                model,
                cost_usd,
                time.time(),
            ),
        )
        self._conn.commit()
        return key

    def purge_stale_answers(self) -> int:
        """Delete every cached answer whose cited chunks are no longer current."""
        rows = self._conn.execute(
            "SELECT cache_key, cited_hashes FROM answer_cache"
        ).fetchall()
        stale = [r["cache_key"] for r in rows if not self.are_valid(json.loads(r["cited_hashes"]))]
        for key in stale:
            self._conn.execute("DELETE FROM answer_cache WHERE cache_key = ?", (key,))
        self._conn.commit()
        return len(stale)
