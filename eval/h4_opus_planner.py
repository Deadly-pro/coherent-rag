"""Does a strong model plan better? Opus decomposes each hard question into sub-queries; retrieval is split + per-part rerank, merge to k.
Compared with flash decomposition (results/h4_flash_retrieval.json) and the rule split. Pre-set rule: Opus counts as a better planner
only if it beats flash by >= 8 points of strict recall@5 on the TEST half. Same prompt as the flash run (h4_flash.DEC)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
import h4_sweep as H
from coherent_rag.config import Settings
from coherent_rag.llm import generate
from run_eval import LLM_CACHE, Ledger
st = Settings.from_env(); tr = Ledger(st.max_spend_usd); g = H.g
DEC = ("Break this question into the minimal set of independent sub-questions, each answerable by one document passage and each "
       "self-contained (repeat the product/tool name in every sub-question). If it asks only one thing, return one sub-question. "
       "Return only JSON {\"parts\": [\"...\", ...]}.\nQuestion: ")
import re
def plan(q):
    t = generate("claude-opus-5-5", [{"role": "user", "content": DEC + q}], tracker=tr, cache_dir=LLM_CACHE, max_tokens=400).text
    m = re.search(r"\{.*\}", t, re.S)
    try: ps = [p for p in json.loads(m.group(0)).get("parts", []) if isinstance(p, str)] if m else []
    except json.JSONDecodeError: ps = []
    return ps or [q]
P = {x["id"]: plan(x["question"]) for x in g}
def rec(xs, k): return round(sum(set(x["gold_chunk_ids"]) <= set(H.rr_merge([H.rerank(p, H.pool_ids(p, 30)[:30], k) for p in P[x["id"]]], k)) for x in xs) / len(xs), 3)
res = {"spent_cumulative": tr.spent_usd, "mean_parts": round(sum(map(len, P.values())) / len(P), 2), "true_parts": round(sum(len(x["gold_chunk_ids"]) for x in g) / len(g), 2)}
for sp in ("dev", "test", "all"):
    xs = [x for x in g if sp == "all" or x["split"] == sp]; res[f"opus_{sp}"] = {f"k{k}": rec(xs, k) for k in (5, 8)}
f = json.load(open(ROOT / "results/h4_flash_retrieval.json"))["recall"]
for name in ("orig/flash", "orig/rule", "orig/base"): res[name] = {sp: f[name][sp] for sp in ("dev", "test", "all")}
res["passes_pre_set_rule"] = res["opus_test"]["k5"] - res["orig/flash"]["test"]["k5"] >= 0.08
print(json.dumps(res, indent=1)); json.dump({**res, "plans": P}, open(ROOT / "results/h4_opus_planner.json", "w"), indent=1)
