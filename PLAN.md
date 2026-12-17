# Coherent-RAG — Revised Plan (V1.1)

Revised 17 Dec 2026 after architecture review (`docs/advisor-review-2026-12-17.md`).
Original plan rated **6/10 as written**, **8.5/10 after narrowing** to this scope for a
3-day build.

## Objective

A deterministic, cost-aware, two-tier RAG pipeline with **version-pinned answer-cache
invalidation**, evaluated on a fixed golden set.

The honest pitch: *write-invalidate cache for RAG answers, borrowed from MSI invalidation*,
not "cross-tier KV-cache coherence". Stateless workers mean there are no multiple writers,
so MSI's Modified state does not exist here; SI-style invalidation is the real mechanism.
The analogy becomes legitimate because the pipeline caches derived state (answers keyed by
cited `chunk_hash`es).

## Non-goals (cut for V1)

- No local L1 sidecar model in V1 (optional stretch only; raises 3-day risk).
- No claim of shared KV cache across model families.
- No 50–75% savings headline; report a cost-vs-quality curve at matched faithfulness.
- No prompt-based invalidation. Gates live in code.

## Architecture

```text
[Question]
   │
   ▼
┌────────────────────────────────────────────────────────┐
│ Deterministic Controller (Python + SQLite)             │
│  chunk registry: chunk_id, content_hash, version       │
│  answer cache: cited {chunk_id: hash} → VALID/STALE    │
└───────────────┬─────────────────────────┬──────────────┘
                ▼                         ▼
     ┌──────────────────┐       ┌───────────────────────┐
     │ Hybrid Retriever │       │ Answer Cache lookup   │
     │ Dense FAISS      │       │ hit only if every     │
     │ BM25             │       │ cited hash is current │
     │ RRF fusion       │       └──────────┬────────────┘
     └────────┬─────────┘                  │ miss
              ▼                            ▼
     ┌───────────────────────────────────────────────────┐
     │ Tier Router                                        │
     │  1. L2 workhorse (cheap) generates with citations  │
     │  2. Escalate to L3 oracle if:                      │
     │     - low retrieval score margin                   │
     │     - low self-reported confidence                 │
     │     - citation check fails                         │
     │     - query flagged unanswerable / conflicting     │
     └───────────────────────────────────────────────────┘
```

## Evaluation protocol

- **Corpus:** small fixed, versionable document set (choose before coding; must support
  controlled edits).
- **Golden set:** 80–120 Q/A pairs with gold `chunk_id`s, including deliberately
  unanswerable questions.
- **Mutations:** ~20 document edits that change specific answers.
- **Metrics:**
  - grounded faithfulness via citation-level checks (does the cited chunk contain the
    claim?); cross-family LLM judge only as secondary signal to avoid self-preference bias
  - citation precision
  - abstention accuracy on unanswerable subset
  - cost per query (USD) and quality-vs-cost curve
  - escalation rate and escalation precision (how often oracle was actually needed)
  - **stale-answer rate after mutations, cache on vs off** — the differentiating metric
  - p95 latency
- Label all outputs: offline eval on a fixed/synthetic corpus.

## Build order

1. Registry + hashed ingest (registry implemented; ingest stub remains).
2. Hybrid retrieval with RRF.
3. Single-frontier baseline.
4. Cheap-tier + escalation rule.
5. Hash-keyed answer cache with invalidation.
6. Results + README numbers.

## 3-day schedule

- **Fri:** finish ingest, hybrid retrieval, golden/mutation sets; baseline run.
- **Sat:** tier router, escalation rule, cache + invalidation; wire eval harness.
- **Sun:** run evaluations, write results + README, 2-min demo, failure analysis.

## Success criteria

- Registry correctly invalidates answers after chunk edits (tests).
- Baseline and tiered run on the same golden set with the same retriever.
- Published results include cost, faithfulness, abstention, stale-answer rate, escalation
  rate — even if modest. Honest numbers beat big unverified savings.

## Deferred / stretch

- L1 local sidecar for support/contradiction scoring (only if days 1–3 go smoothly).
- Public demo (HF Spaces / Render).
- Adversarial / poisoned-document tests.
