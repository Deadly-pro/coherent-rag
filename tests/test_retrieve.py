from coherent_rag.retrieve import rrf_fuse


def test_rrf_rewards_agreement_and_is_deterministic():
    s = rrf_fuse(["a", "b", "c"], ["b", "a", "d"], k=60)
    assert s["a"] == s["b"] > s["c"] == s["d"]
    assert s["a"] == 1 / 61 + 1 / 62
    assert rrf_fuse(["a"], []) == {"a": 1 / 61}


def test_header_is_indexed_but_not_returned():
    from coherent_rag.registry import Registry
    from coherent_rag.retrieve import HybridRetriever
    reg = Registry(":memory:")
    reg.upsert_chunk("zebra_guide.md::c0000", "zebra_guide.md", "Stripes are used for camouflage.")
    reg.upsert_chunk("car_guide.md::c0000", "car_guide.md", "Stripes are used for racing livery.")
    for i in range(4):  # BM25 IDF is degenerate on a 2-doc corpus
        reg.upsert_chunk(f"f{i}.md::c0000", f"f{i}.md", f"Unrelated filler text number {i} about weather.")
    r = HybridRetriever(reg); r.build_index()
    top = r.search("zebra stripes", k=1, mode="sparse")[0]
    assert top.chunk_id.startswith("zebra") and top.text == "Stripes are used for camouflage."
