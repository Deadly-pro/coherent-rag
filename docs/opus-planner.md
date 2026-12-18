# Does a strong model plan better? Opus as question splitter (hard set)

Script `eval/h4_opus_planner.py`, raw `results/h4_opus_planner.json`. Opus (`claude-opus-5-5`) splits each of the 97 hard questions into
sub-queries with the same prompt flash used; retrieval is split + per-part rerank, merged to k. Cost **$0.41** (my estimate was $0.21;
Opus output tokens ran about twice what I assumed). Cumulative spend $4.407 of the $4.90 cap.

Pre-set rule: Opus is a better planner only if it beats flash by >= 8 points of strict recall@5 on the **test** half.

| Planner | Dev k=5 | Test k=5 | All k=5 | All k=8 |
|---|---|---|---|---|
| Current retriever (no split) | 51.0% | 47.9% | 50.5% | 63.9% |
| Flash splits | 71.4% | 54.2% | 62.9% | 74.2% |
| **Opus splits** | 69.4% | 70.8% | 70.1% | 82.5% |
| Rule split ("and"/commas) | 75.5% | 75.0% | 75.3% | 86.6% |

(Dev/test of the no-split row from `results/h4_flash_retrieval.json`; Opus averaged 2.24 sub-queries per question vs 2.35 true parts.)

## Reading
- **The pre-set rule is technically met:** test half, Opus 70.8% vs flash 54.2% (+16.6 points).
- **But that result is not robust, and I would not claim it.** On dev Opus is *behind* flash (69.4% vs 71.4%). Flash's own dev/test numbers differ by 17
  points (71.4% vs 54.2%), which shows how noisy a 48-question half is. Across all 97 the gap is +7.2 points, just under the 8-point bar.
- **Opus does not beat the dumb rule** (70.1% vs 75.3% all). These questions are templated "A, and B?", so a regex split is already near what a planner can do.
- Honest conclusion: a strong planner helps over a weak planner somewhat (about +7 points, all data) but the evidence is within noise and the planner
  adds no value over a simple rule on this question style. Whether Opus plans better on *unscripted* questions is untested and is the open question.
- It also supports the earlier finding that simply handing over more chunks is competitive: top-12 with no planner reached 78% answer accuracy.
