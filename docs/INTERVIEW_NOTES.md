# Interview notes: coherent-rag (read this before any interview)

Written 2026-12-18. Every number below is measured in this repo; where a number is shaky, it says so.
Do NOT add this project to a CV until you can explain every section in your own words.

## 30-second pitch
"I built a small RAG pipeline to test two ideas: route easy questions to a cheap model and hard ones to a strong model, and cache
answers safely when documents change. I measured both on real documentation with confidence intervals, a pre-registered criterion,
and I wrote down where I was wrong. The routing idea failed its own test: the cheap model matched Opus, and Opus fixed none of its
errors because the errors were retrieval errors, which a stronger reader cannot fix. The fix that worked was better retrieval
(more chunks, or split the question and rerank each part). The cache keyed on exact questions plus retrieved-chunk hashes never
served a stale answer but only hits verbatim repeats; a semantic cache gets paraphrase hits but served wrong answers 1-9% of
the time unless gated on identical retrieved context, which keeps only about 19% of paraphrase hits."

## What each piece is (plain words)
- **RAG:** retrieve relevant document chunks, give them to an LLM, have it answer using only those chunks.
- **Chunk registry (SQLite):** every chunk gets a SHA-256 hash of its text. If the text changes, the hash changes.
- **Hybrid retrieval:** dense embeddings (bge-small + FAISS) and keyword search (BM25), merged by reciprocal rank fusion.
  I also prepend the document title to the *indexed* text (recall@5 89.2% -> 92.3%).
- **Tiered routing:** a cheap model (deepseek-v4.1-flash) answers. Abstention is accepted (the original design escalated it and
  wasted 37% of spend), retrieval failures get a retry with 12 chunks, and low confidence or a failed citation check escalate to
  Claude Opus 5.5. An accept guard keeps a supported draft if Opus abstains or answers unsupported.
- **Answer cache:** keyed by the exact question text plus the chunk ids and hashes of the retrieved top-5. Any edit that changes
  the retrieved context changes the key, so a stale answer cannot be found. That is only exact-repeat caching.
  `cache.gate_ok` (same retrieved set AND all hashes valid) is NOT used by the pipeline: it is the gate for a *semantic*
  lookup, which exists only in `eval/cache_sim.py` and a unit test. Adopting it is future work.
- **Eval harness:** fixed question sets, a deterministic scorer, Wilson confidence intervals, exact McNemar test for paired
  comparisons, a hard spend cap, and a disk cache of LLM calls (gitignored, so only on the machine that made the calls).
- **Why "write-invalidate":** same idea as cache coherence in CPUs (a write invalidates other copies). I borrowed the idea;
  I do NOT claim coherence between GPU KV caches.

## Results you can state (with the caveat attached)
| Claim | Number | Caveat to say out loud |
|---|---|---|
| Cheap model vs Opus on extractive QA, real docs, n=151 | flash 84-87%, Opus 81-87% (scorer-dependent), no significant difference | A tie at n=151 with +/-6 point intervals is not proof they are equal |
| Escalating to Opus helps accuracy | Opus fixed 0 of flash's errors, broke 2 | Both see the same context, so errors left are retrieval misses and label noise |
| Escalation helps citations | citation precision 76% -> 93% | Real but separate from accuracy |
| Retrieval is the main error source | recall@5 92%; 12 of 16 all-model failures were retrieval misses | |
| Contextual header | recall@5 +3 points, end-to-end +2 (not significant) | Dev/test split, but only ~130 questions |
| Retry with k=12 when flash abstains | 91.7% -> 93.8%, 3 fixed 0 broken, unanswerables unaffected | Offline script; the pipeline path was smoke-tested on 8 items (5 fixed, no cost: calls were cached) |
| Hard multi-fact set (97 q): what the model needs | flash 100% with gold chunks only; recall@5 50.5%, top-12 answer accuracy 78% vs 58% at top 5 | Questions are "A, and B?" templates written by an LLM |
| Why retrieval misses | 40 of 62 missed chunks rank 6-10; 53% of slots on missed questions go to other chunks of the same document | Chunk-id labels: another chunk may also answer |
| Split + per-part rerank | recall@5 75% vs 51% at equal chunk count; test half 75% vs 48% | Template questions flatter a regex split; flash splitting only 63% |
| Opus as question planner | all 97: 70.1% vs flash 62.9%, rule split 75.3% | Test-half gap +16.6 (rule met) but dev shows no gain; within noise |
| Closed-book flash | 20.0% [14.0, 27.7] vs about 87% with retrieval | One model only |
| Stale answers | never-expiring cache served stale 2-4% of queries; hash-gated 0% | 0% holds by construction when the index is fresh |
| Plain semantic cache | wrong answer on 1.5% of queries (no edits), up to ~9% after inserts | tau 0.90; synthetic stream; flash-written paraphrases |
| Safe gate cost | paraphrase hits 54% -> 19% | |

