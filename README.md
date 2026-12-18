# Coherent-RAG

Version-pinned, invalidation-correct tiered RAG — an offline evaluation harness for
**cost-aware multi-tier RAG with deterministic answer-cache invalidation**.

> **Status (18 Dec 2026): evaluated prototype, not a product.** The measured conclusions are in
> [docs/INTERVIEW_NOTES.md](docs/INTERVIEW_NOTES.md) and [docs/v12-results.md](docs/v12-results.md).
> The "Results" section below is the superseded V1 run on a synthetic corpus and is kept for the record.

## Current findings (real docs, 151 questions, single runs, temperature 0)

- A cheap model (`deepseek-v4.1-flash`, 87%) is statistically tied with Claude Opus 5.5 (87%); no pair differs
  significantly (smallest p=0.22, CIs about +-6 points). Escalating to Opus fixed 0 of the cheap model's errors.
- The pre-registered goal (tiered within 2 points of the oracle at <=30% of its cost) was **not met**: tiered cost 39%.
- Most errors are retrieval misses. Title headers on chunks lift recall@5 89.2% -> 92.3%; retrying with 12 chunks on an
  abstention lifts accuracy 91.7% -> 93.8% (eval script only, not in the pipeline).
- Cache: an exact-key cache gated on retrieved hashes served 0 wrong answers but only hits verbatim repeats. A plain semantic
  cache served 1.5-8.9% wrong; gating it on an identical retrieved set removed those errors at the cost of most hits.
- Scorer is a deterministic token check and is conservative (about 3 points low vs an LLM judge).
- Third-party docs in `data/corpus_real/` are covered by `data/third_party/NOTICE.md`.
- Reproducing: a fresh clone has no LLM cache, so model-calling scripts cost real money (see INTERVIEW_NOTES, Reproduce).

## What it does

- **Hybrid retrieval** — dense (FAISS) + sparse (BM25) fused with reciprocal rank fusion.
- **Chunk registry** — every chunk has a stable `chunk_id`, `content_hash` and monotonic
  `version`, stored in SQLite.
- **Write-invalidate answer cache** — an answer is only reused while every cited chunk's
  hash still matches the current registry state. Borrowed from MSI cache invalidation; when a
  document changes, dependent answers are invalidated deterministically in code, not by
  prompting the model.
- **Tiered generation** — a cheap workhorse model handles most queries; a frontier "oracle"
  is escalated only on low retrieval margin, low self-reported confidence, or failed citation
  check.
- **Evaluation** — fixed golden Q/A set with gold `chunk_id`s, an unanswerable subset for
  abstention, and controlled document mutations to measure stale-answer rate with the cache
  on versus off.

## Why this framing

The interesting claim is not "cheap model saves money". It is:

1. At matched grounded-faithfulness and abstention, tiered routing cuts spend by X% and the
   cost/quality curve is published.
2. After controlled document edits, the controller drives stale-answer rate to ~0 while a
   naive answer cache without invalidation stays stale.

See `PLAN.md` for scope and `docs/advisor-review-2026-12-17.md` for the design review.

## Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env   # add OPENCODE_API_KEY; set COHERENT_RAG_MAX_SPEND_USD
pytest
```

## Results

*Offline eval on a fixed synthetic corpus (28 docs, 75 chunks, 108 golden questions, 27 mutations).
Workhorse `deepseek-v4.1-flash` ($0.12/$0.48 per 1M tokens), oracle `claude-opus-5-5` ($4/$20),
both via the opencode gateway. Single run, temperature 0, no confidence intervals: with n=108 a
one-question difference is 0.9 points, so treat gaps under ~3 points as noise.
Raw outputs: `results/*.json`.*

### Tiering (cost vs quality)

| Metric | Oracle only | Tiered (workhorse + escalation) | Workhorse only |
|---|---|---|---|
| Accuracy (108 q) | 97.2% | 97.2% | 97.2% |
| Abstention accuracy (12 unanswerable) | 100% | 100% | - |
| Citation precision / citation-level faithfulness | 97.1% / 96.8% | 99.3% / 98.9% | - |
| Cost per query (USD) | 0.00786 | 0.00157 | 0.00016 |
| Escalation rate / escalation precision | - | 15.7% / 17.6% | - |
| p95 latency (s) | 2.4 | 5.8 | - |

**Honest reading:** on this corpus the cheap model matches the frontier model, so routing saves
money (5x vs oracle-only) but escalation itself does not improve accuracy: only 3 of 17
escalations were needed, and most escalated queries were retrieval misses (3 questions whose gold
chunk was not in the top 5) that the oracle cannot fix either. The questions and corpus were
written together, so this likely overstates how easy retrieval is on real documents.

### Cache invalidation (the differentiating result)

Each of 27 edits is applied to the warmed cache independently; 21 affected answers were scored.

| Metric | Value |
|---|---|
| Stale-answer rate, naive query-keyed cache (no invalidation) | 95.2% (20/21) |
| Stale-answer rate, registry-gated cache | 0% (0/21) |
| Regenerated answers correct after invalidation | 100% (21/21) |
| Needless invalidation (unaffected questions that missed) | 9.6% |

The gated cache keys on the hashes of the **retrieved context** (top 5), not the cited chunks,
because the lookup happens before generation. That is safe but coarse: one chunk edit evicts about
21 unrelated cached answers. Keying on cited chunks only, plus a retrieval-stability check, is the
obvious next step.

### Known limitations
- Answer scoring is token containment (numbers / content words), not semantic equivalence; one
  naive-cache "non-stale" case is a scorer artifact (an old answer happened to contain the new number).
- Synthetic corpus and self-written questions; no real-document or adversarial test yet.
- No cross-family LLM judge; faithfulness is the deterministic citation-level check only.

## Repo layout

```text
src/coherent_rag/   registry, ingest, retrieve, cache, router, llm
eval/               golden.jsonl, mutations.jsonl, run_eval.py
config/             litellm tier map + budget
results/            eval outputs (not yet populated)
docs/               design review notes
```


## V1.2 decisive test (real docs, independent questions)
See [docs/v12-results.md](docs/v12-results.md). Flash, v4-pro, Opus and tiered are statistically tied
(81-84%, n=151); tiered costs 39% of Opus, missing the pre-registered 30% bar. Retrieval misses dominate errors.

Retrieval follow-up: contextual chunk headers lift recall@5 89.2% -> 92.3% on the real docs; see
[docs/retrieval-improvements.md](docs/retrieval-improvements.md).

Cache experiment (paraphrases, edits, inserts): [docs/cache-experiment.md](docs/cache-experiment.md). Exact-key + hash gate
is safe but hits only verbatim repeats; semantic caches serve wrong answers unless gated on identical retrieved context,
which keeps ~19% of paraphrase hits.
