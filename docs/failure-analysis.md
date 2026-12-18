# Why the pre-registered criterion failed, and what to test next

Written 2026-12-18 from saved results only. No new model calls. Numbers come from `results/v12.json` (scorer v1 flags) and
the audit files in `results/`. Everything labelled **hypothesis** is untested.

## 1. What was registered, and what happened

Criterion (written into `eval/v12_run.py` before the run): tiered within 2 points of Opus, paired-bootstrap CI excludes a loss
over 5 points, **and** tiered cost <= 30% of Opus cost.

- Quality part: met. Tiered 83.4% vs Opus 81.5% (+2.0, CI [-0.7, +5.3]).
- Cost part: failed. Tiered cost $0.512 vs $1.303, which is 39%.

So the criterion failed on one clause, and that clause is arithmetic, not insight: with Opus about 40x the price of flash, tiered cost is
roughly (escalation rate) x (Opus cost). Passing needed an escalation rate of about 28% or lower. Observed: 50 of 151 = 33%.

## 2. Where the escalations went (new, from saved data)

| Escalated queries (50) | n | flash correct | Opus correct | Opus cost |
|---|---|---|---|---|
| Answerable questions | 32 | 21 | 20 | about $0.30 |
| Unanswerable questions (abstain is correct) | 18 | 15 | 15 | $0.189 |

- 18 of the 21 unanswerable questions were escalated, because the router treats "model abstained" as a failure signal. Opus answered
  them no better than flash (15 vs 15 correct) and cost $0.189, about 37% of the tiered spend.
- On the 32 answerable escalations, Opus got 20 right and flash 21. Escalation bought nothing there either.
- Post-hoc counterfactual: had the 18 abstentions stayed on flash, tiered cost would be $0.327 = **25% of Opus**, under the 30% bar, with
  the same accuracy. This is fitted to the run that exposed it, so it is a hypothesis (H1), not a result.

## 3. What went wrong: the assumptions

| # | Assumption we made | What the data says | Consequence |
|---|---|---|---|
| A1 | The model is the bottleneck, so a stronger model fixes weak answers | With the gold chunk retrieved, every model scores 91-94%. 12 of 16 all-arm-wrong answerable questions were retrieval misses. Opus fixed 0 of flash's errors and broke 2 (audit, n=145) | The escalation signal fires on retrieval failures, which the oracle cannot fix because it reads the same 5 chunks |
| A2 | "Abstained" and "low confidence" mean the answer is wrong | Abstaining is the correct behaviour on unanswerable questions | The router paid for 18 pointless escalations |
| A3 | Self-reported confidence under 0.55 is a useful signal | Never calibrated. We did not measure whether confidence predicts error | Threshold is a guess, so the escalation rate was uncontrolled |
| A4 | The task can reveal a quality gap between tiers | Most questions are single-chunk extraction (116 of 151). Flash is near the noise floor (scorer about 3 points low, labels noisy). The multi-chunk subset is 14 | There is no headroom where a strong model could win, so "no difference" is expected, not informative |
| A5 | n=151 can separate the arms | Smallest p is 0.22. With about 10% discordant pairs, detecting a 4-point gap at 80% power needs roughly 500 questions (back-of-envelope) | The study is underpowered for the router question; only large effects are visible |
| A6 | Cost ratio to Opus is the right yardstick | It is dominated by the price ratio. Flash alone is 2% of Opus and as accurate | The criterion measured the router against a baseline nobody would deploy when flash suffices |
| A7 | Savings justify caching and tiering | A flash call is about $0.0002. A 46% cache hit saves about $0.0001 per query. Savings only matter at Opus-class prices, or for latency (about 3 s per avoided call) | The cost story is weak at the workhorse's price; the stronger story is correctness and latency |
| A8 | Cache traffic looks like our test stream | The 1:1 repeat/paraphrase mix, the paraphrases (written by flash), and the 12 edits were all chosen by us. Real hit rates are unknown | Hit-rate numbers are conditional on a synthetic stream. The 0%-wrong result has an upper bound near 4.6% (about 65 uncached paraphrases) |
| A9 | Public docs test retrieval, not memory | Tested in H5 ([h5-closed-book.md](h5-closed-book.md)): flash closed-book scores 20.0% [14.0, 27.7], so the assumption holds for flash | Part of the 87% could be memory, which makes retrieval look less necessary than it is |
| A10 | One scorer is adequate | Judge check: 25% of scorer fails were judged correct; 4-6 of 21 "unanswerable" labels are wrong | Differences under about 3-5 points are not interpretable |

