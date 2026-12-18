# Is the plan effective? Checked 2026-12-18 (free local checks, $0)

| Proposed step | Verdict | Evidence |
|---|---|---|
| Judge pass on the ~40 audited items | **Partly.** Selection-biased: it only checks items we already suspect, never items the scorer wrongly passes | Hard-negative probe (score each answer against a *different* question on the same doc): false-pass rate 2.4% (scorer v1) -> 3.2% (v2). v2 is slightly looser; only a random-sample judge would show that |
| Retrieval retry (k=12 when flash abstains) | **Likely** (recall only; the paid run must also show the 15 valid unanswerables still abstain with more context) | recall (all gold in top-k) with headers: k=5 92.3%, 8 95.4%, 10 96.2%, 12 97.7%, 20 99.2%. The 3 still missed at k=12 are ill-posed questions ("which directive is in the systemd checklist") |
| Mutation test on real docs | **No.** It re-proves a tautology | The cache key contains the *current* hashes of the retrieved chunks, so an edited retrieved chunk always changes the key. With a fresh index, a gated hit means the same prompt the model would see now, so 0% stale is guaranteed by construction. **Real failure mode:** index lag. If a superseding doc is inserted but the index is not yet rebuilt, the old top-k still validates and the stale answer is served |
| Key the cache on cited chunks to cut over-invalidation | **No, harmful.** Retracted | A cited-only key misses a newly *inserted* doc that supersedes the answer. The retrieval-keyed design catches it, because the new chunk enters the top-k and changes the key |
| Opus re-run on the new retrieval ($1.30) | **No** | Opus fixed 0 flash errors in the audit; a consistent table changes no conclusion |

## What actually limits the project
1. **The cache's value is unmeasured.** Exact-query keys only hit on identical repeat questions; real users paraphrase.
   Stale rate is trivially 0, and hit rate / money saved was never measured.
2. **The baseline is a strawman.** No production system uses a never-expiring cache; the fair baselines are a
   TTL cache and a semantic (embedding-similarity) cache.
3. **The idea is not novel.** Keying cache entries on source-doc hashes or a corpus version is standard practitioner
   advice, and preprints study freshness-aware semantic caching (FreshCache) and report false-hit / unsafe-served rates.
   The project's value is a careful, reproducible measurement, not a new mechanism.
4. **The scorer is unvalidated** in both directions (false fails and false passes).

## Better strategy: one thesis, one decisive experiment
Thesis: *"A semantic cache gated on retrieved-chunk hashes gets paraphrase hits without serving stale or wrong answers."*

Free first check (`eval/audit_semantic_falsehits.py`): 110 hard-negative pairs (different questions written from the
same passage, different gold answers). A plain semantic cache would serve the wrong answer for 36.4% of them at
similarity >= 0.80 (22.7% at 0.85, 4.5% at 0.90). Requiring the same top-5 chunk set cuts that to 0.9%. The open
question, which costs cents to answer, is whether true paraphrases also keep the same top-5 set; if they don't,
the gate kills the hit rate and the thesis fails. That is what makes the experiment decisive.

Workload simulation (cheap: flash only, plus about 300 paraphrases):
- query stream with Zipf-distributed repeats and paraphrases of the real-doc questions, interleaved with edits
  (value changes, inserted superseding docs, deletions);
- arms: no cache, exact cache with TTL, semantic cache (similarity threshold), semantic cache + hash gating, exact + hash gating;
- metrics (literature names): hit rate, unsafe-served rate (share of queries given a wrong cached answer),
  conditional false-hit rate, cost and latency saved;
- plus a free index-lag property test covering edits (caught by `are_valid`) and inserts (not caught: needs an
  index-version check in the key).

Also: retrieval retry (verified to help), a random-sample judge to validate the scorer (agreement, both error
directions), drop or repair the ill-posed questions using written rules, and spend the remaining effort on the README,
one chart and an interview walk-through. Estimated spend: about $0.25 of the $2 (paraphrases a few cents, flash regenerations, judge sample ~$0.15).

## Sources (search snippets, preprints unreviewed)
- FreshCache, freshness-aware semantic caching: https://arxiv.org/abs/2607.04281
- Claim persistence after source revocation: https://arxiv.org/pdf/2612.12564
- Doc-hash keyed invalidation (practitioner): https://discuss.huggingface.co/t/semantic-answer-caching-in-production-rag-worth-it-or-stick-to-embedding-rerank-caches/180273
- Semantic cache invalidation write-up: https://nikhiljain180.github.io/AI-series/articles/06-semantic-cache-invalidation.html
