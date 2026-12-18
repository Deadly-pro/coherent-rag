"""H5: closed-book accuracy of the workhorse on the answerable real-doc questions (no retrieval, no context).
Pre-registered reading (docs/failure-analysis.md): <30% => corpus mostly tests retrieval; >50% => contamination caveat needed."""
import json, sys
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
SYS = "Answer the question concisely from your own knowledge. If you do not know, reply exactly UNKNOWN."
rows = []
for x in g:
    r = generate(st.workhorse_model, [{"role": "system", "content": SYS}, {"role": "user", "content": x["question"]}],
                 tracker=tr, cache_dir=LLM_CACHE, max_tokens=400)
    a = r.text.strip(); unk = a.upper().startswith("UNKNOWN")
    rows.append({"id": x["id"], "kind": x.get("kind", "single"), "unknown": unk, "ok": (not unk) and answer_correct(x["answer"], a), "ans": a[:160]})
def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** .5 / d
    return [round(c - h, 3), round(c + h, 3)]
n = len(rows); k = sum(r["ok"] for r in rows)
res = {"n": n, "closed_book_acc": round(k / n, 4), "wilson95": wilson(k, n), "unknown_rate": round(sum(r["unknown"] for r in rows) / n, 4),
       "answered_acc": round(k / max(1, sum(not r["unknown"] for r in rows)), 4),
       "spent_cumulative": tr.spent_usd, "passes": [r for r in rows if r["ok"]][:12]}
print(json.dumps(res, indent=1)); json.dump({**res, "per_item": rows}, open(ROOT / "results/h5_closed_book.json", "w"), indent=1)
