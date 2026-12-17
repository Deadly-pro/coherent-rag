# Coherent-RAG — Agent Guide

Version-pinned, invalidation-correct tiered RAG. Read `PLAN.md` and
`docs/advisor-review-2026-12-17.md` before editing code.

## Hard rules

- **No API keys in git.** Copy `.env.example` to `.env`; `.env` and `*.sqlite` are ignored.
- **Respect the spend cap** (`COHERENT_RAG_MAX_SPEND_USD`, default 5 USD). Every eval run must
  fail closed when the cap is reached.
- **Do not claim metrics until measured.** README/results stay marked "pending" until
  `eval/run_eval.py` writes a results JSON. Label results as an offline eval on a fixed corpus.
- **Do not add this project to `~/job-search/job-workflow/data/cv-facts.json`** until measured
  numbers exist and the user approves.
- **Honest framing.** Do not sell this as cross-tier KV-cache coherence. It is a
  write-invalidate answer cache (borrowed from MSI) plus tiered model routing.
- Do not commit generated indexes, model weights, or `results/` artifacts unless the user asks.

## Layout

- `src/coherent_rag/registry.py` — working SQLite chunk registry + answer-cache validity gates.
- `src/coherent_rag/ingest.py` — chunking and hashed ingest (stub).
- `src/coherent_rag/retrieve.py` — dense FAISS + BM25 hybrid retriever, RRF fusion (stub).
- `src/coherent_rag/cache.py` — hash-keyed answer cache on top of the registry (stub).
- `src/coherent_rag/router.py` — cheap-tier → oracle escalation rule (stub).
- `src/coherent_rag/llm.py` — LiteLLM wrapper with cost tracking + spend cap (stub).
- `eval/` — golden Q/A set, mutation set, evaluation harness.
- `config/litellm.yaml` — tier model mapping and per-run budget.
- `docs/` — design notes and reviews.

## Commands

```bash
cd ~/coherent-rag
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python eval/run_eval.py --help
```

## Build order (do not reorder)

1. `registry.py` + ingest hashing (registry + tests exist already).
2. Hybrid retrieval + RRF.
3. Single-frontier baseline on the golden set.
4. Cheap-tier + escalation rule.
5. Hash-keyed answer cache with invalidation.
6. Report cost-vs-quality curve, stale-answer rate (cache on/off), escalation rate.

## Current status (2026-12-17)

- Repo scaffolded. Registry implemented with tests. Everything else is a typed stub.
- Golden set and mutation set not authored yet (`eval/*.example.jsonl` show the schema only).
- No API calls made; no results yet.
