from coherent_rag.retrieve import rrf_fuse


def test_rrf_rewards_agreement_and_is_deterministic():
    s = rrf_fuse(["a", "b", "c"], ["b", "a", "d"], k=60)
    assert s["a"] == s["b"] > s["c"] == s["d"]
    assert s["a"] == 1 / 61 + 1 / 62
    assert rrf_fuse(["a"], []) == {"a": 1 / 61}
