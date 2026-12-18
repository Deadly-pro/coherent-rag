# Why retrieval is the bottleneck, and what fixes it (free analysis, $0)

Script `eval/retrieval_fixes.py`; raw `results/retrieval_diagnosis.json`, `results/retrieval_fixes_dev.json`, `results/retrieval_fixes_test.json`.
Pool 20 per ranker, matching production `search()`. Fixes were tuned on hard-dev (n=49); the two dev winners were then run once on hard-test
(n=48) and checked on the real single-fact set (n=130). **Caveat:** the questions were written by an LLM reading the chunks, so they echo
chunk wording; that favours keyword matching more than real user phrasing would.

## Evidence (measured)
**Hard set, 97 questions, top 5:** 48 questions miss at least one gold chunk, but only 4 find none. 44 are *partly found*.
62 missed gold chunks: **40 rank 6-10, 16 rank 11-20, 6 beyond the pool**. So the right chunk is usually just under the cut.

**What fills the 5 slots on missed hard questions (240 slots):**
| Occupant | Slots |
|---|---|
| Another gold chunk of the same question (the found part) | 60 (25%) |
| Same document, not gold | 126 (53%) |
| A different document | 54 (23%) |

The retriever mostly finds the right *document*; it loses *within* the document, where many chunks look alike (e.g. systemd: lists of similar
settings; systemd missed 15/31 hard gold chunks, openvpn 8/21, pcre2 3/5). Five slots must also cover two or three facts, so one fact crowds
out the other.

**Real single-fact set (n=10 missed questions, too few to generalise):** 6 find no gold chunk, 5 of 10 missed chunks rank 6-10 and 5 rank
11-20; 27 of 50 occupying slots are from other documents, i.e. a different failure mix from the hard set (topic confusion, not slot budget).

**Do labels get lost?** A question term appears only in the section heading above a chunk, not in the chunk: 13 of 62 missed hard chunks
(21%) and 3 of 10 missed real chunks. A real effect for a minority of misses.

Chunk length is not a factor (median 690 characters for misses vs 671 for hits, earlier sweep).

## Fixes tried (top-k strict recall, all gold chunks returned)
| Fix | Hard dev k=5 | Hard dev k=8 | Real k=5 | Real k=8 |
|---|---|---|---|---|
| baseline | 53.1% | 71.4% | 92.3% | 95.4% |
| F1 split on "and"/commas, equal budget | 59.2% | 77.6% | 90.8% | 93.1% |
| F1b split, 3 chunks per part (about 7.7 chunks) | 75.5% | 75.5% | 87.7% (3.7 chunks) | 87.7% |
| F2 section path in indexed text | 49.0% | 67.3% | 90.8% | **97.7%** |
| F3 keyword weight x2 on code-like queries | 53.1% | 71.4% | 92.3% | 95.4% |
| F3b keyword weight x3 | 53.1% | 73.5% | 92.3% | 94.6% |
| F2 + F3 | 51.0% | 67.3% | 90.8% | 96.9% |
| F1 + F2 | 57.1% | 67.3% | 89.2% | 95.4% |

**Test half, run once (n=48):** baseline 47.9% (k=5) / 66.7% (k=8); F1b 70.8% at 7.7 chunks; F2 45.8% / 66.7%.

## Reading
- **Mostly a slot-budget problem on multi-fact questions.** Handing over more chunks fixes most of it (k=8 beats k=5 by 18-19 points on hard
  questions; earlier flash answer arms: top-12 reached 78% vs 58%). F1b looks strong (70.8% test) but it returns 7.7 chunks; against the
  baseline at k=8 (66.7% test) the gain is only about 4 points, within noise at n=48. **Most of F1b's gain is extra chunks, not smarter search.**
- The one idea that beat equal-budget by a lot is *split + per-part reranking* (earlier sweep: 75% at k=5 vs 51%). Reranking only helps
  once each part is searched separately.
- **F1b hurts on single-fact questions** (87.7% vs 92.3%) because an unsplit question gets only 3 chunks. It needs a floor of 5 for
  unsplit questions before it could be adopted.
- **F2 (section path) is inconsistent:** it hurts the hard set (49% vs 53% dev, 46% vs 48% test) but helps the real set at k=8 (97.7% vs 95.4%,
  3 questions). Not adopted; the hard set's loss and the real set's gain are both within noise.
- **F3 (keyword weighting) is a null**, matching the earlier real-set finding. Do not spend more time on it.

## Recommendation
1. For multi-part or abstaining questions, retrieve 8-12 chunks (the retry at 12 is already in the pipeline behind `retry_k`).
2. If token cost matters, split + per-part rerank at k=5 gets the same recall with about half the chunks, at the price of a reranker and a splitter.
3. Do not pursue keyword weighting or section-path prefixes without a new reason.
4. Next free experiments: a within-document disambiguator (rerank only the same-document candidates against the full question) since 53% of
   missed-question slots go to same-document non-gold chunks; and checking whether real users' multi-fact questions look like these templates.
