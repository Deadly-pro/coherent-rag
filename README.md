# Coherent-RAG

Version-pinned, invalidation-correct tiered RAG — an offline evaluation harness for
**cost-aware multi-tier RAG with deterministic answer-cache invalidation**.

> Status: early scaffold (17 Dec 2026). No evaluation numbers yet; everything in
> `results/` is pending.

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
cp .env.example .env   # add provider keys; set COHERENT_RAG_MAX_SPEND_USD
pytest
```

## Results (pending)

| Metric | Baseline (frontier only) | Tiered | Tiered + invalidation cache |
|---|---|---|---|
| Grounded faithfulness | — | — | — |
| Citation precision | — | — | — |
| Abstention accuracy | — | — | — |
| Cost per query (USD) | — | — | — |
| Escalation rate | — | — | — |
| Stale-answer rate after mutations | — | — | — |
| p95 latency (s) | — | — | — |

## Repo layout

```text
src/coherent_rag/   registry, ingest, retrieve, cache, router, llm
eval/               golden.jsonl, mutations.jsonl, run_eval.py
config/             litellm tier map + budget
results/            eval outputs (not yet populated)
docs/               design review notes
```
