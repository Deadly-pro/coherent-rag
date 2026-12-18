"""Free replay of the V1.2 tiered + oracle arms on the OLD retriever (contextual_header=False): every LLM call
is a disk-cache hit, so this costs $0. Saves drafts, router reasons and oracle answers for offline analysis."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings
from coherent_rag.ingest import ingest_directory
from coherent_rag.llm import CostTracker
from coherent_rag.pipeline import answer_question
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever
from run_eval import LLM_CACHE, load_jsonl

st = Settings.from_env()
tr = CostTracker(0.0)  # cap 0: any live (paid) call raises, proving the replay is fully cached
g = load_jsonl(ROOT / "eval" / "golden_real.jsonl")
reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data" / "corpus_real")
r = HybridRetriever(reg, contextual_header=False); r.build_index()
rows = []
for x in g:
    kw = dict(workhorse=st.workhorse_model, oracle=st.oracle_model, tracker=tr, llm_cache_dir=LLM_CACHE)
    t = answer_question(x["question"], r, mode="tiered", **kw)
    o = answer_question(x["question"], r, mode="baseline", **kw)
    ctx = r.search(x["question"], k=5)
    rows.append({"id": x["id"], "ctx": [c.chunk_id for c in ctx], "top_score": ctx[0].score, "second": ctx[1].score,
                 "tier": t.tier, "reason": t.reason, "draft": t.draft, "tiered_answer": t.answer,
                 "tiered_cost": t.cost_usd, "oracle": {"answer": o.answer, "abstained": o.abstained,
                 "cited": o.cited_ids, "cost": o.cost_usd}})
(ROOT / "results" / "audit_raw.json").write_text(json.dumps(rows))
print(len(rows), "replayed, live spend", tr.spent_usd)
