"""End-to-end smoke of the tiered pipeline with retry_k=DEFAULT_RETRY_K on real-doc questions that flash abstained on at k=5.
Verifies the pipeline path (never run against a real model before). Cost < $0.01."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings
from coherent_rag.ingest import ingest_directory
from coherent_rag.metrics import answer_correct
from coherent_rag.pipeline import DEFAULT_RETRY_K, answer_question
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever
from run_eval import LLM_CACHE, Ledger
st = Settings.from_env(); tr = Ledger(st.max_spend_usd)
g = [json.loads(l) for l in open(ROOT / "eval/golden_real.jsonl")]; raw = json.load(open(ROOT / "results/audit_raw.json"))
items = [x for x, r in zip(g, raw) if not x["unanswerable"] and not r["draft"]["answerable"]][:8]
reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data/corpus_real"); R = HybridRetriever(reg); R.build_index()
rows = []
for x in items:
    a = answer_question(x["question"], R, mode="tiered", workhorse=st.workhorse_model, oracle=st.oracle_model, tracker=tr, llm_cache_dir=LLM_CACHE, retry_k=DEFAULT_RETRY_K)
    rows.append({"id": x["id"], "abstained": a.abstained, "correct": (not a.abstained) and answer_correct(x["answer"], a.answer), "tier": a.tier, "reason": a.reason, "cost": round(a.cost_usd, 5)})
print(json.dumps(rows, indent=1)); print("fixed", sum(r["correct"] for r in rows), "of", len(rows), "spent_cumulative", tr.spent_usd)
json.dump(rows, open(ROOT / "results/smoke_retry.json", "w"), indent=1)
