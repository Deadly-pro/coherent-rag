# How LLMs and RAG pipelines are measured, and what our eval can and cannot show

Status: written 2026-12-18 after the first measured run (see README). Web claims below are from search
snippets, not primary-source reads; verify before citing in an interview or CV.

## 1. Why the first result is not decisive

Tiered, oracle-only and workhorse-only all scored 97.2% (105/108). Three problems:

1. **Ceiling effect.** The corpus and questions were written by the same author, on a small corpus (75 chunks).
   Any competent model scores ~97%, so the test cannot rank models. A 95% Wilson interval for 105/108 is about
   [92%, 99%], so a 3-point gap between models would be noise at this n.
2. **The cheap model may simply be strong.** `deepseek-v4.1-flash` is a recent checkpoint. Press coverage
   (New Stack, 2026-12-14) says vendor-reported results put it near Claude Opus 5.5 on some agentic
   benchmarks and behind on others (e.g. Terminal-Bench 61.1% vs 66.4%, vendor-reported, no ablation).
   So "cheap matches oracle" is plausible and is a finding about this easy task, not a general claim.
3. **Escalation never paid off** (3 of 17 escalations needed), so the routing claim currently rests on cost
   savings alone, not on quality recovery.

## 2. How the field measures this

**LLMs (general capability):** fixed benchmarks (MMLU-style knowledge, SWE-bench/Terminal-Bench for agents,
Arena-style human preference), reported with pass rates. Known weaknesses: vendor-reported numbers,
contamination (test items leaked into training; detectors such as PaCoST and ConStat exist), and tiny
differences presented without confidence intervals. Independent aggregators (Artificial Analysis) re-run
models under one harness, which is the main defence.

**RAG pipelines** are measured in two layers:
- *Retriever:* recall@k, precision@k, MRR/nDCG against labelled gold chunks. We do this (`eval/retrieval_check.py`).
- *Generator:* faithfulness (are claims supported by the retrieved context), answer correctness against a
  reference, answer relevancy, citation precision. RAGAS computes faithfulness by splitting the answer into
  claims and NLI-checking each against context, using an LLM judge (about 2 judge calls per sample).
- *Abstention:* correct refusal on unanswerable questions, and false-abstain rate.

**LLM-as-judge caveats:** position bias, verbosity bias, self-preference (a judge favours its own family),
prompt sensitivity and run-to-run variance. Mitigations: judge from a different family than the system,
swap order, validate the judge against a human-labelled subset.

**Statistics:** report n and a confidence interval; compare models on the *same* items with a paired test
(McNemar for binary correctness, paired bootstrap for continuous metrics); repeat runs when sampling is
non-deterministic; correct for multiple comparisons when many variants are tried.

## 3. What we do now, and honest gaps

| Practice | Ours |
|---|---|
| Deterministic scorer (no judge) | yes, token containment; cheap and reproducible but crude |
| Gold chunk labels | yes, resolved from quoted evidence |
| Same items across arms | yes |
| Confidence intervals / paired test | **no**, to add |
| Independent question author | **no**, same author as corpus |
| Real, unseen documents | **no**, synthetic only |
| Cross-family judge | **no** |
| Repeated runs | **no**, single run at temperature 0 |
| Contamination risk | low for synthetic facts (invented company), which is also why it is easy |

## 4. Decisive test plan (V1.2)

Goal: make the comparison able to fail.

1. **Harder, held-out set.** Add a second corpus of real public docs the models may have seen, plus
   question types that stress RAG: multi-hop (answer needs 2-3 chunks), conflicting versions, numeric
   aggregation, near-duplicate distractors, and ~25% unanswerable. Target n >= 300 so a 5-point gap is
   detectable.
2. **Independent question writing.** Have a different model (or the user) write questions from the docs
   without seeing the gold answers; keep only questions with an exact evidence span.
3. **Arms:** workhorse alone, oracle alone, tiered, plus one more mid-price model to show the curve, not a
   single point. Same items, same prompt, temperature 0.
4. **Metrics:** accuracy and citation precision with Wilson CIs; McNemar on paired per-question outcomes;
   cost per *correct* answer; escalation precision/recall (did escalating fix errors?).
5. **Judge as a secondary signal only:** cross-family judge on a 50-item sample, agreement with the
   deterministic scorer reported.
6. **Cache test** stays mutation-based (it is deterministic); fix needless invalidation by keying on cited
   chunks plus a retrieval-stability check, then re-measure.
7. **Human spot check** of ~20 answers and 5 mutations to validate the scorer.

Pre-register the success criterion before running: e.g. "tiered within 2 points of oracle (CI excluding a
>5 point loss) at <= 30% of the cost."

## Sources (search results, not fully read)
- RAGAS-style metrics and judge caveats: https://www.datacamp.com/tutorial/rag-evaluation-with-ragas ,
  https://arxiv.org/pdf/2504.20119 , https://arxiv.org/pdf/2409.06595
- Contamination detection: https://arxiv.org/abs/2406.18326 , https://arxiv.org/html/2405.16281v1
- DeepSeek V4.1 Flash vs Opus 5.5 (vendor-reported): https://thenewstack.io/deepseek-flash-parallel-calls/