The common thread: we built the router to protect against a weak model, then tested it on a task where the model was not weak. The
real error source (retrieval) sits upstream of both tiers, and the router had no lever on it.

## 4. Hypotheses to test, in order

Each has a pass/fail rule fixed before running. Costs are estimates from measured per-query prices; the spend cap is the user's call.

**H1. Abstention is not a reason to escalate.** Escalate only on citation failure (and maybe low confidence).
- Free test: re-simulate on saved calls (already half done: citation-only gave 90.3% for $0.23 at n=145 vs current 90.3% for $0.47).
- Pass: same accuracy as current within 1 point, cost <= 30% of Opus, on a split that was not used to pick the rule (needs new questions, see H4).

**H2. Retrieval failure should trigger a retrieval retry, not a stronger model.** Retry with k=12 on abstain.
- Already measured on flash: 91.7% -> 93.8%, 3 fixed, 0 broken, 21 retries. Needs a held-out set to confirm and must be wired into `pipeline.py`.
- Pass: gain >= 2 points on fresh questions, no unanswerable question starts answering wrongly.

**H3. Confidence is uninformative, so drop the signal.** Compute AUROC of self-reported confidence against correctness from saved flash outputs.
- Free if confidence was stored (check `results/`); otherwise one flash rerun, about $0.03.
- Pass: AUROC under 0.6 means remove the signal; over 0.7 means tune the threshold on held-out data.

**H4. The task lacks headroom; a harder set can show whether Opus ever helps.** Build 150+ questions that need 2-3 chunks, comparison,
or reading a table, from the 21 docs, plus a closed-book control.
- Cost: question writing about $0.10 (gemini), flash about $0.03, Opus about $1.3 for n=150. Only run the Opus arm if flash falls below about 80%.
- Pass for "tiering is worth having": Opus beats flash by >= 5 points on the hard set, McNemar p < 0.05, **and** a router recovers
  most of that gain at <= 30% of Opus cost. Fail: tiering has no role on this corpus and the writeup says so.

**H5. Closed-book accuracy shows how much is memory.** Flash with no context on the 130 answerable questions, cost about $0.01.
- Pass: closed-book under 30% means the corpus mostly tests retrieval. Over 50% means the corpus is contaminated and results need that caveat.

**H6. Production-style cache value depends on real traffic.** Replace the synthetic stream with a stated traffic model, repeat rate and
paraphrase rate swept over a grid (free replay of saved outputs where cached).
- Pass: the exact-key cache is worth keeping if repeat rate x latency saved clears a stated threshold; the semantic gate is only
  worth adopting if its paraphrase hit rate stays above about 15% at zero wrong across a larger paraphrase sample (n >= 300, so the
  upper bound on wrong answers falls below about 1%).

**H7. Scorer noise sets the resolution floor.** Add the Haiku judge as a second scorer on all arms (about $0.15) and report both.
- Pass: conclusions that survive both scorers are reported; others are marked as unresolved.

## 5. Order of work if budget stays at zero extra

1. H1 and H3 offline, from saved outputs (free).
2. Wire H2 into the pipeline behind a flag, with a unit test (free).
3. H6 as a grid replay (free where cached).
4. H5, then H4, then H7 only if the user raises the cap (about $1.7 total, mostly the Opus arm on the hard set).

## 6. What would make the project complete

A claim that survives its own test. The defensible shape after H1-H5 is one of two stories, both honest:
- "A cheap model plus retrieval retry matches a frontier model at about 2% of the cost on extractive documentation QA, and a
  hash-keyed cache is stale-safe by construction", or
- "On harder multi-chunk questions the frontier model earns its price, and a router recovers X% of the gain at Y% of the cost."

Either needs the held-out questions in H4; without them every tuned rule is fitted to the data that suggested it.
