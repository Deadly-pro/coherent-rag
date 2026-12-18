"""Retrieval retry: flash answers with k=5; if it abstains, ask again with k=12. Compare with k=5 only and k=12 always.
Scorer v2. Items audited as mislabeled-unanswerable (BAD) are excluded. All k=5 calls are cached from earlier runs."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings
from coherent_rag.ingest import ingest_directory
from coherent_rag.metrics import answer_correct
from coherent_rag.pipeline import answer_question
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever
from run_eval import LLM_CACHE, Ledger, load_jsonl

BAD = {"r020", "r052", "r064", "r078", "r102", "r110"}
st = Settings.from_env(); tr = Ledger(st.max_spend_usd)
g = [x for x in load_jsonl(ROOT / "eval/golden_real.jsonl") if x["id"] not in BAD]
reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data/corpus_real")
r = HybridRetriever(reg); r.build_index()
F = st.workhorse_model
def ask(x, k): return answer_question(x["question"], r, mode="baseline", workhorse=F, oracle=F, tracker=tr, llm_cache_dir=LLM_CACHE, k=k)
ok = lambda x, a: a.abstained if x["unanswerable"] else (not a.abstained and answer_correct(x["answer"], a.answer))
rows = []
for x in g:
    a5 = ask(x, 5)
    a12 = ask(x, 12) if a5.abstained else a5          # retry only on abstain
    full12 = a12 if a5.abstained else ask(x, 12)       # k=12 always (extra cost only for the comparison arm)
    rows.append({"id": x["id"], "unans": x["unanswerable"], "k5": ok(x, a5), "retry": ok(x, a12), "k12": ok(x, full12),
                 "abst5": a5.abstained, "cost": a5.cost_usd + (a12.cost_usd if a5.abstained else 0)})
n = len(rows); un = [x for x in rows if x["unans"]]; an = [x for x in rows if not x["unans"]]
res = {"n": n, "valid_unanswerable": len(un)}
for k in ("k5", "retry", "k12"):
    res[k] = {"acc": round(sum(x[k] for x in rows) / n, 4), "answerable_acc": round(sum(x[k] for x in an) / len(an), 4),
              "abstain_correct_on_unanswerable": f"{sum(x[k] for x in un)}/{len(un)}"}
res["retry_vs_k5_fixed_broken"] = [sum(1 for x in rows if x["retry"] and not x["k5"]), sum(1 for x in rows if x["k5"] and not x["retry"])]
res["retry_calls"] = sum(x["abst5"] for x in rows); res["spent_cumulative"] = tr.spent_usd
print(json.dumps(res, indent=1)); json.dump(res, open(ROOT / "results/retry_k.json", "w"), indent=1)
