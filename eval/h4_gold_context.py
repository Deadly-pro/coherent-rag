"""Screen: does the hard set have MODEL headroom? Flash is given ONLY the gold chunks (perfect retrieval). Accuracy near 95%+ means
errors there are retrieval errors and no router can fix them with a stronger model."""
import json, sys
from types import SimpleNamespace as NS
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings
from coherent_rag.ingest import ingest_directory
from coherent_rag.llm import generate
from coherent_rag.metrics import answer_correct
from coherent_rag.pipeline import _messages, parse
from coherent_rag.registry import Registry
from run_eval import LLM_CACHE, Ledger
st = Settings.from_env(); tr = Ledger(st.max_spend_usd)
reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data/corpus_real"); T = {c.chunk_id: c.text for c in reg.list_chunks()}
g = [json.loads(l) for l in open(ROOT / "eval/golden_hard.jsonl")]; rows = []
for x in g:
    ctx = [NS(chunk_id=c, text=T[c]) for c in x["gold_chunk_ids"]]
    p = parse(generate(st.workhorse_model, _messages(x["question"], ctx), tracker=tr, cache_dir=LLM_CACHE).text)
    rows.append({"id": x["id"], "kind": x["kind"], "ok": bool(p["answerable"] and answer_correct(x["answer"], p["answer"])), "abst": not p["answerable"], "ans": p["answer"][:140], "gold": x["answer"]})
n = len(rows); res = {"n": n, "acc_gold_context": round(sum(r["ok"] for r in rows) / n, 3), "abstain": sum(r["abst"] for r in rows),
                      "by_kind": {k: round(sum(r["ok"] for r in rows if r["kind"] == k) / sum(r["kind"] == k for r in rows), 3) for k in ("hard2", "hard3")},
                      "spent_cumulative": tr.spent_usd, "wrong_examples": [r for r in rows if not r["ok"]][:12]}
print(json.dumps(res, indent=1)); json.dump({**res, "per_item": rows}, open(ROOT / "results/h4_gold_context.json", "w"), indent=1)
