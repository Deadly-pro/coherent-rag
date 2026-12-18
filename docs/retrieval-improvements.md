# Retrieval improvements (2026-12-18)

Free sweep (`eval/retrieval_sweep.py`, no LLM calls): recall@k = all gold chunks in top-k, answerable questions
only. Variants were chosen on DEV (even-indexed questions) and reported on TEST (odd). Real set n=130
(65 dev / 65 test); synthetic set n=96.

| Variant | Real all@5 | Real all@8 | Synthetic all@5 |
|---|---|---|---|
| baseline | 89.2% | 93.8% | 96.9% |
| + contextual header (doc title prepended to the indexed text) | **92.3%** | 95.4% | 95.8% |
| + identifier-aware BM25 tokens | 90.0% (alone) / no gain on top of header | - | no change |
| header + BM25 weight 1.5 | 90.8% | 93.1% | 95.8% |
| header + candidate pool 50 | 91.5% | 94.6% | 95.8% |

**Adopted:** contextual header only (default `contextual_header=True`). Only the *indexed* text gets the
header; returned text and content hashes are the raw chunk, so the cache/registry are unaffected.
Not adopted: identifier tokens, BM25 weight, bigger pool (no gain; ponytail). k=8 helps more (95.4%) but
costs ~60% more context tokens per query, so it is left as a config choice.

**End to end (flash arm, same 151 questions, the only paid run, ~$0.02):** accuracy 84.1% -> 86.1%,
citation precision 75.8% -> 80.7%, abstention 71.4% -> 76.2%. 7 questions fixed, 4 broken.

## Caveats
- +3.1 points recall is ~4 questions out of 130; the end-to-end +2 points (7 fixed vs 4 broken) is not
  statistically significant (exact McNemar p ~ 0.55). Treat as "probably helps a little", not proven.
- The header cost a small drop on the synthetic corpus (96.9% -> 95.8%, 1 question), whose docs share boilerplate.
- Only the flash arm was re-run (budget: $2.89 of $3 used). The oracle/mid/tiered arms were not re-run on the new
  retrieval, so the V1.2 comparison table still reflects the old retriever.
- Not tried: a cross-encoder reranker (needs a new model download, to be approved), chunk-size changes
  (changes chunk ids, so gold labels would need remapping), query rewriting.
