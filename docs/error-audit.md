# Error audit: where the V1.2 weaknesses come from (2026-12-18, free analysis, $0 spent)

Method: replayed the saved V1.2 runs from the disk LLM cache (`eval/audit_replay.py`, tracker cap 0 so any paid
call would have raised), then read every item where arms disagreed, every item all arms missed, and every
"unanswerable" item some arm answered. Scripts: `eval/audit_*.py`; outputs: `results/audit_*.json`.
Old-retriever runs are used throughout (the only arms that have all four models).

## Finding 1: the model "tie" is mostly a scoring and label artifact, not model quality
- **Scorer false negatives.** Correct answers marked wrong because gold phrases contain function words or
  inflections the answer rephrases: "they are ignored" vs "...are ignored", "separate" vs "separates",
  "sudo.conf file" vs "sudo.conf", "purposes" vs "purpose". Scorer v2 (stemming + function-word stopwords) is
  strictly looser, so it can only flip wrong->right; the flips were then read by hand:

  | Arm | v1 acc | v2 acc | flipped up |
  |---|---|---|---|
  | flash | 84.1% | 87.4% | 5 |
  | tiered | 83.4% | 87.4% | 6 |
  | v4-pro | 82.8% | 84.8% | 3 |
  | Opus | 81.5% | 86.8% | **8** |

  Hand check: all 5 flash flips and 7 of 8 Opus flips are genuinely correct answers; Opus r161 is a false pass
  (the answer says the function is *not* in the context but mentions its name). So Opus gained most, and the
  "Opus scores lowest" result in PR #2 was partly a scorer bias against longer, paraphrased answers. A hard-negative
  probe (answers scored against a different question on the same doc) shows v2 false-passes 3.2% vs 2.4% for v1. **Caveat:** v2 rules were written after reading
  these failures, so treat them as a fix for known bugs, not a clean held-out result; a judge or human check on
  the audited items is the remaining validation.
- **Unanswerable labels are wrong for 4-6 of 21** (my judgement after seeing outputs; r020 and r064 are arguable). The writer judged answerability against one passage, but the
  answer exists elsewhere in the corpus (e.g. the GC leak-detection env var, `call_rcu` default thread count).
  Every arm "failed" these identically, which is why abstention was a flat 71.4%. On the 15 valid ones every arm abstains correctly.
- **Bad gold on at least one item** (THREAD_LOCAL_ALLOC: gold is a descriptive phrase that does not answer the question).
- **Retrieval misses:** 12 of the 16 answerable questions every arm got wrong never had the gold chunk in the
  top 5 (mostly "which directive appears in the systemd settings list", where the target chunk is a bare list
  of option names with little semantic content to match, plus multi-hop questions where one of two chunks is missing).

## Finding 2: routing cannot pay off here, by construction
Offline router simulation (n=145 after removing the 6 mislabeled; `eval/audit_router_sim.py`):

| Router reason | n | flash right | Opus right | Opus fixes | Opus breaks |
|---|---|---|---|---|---|
| accepted | 98 | 96 | 95 | 0 | 1 |
| flagged_unanswerable | 24 | 15 | 15 | 0 | 0 |
| citation_check_failed | 23 | 21 | 20 | 0 | 1 |

Opus fixed **zero** items the flash draft got wrong, and broke two. Both models see the same top-5 context, so
the errors left are retrieval misses (neither model can answer without the evidence) and noise. 9 of the 24
"flagged unanswerable" are retrieval misses where abstaining is the right call given the context; 23 citation-check
failures are mostly correct answers the token-containment check could not verify. Policies (accuracy / cost, all n=145):
flash-only 91.0% / $0.026; Opus-only 89.7% / $1.24; current router 90.3% / $0.47; escalate only on
citation failure 90.3% / $0.23. Differences are 1-2 questions. What escalation *does* buy is tighter citations (PR #2),
not accuracy.

## Finding 3: cache over-invalidation is mostly a small-corpus effect
Editing one chunk invalidates (mean questions per edit; `eval/audit_cache_keys.py`):
- synthetic corpus (75 chunks, 108 questions): top-5 key 9.3 (8.6%) vs cited-only key 2.3 (2.2%);
- real corpus (1037 chunks, 151 questions, edits to the 69 gold chunks): top-5 key 3.0 (2.0%).
So the 9.6% figure came from a dense 75-chunk corpus; at 1000 chunks the same key design wastes ~2% per edit.
Keying on cited chunks would cut it further but is **not recommended**: a cited-only key misses a newly inserted
superseding doc, which the retrieval-keyed design catches. At ~2% waste on a realistic corpus it is not worth building. Caveat: edited chunks here are gold chunks, which are retrieval-hot, so 2.0% is probably an upper bound.

## What this means for the claims
- Supportable: write-invalidate gating removes stale answers (0% vs 95% naive, synthetic corpus); a cheap model
  matches Opus on extractive QA once retrieval succeeds; escalating the *model* adds citation quality but no accuracy.
- Not supportable yet: any ranking of the models, and the 71%/84% headline numbers from PR #2 (affected by scorer bias and label errors).
- Where to invest next: retrieval (the dominant error source), a validated question set, and a judge-validated scorer.
