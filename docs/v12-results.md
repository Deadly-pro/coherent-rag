# V1.2 decisive test: results (2026-12-18)

> **Partly superseded.** Accuracies here use scorer v1. Scorer v2 gives 87.4 / 87.4 / 84.8 / 86.8% (flash / tiered / mid / Opus), see
> [error-audit.md](error-audit.md). The "Next" list at the bottom is stale: the over-invalidation fix and the routing idea were
> examined in [strategy-review.md](strategy-review.md), [cache-experiment.md](cache-experiment.md) and
> [failure-analysis.md](failure-analysis.md).

Setup: 21 real docs (`data/corpus_real/`, copied from local `/usr/share/doc`: gc, limine, sudo, systemd,
cryptsetup, openvpn, pcre2, ...; ~640 KB, ~1000 chunks). 151 questions written by `gemini-3.8-flash`
(a third family) from sampled passages without seeing any pipeline output; each answerable question needs a
verbatim evidence quote matching exactly one chunk. 116 single-chunk, 14 multi-chunk, 21 unanswerable
(LLM-written, **not machine-validated**). Same items, prompt and retrieval (top-5 hybrid) for every arm,
temperature 0, single run. Spend this phase: ~$1.96 (cumulative $2.86 of the $3 cap).

Pre-registered criterion (in `eval/v12_run.py` before running): tiered within 2 points of oracle, paired
bootstrap CI excludes a loss > 5 points, and cost <= 30% of oracle.

| Arm | Accuracy (95% Wilson) | Cost | Cost / correct |
|---|---|---|---|
| deepseek-v4.1-flash (workhorse) | 84.1% [77.4, 89.1] | $0.028 | $0.0002 |
| deepseek-v4-pro (mid) | 82.8% [76.0, 88.0] | $0.395 | $0.0032 |
| claude-opus-5-5 (oracle) | 81.5% [74.5, 86.9] | $1.303 | $0.0107 |
| tiered (flash, escalate to opus) | 83.4% [76.7, 88.5] | $0.512 | $0.0041 |

Paired tests (exact McNemar, n=151): no pair differs significantly (smallest p = 0.22, workhorse vs oracle,
5 vs 1 discordant items). Tiered minus oracle: +1.99 pts, bootstrap CI [-0.7, +5.3].

## Verdict
- **Quality parity: yes.** The test now has headroom (not a ceiling), yet the cheap model is statistically
  indistinguishable from Opus. This supports "the cheap checkpoint is strong", and does not support
  "the oracle adds accuracy" on this task.
- **Pre-registered criterion: NOT met**, on cost: tiered is 39% of oracle cost, not <= 30%, because 33% of
  queries escalate and escalation precision is only 28%. Routing is not paying for itself; the workhorse
  alone meets quality at 2% of oracle cost.
- **Escalation effect:** tiered raises citation precision (92.6% vs 75.8% workhorse) and citation-level
  faithfulness (98.4% vs 81.0%), because the oracle cites more tightly. That is a real, separate benefit if
  citations matter; it did not move answer accuracy.
- **Where errors come from:** retrieval recall@5 is 89.2% (gold chunk(s) in top-5). When the gold chunk is
  retrieved, accuracy is 91-94% for every model. 12 of the 16 answerable questions all four arms got wrong were
  retrieval misses. The bottleneck is retrieval and question/scorer noise, not the model tier.

## Caveats (read before quoting any number)
- n=151, single run: differences under ~5 points are not resolvable. Multi-hop is only 14 questions.
- Questions came from one LLM; some are under-specified. Unanswerable questions are unvalidated, and all arms
  score identically on them (71.4%), which suggests label noise rather than model behaviour.
- Scorer is deterministic token containment. A bug was found by inspecting failures: golds with no token of
  4+ characters (e.g. "`U` key") were unscorable. Fixed (+1 correct for every arm, conclusions unchanged);
  first-pass numbers are kept in `results/v12_scorer1.json`. Paraphrased correct answers can still be
  marked wrong; no cross-family judge or human check was run (budget).
- Real docs are public and may be in model training data, so this does not measure "unseen" knowledge,
  although retrieval-grounded questions about exact flags/values limit how much memory helps.
- Gemini wrote the questions and was not an evaluated arm, but families other than DeepSeek/Claude were not tested.

## Next
1. Improve retrieval (recall@5 89%): k=8, reranker, or chunk-size tuning; it is the largest error source.
2. Validate the unanswerable set by hand and add a cross-family judge on a 50-item sample.
3. Revisit routing: only escalate when citations fail or retrieval is weak; re-test against the 30% cost bar.
4. Fix the cache over-invalidation (key on cited chunks) and re-run the mutation replay on real docs.
