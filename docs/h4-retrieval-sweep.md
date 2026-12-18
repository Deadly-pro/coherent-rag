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
