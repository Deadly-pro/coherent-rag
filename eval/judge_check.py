"""Random-sample judge check of scorer v2 (both error directions). Judge: claude-haiku-5-5 (different family from the
flash answers; same family as the Opus answers, noted as a caveat). 40 scorer-pass + 40 scorer-fail answerable answers."""
import json, random, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings
from coherent_rag.llm import generate
from coherent_rag.metrics import answer_correct
from run_eval import LLM_CACHE, Ledger, load_jsonl
st = Settings.from_env(); tr = Ledger(st.max_spend_usd)
g = [x for x in load_jsonl(ROOT / "eval/golden_real.jsonl") if not x["unanswerable"]]
arms = json.load(open(ROOT / "results/v12.json"))["arms"]
pool = [(a, x, v["per_item"][i]["answer"]) for a, v in arms.items() for i, x in enumerate(load_jsonl(ROOT / "eval/golden_real.jsonl")) if not x["unanswerable"]
        for _ in [0] if v["per_item"][i]["answer"].strip()]
pool = [(a, x, ans) for a, x, ans in pool]
rnd = random.Random(3); rnd.shuffle(pool)
P = [p for p in pool if answer_correct(p[1]["answer"], p[2])][:40]; Fl = [p for p in pool if not answer_correct(p[1]["answer"], p[2])][:40]
Q = ("You grade a question-answering system. Reference answer and the system's answer are given. Say YES if the system's answer "
     "states the same fact as the reference (extra correct detail is fine; a different, missing, or contradicted fact is NO). "
     "Reply with only YES or NO.\n\nQuestion: {q}\nReference: {g}\nSystem answer: {a}")
def judge(x, a): return generate("claude-haiku-5-5", [{"role": "user", "content": Q.format(q=x["question"], g=x["answer"], a=a)}], tracker=tr, max_tokens=400, cache_dir=LLM_CACHE).text.strip().upper().startswith("YES")
jp = [judge(x, a) for _, x, a in P]; jf = [judge(x, a) for _, x, a in Fl]
res = {"scorer_pass_judge_yes": f"{sum(jp)}/{len(jp)}", "scorer_fail_judge_yes": f"{sum(jf)}/{len(jf)}",
       "precision_est": round(sum(jp) / len(jp), 3), "false_negative_rate_est": round(sum(jf) / len(jf), 3), "spent": round(tr.spent_usd, 3),
       "scorer_fail_but_judge_yes_examples": [{"id": x["id"], "gold": x["answer"], "ans": a[:140]} for (_, x, a), j in zip(Fl, jf) if j][:8],
       "scorer_pass_but_judge_no_examples": [{"id": x["id"], "gold": x["answer"], "ans": a[:140]} for (_, x, a), j in zip(P, jp) if not j][:8]}
print(json.dumps(res, indent=1)); json.dump(res, open(ROOT / "results/judge_check.json", "w"), indent=1)
