# Offline hypothesis results (H1, H2, H3, H6): no model calls, $0 spent

Run 2026-12-18 on saved outputs (`results/audit_raw.json`, `results/cache_sim_half.json`). Same n=145 evaluable items and scorer v2
as `error-audit.md`. All findings are on data that suggested the hypotheses, so none is a held-out confirmation.

## H1. Do not escalate on abstention: supported on this data, not confirmed
Router reasons that occurred: `accepted` 98, `flagged_unanswerable` 24, `citation_check_failed` 23. **`low_confidence` never fired.**

| Reason | n | flash correct | Opus correct | Opus fixed / broke |
|---|---|---|---|---|
| accepted | 98 | 96 | 95 | 0 / 1 |
| flagged_unanswerable | 24 (15 truly unanswerable) | 15 | 15 | 0 / 0 |
| citation_check_failed | 23 | 21 | 20 | 0 / 1 |

| Policy | Accuracy | Cost | Cost vs Opus-only |
|---|---|---|---|
| flash only | 91.0% | $0.026 | 2% |
| current router | 90.3% | $0.473 | 38% |
| no escalation on abstain (= citation failures only) | 90.3% | $0.235 | 19% |
| Opus only | 89.7% | $1.237 | 100% |

Dropping abstention escalation halves the cost at identical accuracy and clears the 30% bar. But Opus fixed zero errors in any
bucket, so the honest reading is stronger: no escalation rule helps here, and flash alone is the best point. Dev/test halves agree
(test: 93.1% for all policies). A held-out set is still needed (H4).

## H3. Self-reported confidence: uninformative here
- Across all 145 drafts, AUROC 0.82, but that is driven by 6 abstentions reporting confidence 0.0.
- Among the 121 answered drafts, only 4 were wrong (confidences 0.86, 0.93, 0.93, 0.99); AUROC 0.82 with a bootstrap 95% CI of
  [0.48, 1.00]. Too few errors to say anything. The threshold 0.55 never fired and cannot be tuned from this data.
- Decision: treat the confidence signal as unvalidated. It cannot be dropped or tuned until a set with more errors exists (H4).

## H2. Retrieval retry: now in the pipeline, behind a flag
`answer_question(..., retry_k=12)` (tiered mode): if the workhorse draft abstains, retrieve 12 chunks and ask the workhorse again
before the router decides. Off by default. Two unit tests (`tests/test_retry.py`): one retry with more chunks on abstain, none by
default. The measured effect remains the earlier flash result (91.7% -> 93.8%, 3 fixed, 0 broken, 21 retries); the pipeline path
itself has **not** been run against a model, since that would cost money.

## H6. What the cache is worth under different traffic
From `cache_sim_half.json` (conditional rates, no edits): exact-key repeat hit 100% (80% after 12 inserted chunks); paraphrase hit
0% exact, 53.8% semantic ungated (3 wrong in the stream), 18.5% semantic with the same-top-5 gate (15.4% after inserts), 0 wrong.
Overall hit rate is linear in traffic mix, so the gate's gain over the exact key is `paraphrase share x 0.185`:

| Paraphrase share of traffic | Extra hit rate from gated semantic cache | Latency saved per query (about 3 s per hit) |
|---|---|---|
| 5% | +0.9 pts | 0.03 s |
| 10% | +1.9 pts | 0.06 s |
| 20% | +3.7 pts | 0.11 s |
| 40% | +7.4 pts | 0.22 s |

Conclusion: the semantic gate is only worth its complexity if real traffic is paraphrase-heavy (30%+), which we have no evidence for.
Pass rule from `failure-analysis.md` (paraphrase hit above 15%) is met, but the absolute gain is small and the zero-wrong bound is
still about 4.6% from 65 uncached paraphrases. Recommendation: keep the exact key; leave the semantic gate as an eval-only finding
until traffic data exists. The ungated semantic cache is not safe at any share.

## What this changes
- The cost criterion failure is fully explained by escalating abstentions (H1), and beyond that by Opus adding nothing.
- Still open and needing money or new questions: H4 (headroom), H5 (closed-book), H7 (second scorer).
