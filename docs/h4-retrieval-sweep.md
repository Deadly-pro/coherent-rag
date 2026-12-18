# H4 retrieval sweep (free, no model calls)

Script `eval/h4_sweep.py`; raw `results/h4_sweep_dev.json`, `results/h4_sweep_test.json`. Hard set, 97 questions: strategies were compared
on the **dev** half (n=49); only the dev winner was run on the **test** half (n=48), once. Strict recall = all gold chunks returned;
partial = mean fraction returned. Chunk-id recall equals evidence-quote recall here because chunking never changed. Chunk size
returned is about the same for all strategies (about 620-650 characters per chunk), so these are equal-token comparisons at the same k.

## Dev results (strict recall)
| Strategy | k=5 | k=8 |
|---|---|---|
| baseline (hybrid + header) | 51.0% | 67.3% |
| rule split on "and"/commas, search each part, merge | 59.2% | 75.5% |
| cross-encoder rerank of a 50-candidate pool (MiniLM-L6) | 40.8% | 53.1% |
| MMR diversity | 34.7% | 53.1% |
| neighbour chunks (top hits plus +-1) | 2.0% | 26.5% |
| split + MMR | 49.0% | 55.1% |
| split + rerank of a combined pool | 42.9% | 53.1% |
| **split, rerank each part, merge** | **75.5%** | **87.8%** |

## Test (winner only, run once)
| | baseline | split + rerank each part |
|---|---|---|
| k=5 strict | 50.0% | 75.0% |
| k=8 strict | 60.4% | 85.4% |

## Reading
- Splitting the question and searching each part is the lever; the reranker only helps *after* splitting (alone it hurts: 51% -> 41%,
  because a small cross-encoder scores one whole multi-fact question badly).
- Winner at k=5 beats the baseline at k=8 (75% vs 60-67%), i.e. fewer tokens and better recall.
- Diversity (MMR) and neighbour expansion hurt. The neighbour variant is badly specified (it returns only the top 1-2 hits plus their
  neighbours at k=5), so its number mostly says "that implementation spent its budget on the wrong chunks", not that the idea is dead.

## Caveats (read before quoting)
- **The hard questions were written as "A, and B?" templates**, so a split on "and" and commas fits them unusually well. Real users
  rarely phrase multi-fact questions that way. The result shows what splitting *can* do when the question is separable; it does not show
  how often real questions are. The honest next step is flash-based decomposition on unscripted questions.
- All gold chunks of a question come from one document. Nothing here exploited that except the neighbour variant, which still lost.
- n=48-49 per half: differences under about 10 points are not resolvable. The gain here (about 25 points) is large enough to see.
- A split that cuts a fact in two or loses the topic name ("In Limine, ...") could hurt on other phrasings; not tested.
- The reranker is the small MiniLM-L6 model downloaded from Hugging Face (about 90 MB), like the embedding model before it.

---

# Part 2: flash-based splitting and flash answer arms (cost $0.12, cumulative $3.983 of $4.90)

Script `eval/h4_flash.py`; raw `results/h4_flash_retrieval.json`, `results/h4_answers.json`. All 97 hard questions, `deepseek-v4.1-flash`,
temperature 0, scorer v2. No tuning was done on these numbers; they are reported on all 97 and on the test half.

## Retrieval (all gold chunks in top k=5, all 97)
| Question form | Current retriever | Rule split + rerank | Flash split + rerank |
|---|---|---|---|
| Original template questions | 50.5% | 75.3% | 62.9% |
| Flash-rewritten "natural" questions | 51.5% | 71.1% | 60.8% |

- Flash's own decomposition recalls **less** than the dumb "split on and/commas" rule (63% vs 75%). The rule wins because these questions
  are templated; flash sometimes splits differently from how the facts are laid out, or drops the topic name.
- The rewrite test was **not clean**: flash's "natural" rewrites often still contain "and" (see `nat` in the JSON), so the rule split
  barely suffers (75% -> 71%). Treat the rule-split number as flattered and the flash-split number as the more honest one.

## Answer accuracy (flash, 97 questions)
| Arm | Chunks given | All 97 | Test half (48) | Abstain rate |
|---|---|---|---|---|
| Current retriever, top 5 | 5 | 57.7% | 56.2% | 40% |
| Flash split + rerank, top 5 | up to 5 | 74.2% | 70.8% | 25% |
| Current retriever, top 12 | 12 | **78.4%** | 75.0% | 16% |

Paired exact McNemar on 97: split vs base 22 fixed / 6 broken (p=0.004); top-12 vs base 20 / 0 (p<0.001); **top-12 vs split 11 / 7 (p=0.48, not
distinguishable)**. By kind (base / split / top-12): two-chunk 68% / 86% / 84%; three-chunk 38% / 53% / 68%.

## Reading
- Answer accuracy tracks recall: when all chunks are in context flash mostly answers correctly. The bottleneck on multi-fact questions
  is still retrieval, as before.
- **The simplest fix is as good as the clever one.** Just handing over 12 chunks instead of 5 beats base by 21 points and is not
  distinguishable from flash split+rerank, and on three-fact questions it is ahead (68% vs 53%). Splitting's advantage is **tokens**
  (5 chunks instead of 12, about 2.4x less context), and it needs extra flash calls to split plus a reranker model.
- At flash prices a 12-chunk prompt costs about $0.0004 extra per query. The token saving only matters with an expensive model or long
  latency budgets. For this project the practical recommendation is: retrieve more chunks (and/or retry at 12 on abstain, already in
  the pipeline behind `retry_k`) before building a decomposition pipeline.
- The 40% abstain rate at k=5 also confirms the earlier H2 worry: here the abstention retry would fire often (these questions fail
  loudly), unlike the feared partial-answer case, which this run did not count.
- Caveats: 97 questions, one run, one model, template-written questions, scorer v2 on multi-part answers is unvalidated (token
  containment may under- or over-credit). The question set rewards retrieval of all chunks; it does not test reasoning.
