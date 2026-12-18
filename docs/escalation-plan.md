# Escalation: fix the router, then prove it helps without breaking (plan)

Written 2026-12-18 after consulting the advisor. Two goals: (1) escalation triggers that are justified by a metric, (2) escalation that
adds accuracy without breaking correct answers, at lower cost than always using Opus.

## Where we start (measured)
- On 151 real-doc questions Opus fixed **0** of flash's errors. Its 2 "breaks" (r111, r172) are verbosity/scorer artifacts, not wrong answers.
- **The hard set has no model headroom.** Flash given only the gold chunks scores **100% (97/97)** (`results/h4_gold_context.json`, cost $0.013).
  Every error there is a retrieval error, so no router that swaps in a stronger model can help on it.
- Therefore nothing in the repo can currently test, tune, or prove an escalation rule. A router can only help where there are **fixable
  errors**: flash wrong and Opus right on the *same* context. The first job is a set that has them.

## Done (free, in this PR)
Router split into two routes:
- **Retrieval failure -> cheap retry** (`retry_k`, flash, more chunks). Abstention is no longer escalated: `escalate_on_abstain=False` by default
  (it cost 37% of tiered spend for 0 fixes, `docs/offline-hypotheses.md`).
- **Model failure -> Opus**: low confidence or failed citation check (candidate signals, to be validated below).
- **Accept guard** (`guard=True`): if Opus abstains or returns an unsupported answer while flash's draft was answerable and citation-supported,
  keep flash's draft. This is the structural "without breaking it" protection.
- Tests: abstain accepted by default, opt-in escalation, guard keeps a supported draft, guard allows a supported Opus answer. 25 tests pass.

## Steps still to do (money; needs the cap raised)
| # | Step | Cost | Gate |
|---|---|---|---|
| 3 | Write 60-80 **reasoning** questions over the 21 docs needing operations on 2-3 chunks (comparison, arithmetic, "which satisfies both", conditionals). Gemini writer, evidence-quote check, dev/test split, 10-15 validated by hand. Budget from measured **$0.0075/question written** | about $0.7 | none |
| 4a | Flash and Opus with **gold context** on that set; label which errors are fixable | about $0.35 | **Kill check** |
| 4b | Both models on **retrieved context** (same chunks given to both) plus cheap flash signals: self-consistency (2nd sample), citation support, self-verification prompt, question-type tag, self-reported confidence | about $0.7 | only if 4a passes |
| 5 | Offline: AUROC of each signal for "fixable error"; choose a rule on dev; run test **once** | $0 | |

Total if everything runs: about $1.75, of a stated $2.08 balance. Steps 3 and 4a come first (about $1.05); 4b is spent only if the kill check passes.

## Metrics and pass rule (fixed before running)
- **Gain captured** = (router acc - flash acc) / (Opus acc - flash acc)
- **Cost ratio** = router cost / Opus-only cost
- **Fixes vs breaks** = flash wrong and router right, against flash right and router wrong
- **Useful-escalation rate** = escalations that were fixable / all escalations
- **Pass (test split):** gain captured >= 70%, cost <= 30% of Opus-only, fixes >= 3x breaks.
- **Regression check:** on the 151-question set the new router must escalate rarely and not lower accuracy.
- **Structural rule:** Opus gets the same chunks flash got in that arm. Adding context and adding intelligence are separate arms, otherwise a
  gain cannot be attributed.

## Kill criterion (fixed before running)
If, with gold context, Opus beats flash by **fewer than 8 questions** on the reasoning set, there are too few fixable errors to tune a
router. Conclusion then: escalation has no role on this corpus, flash alone is the answer. Do **not** build another set hunting for a task
where Opus wins; that would be fishing for the result.

## Risks
- Generated reasoning questions may be mislabelled or unscorable by token overlap; hence the hand validation and short-answer rule.
- Opus may win only on a few questions; then the router cannot be tuned (the kill rule covers this).
- Self-reported confidence was uninformative before (4 errors among 121 answers). Better signals may still fail; an honest null is an acceptable result.
