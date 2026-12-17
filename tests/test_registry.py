"""Registry and answer-cache invalidation tests (no external deps)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from coherent_rag.registry import Registry  # noqa: E402


def make_registry() -> Registry:
    return Registry(":memory:")


def test_upsert_inserts_version_one() -> None:
    reg = make_registry()
    rec = reg.upsert_chunk("doc::c0000", "doc", "hello world")
    assert rec.version == 1
    assert rec.content_hash == Registry.hash_text("hello world")
    assert reg.get_chunk("doc::c0000") == rec


def test_upsert_same_content_keeps_version() -> None:
    reg = make_registry()
    first = reg.upsert_chunk("doc::c0000", "doc", "hello world")
    second = reg.upsert_chunk("doc::c0000", "doc", "hello world")
    assert second.version == first.version == 1
    assert second.content_hash == first.content_hash


def test_upsert_changed_content_bumps_version() -> None:
    reg = make_registry()
    first = reg.upsert_chunk("doc::c0000", "doc", "hello world")
    second = reg.upsert_chunk("doc::c0000", "doc", "hello brave world")
    assert second.version == first.version + 1
    assert second.content_hash != first.content_hash


def test_cached_answer_roundtrip_when_valid() -> None:
    reg = make_registry()
    chunk = reg.upsert_chunk("doc::c0000", "doc", "the sky is blue")
    cited = {chunk.chunk_id: chunk.content_hash}

    reg.store_answer("what colour is the sky?", cited, "blue", "cheap-model", 0.001)
    cached = reg.get_cached_answer("what colour is the sky?", cited)

    assert cached is not None
    assert cached.answer == "blue"
    assert cached.model == "cheap-model"


def test_cached_answer_invalidated_after_chunk_edit() -> None:
    reg = make_registry()
    chunk = reg.upsert_chunk("doc::c0000", "doc", "the sky is blue")
    cited = {chunk.chunk_id: chunk.content_hash}
    reg.store_answer("what colour is the sky?", cited, "blue", "cheap-model", 0.001)

    # Document is edited: chunk hash changes, so the answer must go stale.
    edited = reg.upsert_chunk("doc::c0000", "doc", "the sky is green")
    assert reg.are_valid(cited) is False
    assert reg.get_cached_answer("what colour is the sky?", cited) is None

    # Re-asking under the new hash misses as expected.
    new_cited = {edited.chunk_id: edited.content_hash}
    assert reg.get_cached_answer("what colour is the sky?", new_cited) is None


def test_purge_stale_answers_counts_and_removes() -> None:
    reg = make_registry()
    stale_chunk = reg.upsert_chunk("stale::c0000", "stale", "old text")
    fresh_chunk = reg.upsert_chunk("fresh::c0000", "fresh", "stable text")

    reg.store_answer(
        "q1",
        {stale_chunk.chunk_id: stale_chunk.content_hash},
        "a1",
        "cheap-model",
        0.001,
    )
    reg.store_answer(
        "q2",
        {fresh_chunk.chunk_id: fresh_chunk.content_hash},
        "a2",
        "cheap-model",
        0.001,
    )

    reg.upsert_chunk("stale::c0000", "stale", "new text")
    assert reg.purge_stale_answers() == 1

    # The fresh answer remains reachable.
    cached = reg.get_cached_answer(
        "q2", {fresh_chunk.chunk_id: fresh_chunk.content_hash}
    )
    assert cached is not None and cached.answer == "a2"


def test_cache_miss_when_chunk_deleted() -> None:
    reg = make_registry()
    chunk = reg.upsert_chunk("doc::c0000", "doc", "text")
    cited = {chunk.chunk_id: chunk.content_hash}
    reg.store_answer("q", cited, "a", "m")
    reg._conn.execute("DELETE FROM chunks WHERE chunk_id = ?", (chunk.chunk_id,))
    reg._conn.commit()
    assert reg.get_cached_answer("q", cited) is None
