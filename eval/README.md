# Evaluation guide

Nothing here is populated yet. Author the golden set and mutation set **before** routing code.

## `golden.jsonl` (target: 80–120 items)

One JSON object per line:

```json
{"id": "q001", "question": "What is the maximum clock constraint ...?", "answer": "50 MHz", "gold_chunk_ids": ["spec::c0003"], "unanswerable": false}
{"id": "q042", "question": "What is the 2027 pricing ...?", "answer": null, "gold_chunk_ids": [], "unanswerable": true}
```

Fields:
- `id` — stable question id
- `question` — user query
- `answer` — reference answer (null for unanswerable)
- `gold_chunk_ids` — chunk IDs that contain the evidence (empty for unanswerable)
- `unanswerable` — true for deliberately unanswerable questions (abstention subset)

## `mutations.jsonl` (target: ~20 edits)

Each mutation edits one or more chunks so specific golden answers become wrong:

```json
{"id": "m001", "doc_id": "spec", "chunk_id": "spec::c0003", "new_text": "...", "affects_questions": ["q001"], "expected_new_answer": "..."}
```

The stale-answer metric: ask `q001` before the edit (answer cached), apply the mutation,
ask again. Without invalidation the old answer is served (stale); with the registry gate
it must miss/regenerate.

## Metrics

- `faithfulness` — citation-level support: does each cited chunk contain the claim?
  Cross-family LLM judge only as a secondary signal.
- `citation_precision` — fraction of cited chunks that are in `gold_chunk_ids`.
- `abstention_accuracy` — fraction of unanswerable questions correctly declined.
- `cost_per_query_usd` — sum of provider cost / query count.
- `escalation_rate` / `escalation_precision` — oracle usage and whether it was needed.
- `stale_answer_rate` — fraction of mutated-answer queries returning the pre-mutation answer.
- `p95_latency_s`.

Report the cost-vs-quality curve (not a single savings number) at matched faithfulness
and abstention.
