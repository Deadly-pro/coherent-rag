# H5: closed-book accuracy (is the corpus testing retrieval or memory?)

Run 2026-12-18. `deepseek-v4.1-flash`, no context, no retrieval, 130 answerable real-doc questions, temperature 0, scorer v2.
Prompt: answer from your own knowledge, reply UNKNOWN if you do not know. Script `eval/h5_closed_book.py`, output `results/h5_closed_book.json`.
Cost $0.023 (cumulative $3.036 of the $4.90 cap).

| | Accuracy | 95% Wilson |
|---|---|---|
| Closed-book (n=130) | **20.0%** (26/130) | [14.0, 27.7] |
| Same model with retrieval (earlier, n=151 incl. unanswerable) | about 87% | - |

- It answered UNKNOWN on only 4.6% of questions, so it guessed on the rest; 26 of 124 guesses passed the scorer (21%).
- Single-chunk 26/116 (22%); multi-chunk 0/14.
- Pre-registered rule: under 30% means the corpus mostly tests retrieval. **Met** (upper CI bound 27.7% is also under 30%).

## Reading
- Memory explains at most about a fifth of the retrieval-augmented accuracy; the remaining roughly two thirds needs the documents.
  The 87% is not mostly contamination.
- Caveats: the scorer is token containment, so a verbose closed-book answer can pass by overlap (it inflates the 20%, not the
  conclusion). Passes cluster on widely documented items (systemd directives, `use_pty`, `BOOTX64.EFI`, Ubuntu ESM dates). This tests
  one model only; Opus may remember more, so the closed-book number is a floor for the oracle.
- Implication for H4: a harder set should not rely on obscure facts; difficulty must come from multi-chunk reasoning, since
  single-fact questions are where the cheap model already matches the oracle with the document in hand.
