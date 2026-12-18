"""H4 part 2: flash-based question splitting (decomposition) on the hard set, then flash answer arms.
Variants: 'orig' = the template-style hard questions; 'nat' = the same questions rewritten by flash as one natural sentence with no list
structure ('and'/commas), to remove the flattery a rule-based split gets from the template.
Retrieval metric is free; model cost is flash only (about $0.1)."""
import json, sys
from types import SimpleNamespace as NS
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
import h4_sweep as H
from coherent_rag.config import Settings
from coherent_rag.llm import generate
from coherent_rag.metrics import answer_correct
from coherent_rag.pipeline import _messages, parse
from run_eval import LLM_CACHE, Ledger

st = Settings.from_env(); tr = Ledger(st.max_spend_usd); F = st.workhorse_model; g = H.g
def ask(prompt, mt=400): return generate(F, [{"role": "user", "content": prompt}], tracker=tr, cache_dir=LLM_CACHE, max_tokens=mt).text
def jl(t):
    import re
    m = re.search(r"\{.*\}", t, re.S)
    try: return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError: return {}
NAT = ("Rewrite this question as ONE natural sentence a real user might type, with the same information needs but no list structure: "
       "do not use 'and' or commas to join the asks (use 'relate', 'compared with', 'given that', or a single clause). Keep every "
       "product/tool name. Return only JSON {\"q\": \"...\"}.\nQuestion: ")
DEC = ("Break this question into the minimal set of independent sub-questions, each answerable by one document passage and each "
       "self-contained (repeat the product/tool name in every sub-question). If it asks only one thing, return one sub-question. "
       "Return only JSON {\"parts\": [\"...\", ...]}.\nQuestion: ")
nat = {x["id"]: jl(ask(NAT + x["question"])).get("q") or x["question"] for x in g}
split = {("orig", x["id"]): [p for p in jl(ask(DEC + x["question"])).get("parts", []) if isinstance(p, str)] or [x["question"]] for x in g}
split.update({("nat", x["id"]): [p for p in jl(ask(DEC + nat[x["id"]])).get("parts", []) if isinstance(p, str)] or [nat[x["id"]]] for x in g})

def retrieve(var, x, method, k):
    q = x["question"] if var == "orig" else nat[x["id"]]
    if method == "base": return H.pool_ids(q)[:k]
    if method == "rule": return H.rr_merge([H.rerank(p, H.pool_ids(p, 30)[:30], k) for p in H.parts(q)], k)
    ps = split[(var, x["id"])]; return H.rr_merge([H.rerank(p, H.pool_ids(p, 30)[:30], k) for p in ps], k)
def recall(xs, var, method, k):
    s = sum(set(x["gold_chunk_ids"]) <= set(retrieve(var, x, method, k)) for x in xs); return round(s / len(xs), 3)
res = {"spent_after_decomp": tr.spent_usd, "recall": {}}
for var in ("orig", "nat"):
    for method in ("base", "rule", "flash"):
        res["recall"][f"{var}/{method}"] = {sp: {f"k{k}": recall([x for x in g if sp == "all" or x["split"] == sp], var, method, k) for k in (5, 8)}
                                             for sp in ("dev", "test", "all")}
        print(var, method, res["recall"][f"{var}/{method}"]["all"], flush=True)
print("nat examples:", [nat[x["id"]] for x in g[:3]])
json.dump({**res, "nat": nat, "split": {f"{a}:{b}": v for (a, b), v in split.items()}}, open(ROOT / "results/h4_flash_retrieval.json", "w"), indent=1)

if "--answers" in sys.argv:
    def answer(x, ids):
        ctx = [NS(chunk_id=c, text=H.by_id[c].text) for c in ids]
        r = generate(F, _messages(x["question"], ctx), tracker=tr, cache_dir=LLM_CACHE)
        p = parse(r.text); return (p["answerable"] and answer_correct(x["answer"], p["answer"])), p["answerable"]
    arms = {"base_k5": lambda x: retrieve("orig", x, "base", 5), "flashsplit_k5": lambda x: retrieve("orig", x, "flash", 5),
            "base_k12": lambda x: retrieve("orig", x, "base", 12)}
    out = {}
    for name, f in arms.items():
        rows = [answer(x, f(x)) for x in g]; ok = [r[0] for r in rows]
        out[name] = {"acc_all": round(sum(ok) / len(g), 3), "acc_test": round(sum(o for o, x in zip(ok, g) if x["split"] == "test") / sum(x["split"] == "test" for x in g), 3),
                     "abstain_rate": round(sum(not r[1] for r in rows) / len(g), 3), "ok": ok}
        print(name, {k: v for k, v in out[name].items() if k != "ok"}, f"spent {tr.spent_usd:.3f}", flush=True)
    b, s = out["base_k5"]["ok"], out["flashsplit_k5"]["ok"]
    out["fixed_broken_split_vs_base"] = [sum(1 for u, v in zip(b, s) if v and not u), sum(1 for u, v in zip(b, s) if u and not v)]
    out["spent_cumulative"] = tr.spent_usd; json.dump(out, open(ROOT / "results/h4_answers.json", "w"), indent=1)
