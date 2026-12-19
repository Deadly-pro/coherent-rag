# Coherent-RAG

A small RAG pipeline plus an honest evaluation study: **does routing between a cheap and a strong model pay off, and how do you cache
answers without serving stale ones?** The measured answer is mostly negative on the first question and nuanced on the second, and the
study explains why. Status: **evaluated prototype, not a product.** All numbers are single runs at temperature 0 on public documentation.

## What the pipeline does
- **Hybrid retrieval:** dense (bge-small + FAISS) plus BM25, fused by reciprocal rank fusion. The document title is prepended to the
  *indexed* text only (recall@5 89.2% -> 92.3%).
- **Chunk registry:** SQLite, every chunk has a SHA-256 hash and version.
- **Answer cache:** key = exact question + ids/hashes of the retrieved top-5. An edit that changes the retrieved context changes the key,
  so stale answers cannot be found. It only hits verbatim repeats. (`cache.gate_ok` is for semantic lookups and is eval-only.)
- **Router:** cheap model (`deepseek-v4.1-flash`) drafts. Abstention is accepted, retrieval failures get a retry with more chunks
  (`retry_k`, recommended `DEFAULT_RETRY_K = 12`), and low confidence or a failed citation check escalate to Claude Opus 5.5. An accept
  guard keeps a supported draft if Opus abstains or answers unsupported.

## Findings (what the evidence supports)
| Question | Result | Where |
|---|---|---|
| Is the cheap model as good as Opus on real-doc extractive QA (n=151)? | 87.4% vs 86.8%, not significantly different (smallest p=0.22, CIs about +-6) | [v12-results](docs/v12-results.md), [error-audit](docs/error-audit.md) |
| Does escalating to Opus help? | No: Opus fixed 0 of flash's errors on identical context. The original tiered policy cost 39% of Opus-only, missing the pre-set 30% bar | [failure-analysis](docs/failure-analysis.md) |
| Why did routing fail? | It escalated abstentions (37% of spend, 0 fixes) and the errors are retrieval errors a stronger reader cannot fix | [offline-hypotheses](docs/offline-hypotheses.md) |
| Where do errors come from? | Retrieval. With the right chunk present every model scores 91-94% (flash 100% on the hard set with gold chunks) | [retrieval-diagnosis](docs/retrieval-diagnosis.md) |
| Is it memorisation? | No: flash closed-book 20.0% [14.0, 27.7] vs about 87% with retrieval | [h5-closed-book](docs/h5-closed-book.md) |
| What fixes multi-fact retrieval? | More chunks (top-12 answer accuracy 78% vs 58% at top-5). Split + per-part rerank gets similar recall at about half the chunks | [h4-retrieval-sweep](docs/h4-retrieval-sweep.md) |
| Does a strong model plan (split) questions better? | About +7 points over flash on all 97, not robust, and no better than a regex split | [opus-planner](docs/opus-planner.md) |
| Is the exact-key cache safe? | 0 wrong served in 260 queries (bound: below about 4.6% at 95%); a plain semantic cache served 1.5-8.9% wrong | [cache-experiment](docs/cache-experiment.md) |

**Bottom line:** on this task a cheap model plus better retrieval beats escalation. Whether a stronger model ever pays for itself on
harder *reasoning* questions is untested; the plan and its pre-set kill rule are in [escalation-plan](docs/escalation-plan.md).

**Access control** (library-level, no login or server): per-document ACLs filtered before ranking, per-principal spend limits and an audit log; see [access-control](docs/access-control.md). Security status and open items: [security-plan](docs/security-plan.md).

## Limits (read before quoting anything)
- Questions are LLM-written from the chunks (they echo chunk wording); "right chunk" means the chunk of the evidence quote, not the only valid one.
- n=97-151, one model per tier; differences under about 5 points are noise. The scorer is token overlap (about 3 points conservative vs an LLM judge).
- Several rules were fitted on the data that suggested them; only the hard set has a dev/test split.
- Single process, full index rebuilds, no serving layer.

## Reproduce
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # skip if you have a GPU build
pip install -e ".[dev]"
cp .env.example .env     # add OPENCODE_API_KEY; set COHERENT_RAG_MAX_SPEND_USD
pytest                   # 35 tests, no network or key needed
```
The saved LLM responses (`results/runs/`) are gitignored, so on a fresh clone any script that calls a model spends real money
(about $4.4 for everything here). Committed `results/*.json` hold the outputs. Third-party docs in `data/corpus_real/` are covered by
[`data/third_party/NOTICE.md`](data/third_party/NOTICE.md).

## License
MIT for the code and write-ups (`LICENSE`). Corpus docs keep their upstream licenses.

## Layout
```text
src/coherent_rag/   registry, ingest, retrieve, cache, router, pipeline, llm, metrics
eval/               question sets (golden*.jsonl) and experiment scripts
docs/               one write-up per experiment; INTERVIEW_NOTES.md is the study guide
results/            committed outputs
```
The first V1 evaluation (97.2% for every arm on a synthetic corpus) was a ceiling effect and is superseded; it lives in git history.