## Mistakes I found and fixed (volunteer these, they are your strongest material)
1. My first results (97% for everything) were a ceiling effect: I wrote the corpus and questions together.
2. My scorer wrongly failed correct answers ("they are ignored" vs "are ignored") and penalised Opus's longer answers most.
3. 4-6 of 21 "unanswerable" questions were actually answerable; the writer had only seen one passage.
4. I proposed keying the cache on cited chunks only; I retracted it because it would miss a newly inserted superseding doc.
5. I proposed a real-doc mutation test and dropped it: with an exact key including current hashes, 0% stale is guaranteed
   by construction, so the test could not fail.
6. My pre-registered cost criterion failed; I traced it to the router escalating 18 abstentions (0 fixes) and wrote the assumptions that
   were wrong (`docs/failure-analysis.md`). Also: I proposed the hard set as a reasoning test, then showed flash scores 100% on it with
   gold chunks, so it only tests retrieval. And my cost estimates were off 2-6x twice (question writing, Opus planner).
7. "Chunks still valid" looked sufficient and was not: inserts leave old hashes valid (8.9% wrong). `gate_ok` + test show the fix in the simulation; it is not wired into the pipeline.

## Questions you will be asked
- **"Why not just use a TTL?"** A TTL is a fair baseline (hit 7%, 0 wrong in my stream only because TTL expired before the
  edits mattered); it either wastes the cache or lets stale answers persist. Hash gating invalidates exactly when content changes.
- **"Why is 0% stale not impressive?"** Agree. It is guaranteed with a fresh index. The measurable questions are hit rate and
  wrong-hit rate for semantic variants, and index lag (no cache can fix a stale index).
- **"Is this novel?"** No. Keying on document hashes/versions is standard practice and freshness-aware semantic caching is
  in the literature. My contribution is a small, careful measurement and the gate/failure-mode analysis.
- **"Why not an LLM judge?"** Deterministic scoring is reproducible and free; I validated it against a Haiku judge on a random
  sample: 97.5% of passes agreed, ~25% of fails were actually correct, so my accuracies are lower bounds.
- **"How do you know the models differ or not?"** Paired exact McNemar and bootstrap CIs; smallest p was 0.22. n is too small to rank them.
- **"What would you do with more time/budget?"** A reasoning question set where Opus has fixable errors (the plan and kill rule are
  in `docs/escalation-plan.md`), real user questions instead of LLM-written templates, real traffic logs for the cache, a
  looser-but-safe gate than "identical top-5".
- **"So does the strong model ever help?"** Not on this task: 0 fixes on 151 questions, and as a question planner within noise. I did not test
  genuine reasoning questions, so I cannot say it never helps.
- **"What does the cost saving look like?"** With flash at ~$0.0002/query, caching saves almost nothing; at Opus prices ~$0.004/query.
  The real saving is latency (~3 s per avoided call).

## Things NOT to claim
- "My cache beats semantic caching" (it is safer, with a much lower hit rate).
- "Cheap models are as good as Opus" in general (one task, extractive QA, n=151).
- Any cross-tier KV-cache coherence. Any production deployment. Any model ranking.

## Learn these before the interview (priority order)
1. RRF formula: score = sum 1/(60 + rank). Why hybrid beats dense-only on identifiers like `-DLARGE_CONFIG`.
2. recall@k vs accuracy; why retrieval caps RAG accuracy.
3. Wilson interval and McNemar in one sentence each; why paired tests on the same questions.
4. Cache keys, hashes, and why a validity check alone misses inserts (re-derive the S2 case on paper).
5. Reading `src/coherent_rag/pipeline.py` and `cache.py` line by line (both short).

## Reproduce
`python -m venv .venv && .venv/bin/pip install -e .[dev]` (on a machine without a GPU, install CPU torch first:
`pip install torch --index-url https://download.pytorch.org/whl/cpu`), set `OPENCODE_API_KEY` in `.env` (gitignored), then
`eval/run_eval.py`, `eval/v12_run.py`, `eval/cache_sim.py`.
**A fresh clone has no LLM cache** (`results/runs/` is gitignored), so every script that calls a model spends real money
(about $3 for everything in this repo). The `eval/audit_*.py` scripts replay saved model calls and only work where that
cache exists; on a fresh clone they fail at the first uncached call. The committed `results/*.json` hold the saved outputs.
