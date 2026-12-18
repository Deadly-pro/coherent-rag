from coherent_rag.cache import gate_ok
from coherent_rag.registry import Registry


def test_gate_catches_edit_and_insert_but_validity_alone_misses_insert():
    reg = Registry(":memory:")
    reg.upsert_chunk("a::c0", "a", "Limit is 16 bytes.")
    reg.upsert_chunk("b::c0", "b", "Unrelated.")
    stored = {c: reg.get_chunk(c).content_hash for c in ("a::c0", "b::c0")}
    assert gate_ok(reg, stored, dict(stored))                       # nothing changed -> serve
    # insert: a superseding chunk enters the retrieved set; every stored hash is still valid
    reg.upsert_chunk("e::c0", "e", "Correction: limit is now 32 bytes.")
    now = {**stored, "e::c0": reg.get_chunk("e::c0").content_hash}
    assert reg.are_valid(stored) and not gate_ok(reg, stored, now)  # validity-only would serve a stale answer
    # edit: a stored chunk changes
    reg.upsert_chunk("a::c0", "a", "Limit is 64 bytes.")
    assert not gate_ok(reg, stored, {c: reg.get_chunk(c).content_hash for c in stored})
