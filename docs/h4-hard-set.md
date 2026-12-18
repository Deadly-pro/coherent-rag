# H4: hard held-out question set (built; model arms not yet run)

`eval/golden_hard.jsonl`, built by `eval/h4_build.py` (gemini-3.8-flash, seed 41). 97 questions kept of 110 attempted: 63 need two
chunks, 34 need three, spread over all 21 docs. Source chunks exclude every chunk used by `golden_real.jsonl`. Each answerable
question has one verbatim evidence quote per chunk, each matching exactly one chunk. Items alternate `dev` / `test`: tune any
rule on dev, report on test. Writing cost $0.83 (cumulative $3.867 of the $4.90 cap), about 6x my estimate, because the writer
model spends most of its tokens on hidden reasoning.

## Retrieval recall on this set (free; header retriever; all gold chunks in top k)
| k | two-chunk (63) | three-chunk (34) | all (97) |
|---|---|---|---|
| 5 | 65.1% | 23.5% | 50.5% |
| 8 | 82.5% | 44.1% | 69.1% |
| 12 | 93.7% | 79.4% | 88.7% |
| 20 | 96.8% | 85.3% | 92.8% |

## Honest limits of this set
- **These are conjunctive lookups, not reasoning.** Most questions are "A, and B?" with two independent facts joined by "and"
  (e.g. "minimum BIOS/GPT partition size, and below what boundary must IA-32 UEFI modules fit?"). That makes them hard for
  *retrieval* (all chunks must land in the top k) but not much harder for a model once the chunks are in context. So this set mainly
  tests the retrieval-retry idea (H2), and is a weak test of whether Opus out-reasons flash.
- Near-duplicates exist (h033 and h073 ask the same Limine facts from different chunk pairs). Not deduplicated beyond exact text.
- A few items are effectively single-fact (h061). The writer was told to require every chunk; I did not verify that each passage is
  necessary, so some may be answerable from one chunk.
- Answers are short derived phrases; the token-containment scorer should work, but it was not validated on this set.
- n=97 (48 test): can detect only gaps of roughly 15+ points between arms. A null result will not mean "no difference".

## What it can and cannot test
- Can test: does retrieval retry (k=12) help when two or three chunks are required; does flash degrade on multi-chunk context.
- Cannot test cleanly: whether a stronger model reasons better. A real reasoning set (comparisons, arithmetic on values from two
  chunks, conditional logic) would need a different generator prompt and manual validation, and a bigger budget than remains.

## Proposed arms (needs the user's go-ahead, costs money)
1. Flash, k=5 and k=5 + retry at 12 (about $0.03 total).
2. Opus on the test half only, k=5 (48 questions, about $0.5).
Cumulative would end near $4.4 of the $4.90 cap.
