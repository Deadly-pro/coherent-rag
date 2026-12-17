# Advisor Review — 2026-12-17

Reviewer: Claude Opus (architecture), on the original V1 plan for "Cache-Coherent Hierarchical RAG".

## Rating

| Aspect | As written | After narrowing (V1.1) |
|---|---|---|
| Originality / interestingness | 7/10 | 8.5/10 |
| Technical accuracy of framing | 5/10 | 8.5/10 |
| 3-day feasibility | 5/10 | 8/10 |
| Interview defensibility | 6/10 | 8.5/10 |
| **Overall** | **6/10** | **8.5/10** |

## Key critique

1. **"MSI coherence across model tiers" is mostly forced.** MSI solves multiple *writable*
   cached copies of shared state. The workers are stateless and only ingest writes; with no
   writers among the caches the Modified state cannot exist, so MSI collapses to plain
   invalidation (SI). Computer-architecture interviewers will spot this.
2. **The analogy becomes legitimate when caching derived state.** Answer caches, semantic
   caches and provider prompt caches qualify. Frame it as a *write-invalidate cache for RAG
   answers, borrowed from MSI*, where "an answer is VALID only while every cited
   `chunk_hash` is current".
3. **50–75% cost savings is not the impressive claim by itself.** Cheap-vs-frontier price
   ratios make any routing look cheap; FrugalGPT and RouteLLM already established this.
   Defensible claims are:
   - cost at *matched* faithfulness + abstention, shown as a curve;
   - escalation precision (how often the oracle was needed);
   - stale-answer rate with controller vs without, after controlled edits — the
     differentiating metric almost no tutorial RAG reports.
4. **Judge bias.** An LLM judge from the same tier set introduces self-preference bias. Use
   citation-level checks (does the cited chunk contain the claim?), with a different-family
   judge only as a secondary signal.
5. **Drop or defer the L1 local sidecar.** One honest measured result beats four components
   with no numbers.
6. **Time/odds.** The project helps most for the AI roles already queued
   (Flexiple/Proximal, Mulya/EnCharge, CynLr, Qualcomm CAD AI/ML) and only if the README has
   real numbers by Sunday. It does not replace sending the ready outreach.

## Recommended MVP order

1. SQLite chunk registry (`chunk_id`, `content_hash`, `version`) + hashed ingest.
2. Hybrid retrieval: dense + BM25 with RRF.
3. Single-frontier baseline on the golden set.
4. Cheap-tier + escalation rule (retrieval margin + confidence + citation check).
5. Hash-keyed answer cache with invalidation.
6. Report curve + stale-answer rate (cache on/off) + escalation rate.

## Eval-first reminder

Build the golden set (~80–120 Q/A with gold chunk IDs and unanswerable items) and
`mutations.jsonl` (~20 edits changing specific answers) **before** routing code.

## Honesty / integration

- Do not add this project to `cv-facts.json` / `cv.md` until measured numbers exist.
- Label results as an offline eval on a fixed (synthetic or versioned) corpus.
- Set a hard spend cap in the LLM config; never commit API keys.

## Open questions for the next session

- Which corpus? Must be small, versionable, and support controlled edits.
- Which providers/keys and budget are available?
- Which frontier model is the baseline, and which cheap model is the workhorse?
