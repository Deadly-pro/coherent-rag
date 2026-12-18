# Cache experiment: can a semantic cache serve paraphrases without serving wrong or stale answers?

Real docs (21 files, 1037 chunks), `deepseek-v4.1-flash`, old retriever (no header) so warm answers are free.
Stream = a flash-written paraphrase and an exact repeat of each of 130 answerable questions, shuffled. Scripts:
`eval/paraphrase.py`, `eval/cache_sim.py`; data: `results/cache_sim*.json`. Spend for this whole phase: ~$0.13.
**Wrong served** = a cache hit whose answer fails the *current* gold while a freshly generated answer passes (so model
errors are not blamed on the cache). Scorer v2 (see below for its error rates). Single run, n=195-260 queries per cell.

## Scenarios
- **S0 (no changes, half the questions pre-cached):** the other half's paraphrases can only be answered by a *sibling*
  question about the same passage, so a hit there is a false hit. This is the hard-negative test.
- **S1 (12 chunks edited, index rebuilt):** a literal answer span replaced with `ZETA-n`. Stale-answer test.
- **S2 (12 superseding "correction" chunks inserted, index rebuilt):** old chunks unchanged, new chunk enters the top-5.
- S3 (inserts with a lagging index) was run but is **not informative**: a fresh recompute is equally stale, so no cache can be blamed. Dropped from the conclusions.

## Results (tau = 0.90 unless stated; full grid in the json files)
| Design | S0 hit / paraphrase hit | S0 wrong served | S1 wrong served | S2 wrong served |
|---|---|---|---|---|
| exact, never expires | 33% / 0% | 0% | 1.9% | 3.9% |
| exact + TTL (50 queries) | 7% / 0% | 0% | 0% | - |
| **exact + hash gate (the V1 design)** | 33% / 0% | 0% | **0%** | **0%** |
| semantic, no gate | 69% / 54% | 1.5% (8.8% at tau 0.85) | 5.0% | 8.9% |
| semantic + "chunks still valid" gate | 69% / 54% | 1.5% | 0.8% | **8.9%** |
| **semantic + same-top-5 + hash gate** | 46% / **19%** | **0%** | **0%** | **0%** |

## What this shows
1. **The V1 design (exact key + hash gate) is safe but only hits identical repeats.** Paraphrase hit rate is 0%, so
   its practical value depends on how often users repeat questions verbatim.
2. **A plain semantic cache is dangerous**: 5-9% of all queries got a wrong answer when documents changed, and at
   tau=0.85 it answered 8.8% of sibling-question hits wrongly even with no changes. Raising tau to 0.95 cuts that to
   0.5% but does not remove it.
3. **"Chunks still valid" is not enough.** It stops edits (S1: 0.8%) but fails on inserts (S2: 8.9% wrong), because a
   superseding chunk leaves every old hash valid. Gating on *identical retrieved context* (`cache.gate_ok`) fixes it in the simulation,
   with a unit test showing the failure mode. `gate_ok` is not used by the pipeline; the pipeline's exact key already
   embeds the retrieved hashes.
4. **The safe gate costs most of the paraphrase hits**: 19% vs 54%. Safety and hit rate trade off; there is no free lunch
   with a retrieval-set gate, because a paraphrase often retrieves a slightly different top-5.
5. **Money saved is small with a cheap model**: a flash answer costs ~$0.0002, so the 46% hit rate saves ~$0.0001 per
   query; at Opus prices (~$0.008) it saves ~$0.004 per query. The larger win is latency (~3 s per avoided call).

## Honest caveats
- The stream is synthetic (130 questions, 1:1 paraphrase/repeat mix, 12 edits in 260 queries is a very high change rate);
  hit rates will differ on real traffic. Paraphrases are written by flash. Single run, no CIs on these cells.
- The "same top-5" gate is stricter than needed; a looser overlap rule was not explored.
- Not novel: freshness-aware semantic caching is studied in recent preprints; this is a small reproducible measurement
  on one corpus, not a new mechanism.

## Scorer check (random sample, `eval/judge_check.py`, haiku as judge, n=40+40)
Scorer v2 passes: judge agrees on 39/40 (97.5%; the disagreement is the r161 false pass). Scorer v2 fails: the judge
calls 10/40 (25%) correct (e.g. "src_simple()" vs gold "src_simple() function", "EFI/BOOT" vs a placeholder path). So the
scorer is conservative: reported accuracies are lower bounds (roughly 3 points). The judge is itself imperfect (it also
accepted r166, which omits "Linux 2.2.12"), so treat 25% as an upper-ish estimate.

## Retrieval retry (`eval/retry_k.py`, flash, n=145 after removing mislabeled items)
k=5: 91.7%; **retry with k=12 only when flash abstains: 93.8%** (3 fixed, 0 broken, 21 retries); k=12 always: 94.5%.
All 15 valid unanswerable questions still abstain under every policy. Cost impact negligible with flash.
