"""V1.2 decisive test: 4 arms on independently-written questions over real docs, with CIs and paired tests.

Arms: workhorse (deepseek-v4.1-flash), mid (deepseek-v4-pro), oracle (claude-opus-5-5), tiered (router).
Same items, same prompt, temperature 0. Disk LLM cache => re-runs and the tiered arm reuse paid calls.
Pre-registered criterion (set before running): tiered within 2 points of oracle accuracy AND the 95%
paired-bootstrap CI of (tiered - oracle) excludes a loss > 5 points AND cost <= 30% of oracle.
"""
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings  # noqa: E402
from coherent_rag.ingest import ingest_directory  # noqa: E402
from coherent_rag.pipeline import answer_question  # noqa: E402
from coherent_rag.registry import Registry  # noqa: E402
from coherent_rag.retrieve import HybridRetriever  # noqa: E402
from run_eval import LLM_CACHE, Ledger, correct, load_jsonl, score  # noqa: E402

MID = "deepseek-v4-pro"


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(c - h, 4), round(c + h, 4)


def mcnemar_exact(b, c):
    """Two-sided exact binomial p for discordant pairs (b: A right/B wrong, c: reverse)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def boot_diff(a, b, iters=10000, seed=0):
    rnd = random.Random(seed)
    n = len(a)
    ds = sorted(sum(a[i] - b[i] for i in (rnd.randrange(n) for _ in range(n))) / n for _ in range(iters))
    return round(ds[int(0.025 * iters)], 4), round(ds[int(0.975 * iters)], 4)


def main():
    st = Settings.from_env()
    tr = Ledger(st.max_spend_usd)
    golden = load_jsonl(ROOT / "eval" / "golden_real.jsonl")
    reg = Registry(":memory:")
    ingest_directory(reg, ROOT / "data" / "corpus_real")
    retr = HybridRetriever(reg)
    retr.build_index()
    texts = {c.chunk_id: c.text for c in reg.list_chunks()}
    arms = {"workhorse": ("baseline", st.workhorse_model), "mid": ("baseline", MID),
            "oracle": ("baseline", st.oracle_model), "tiered": ("tiered", None)}
    only = sys.argv[1:] or list(arms)
    res, rows = {}, {}
    for name in only:
        mode, model = arms[name]
        print(f"arm {name}: n={len(golden)} spent ${tr.spent_usd:.3f}", flush=True)
        ans = [answer_question(g["question"], retr, mode=mode, workhorse=st.workhorse_model,
                               oracle=model or st.oracle_model, tracker=tr, llm_cache_dir=LLM_CACHE)
               for g in golden]
        ok = [int(correct(g, a)) for g, a in zip(golden, ans)]
        s = score(golden, ans, texts)
        s["accuracy_ci95"] = wilson(sum(ok), len(ok))
        s["cost_per_correct_usd"] = round(s["cost_total_usd"] / max(1, sum(ok)), 5)
        res[name], rows[name] = s, ok
        print(json.dumps(s), flush=True)
        res[name]["per_item"] = [{"id": g["id"], "kind": g["kind"], "correct": o, "tier": a.tier,
                                  "answer": a.answer, "cited": a.cited_ids, "cost": a.cost_usd}
                                 for g, a, o in zip(golden, ans, rows[name])]
    pairs = {}
    names = list(rows)
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            b = sum(1 for p, q in zip(rows[x], rows[y]) if p and not q)
            c = sum(1 for p, q in zip(rows[x], rows[y]) if q and not p)
            pairs[f"{x}_vs_{y}"] = {"only_first_right": b, "only_second_right": c,
                                    "mcnemar_p": round(mcnemar_exact(b, c), 4),
                                    "diff_ci95": boot_diff(rows[x], rows[y])}
    kinds = {}
    for g in golden:
        kinds[g["kind"]] = kinds.get(g["kind"], 0) + 1
    out = {"label": "V1.2: independently-written questions over real docs (data/corpus_real)",
           "n": len(golden), "kinds": kinds, "arms": res, "paired": pairs, "spent_usd_cumulative": tr.spent_usd}
    (ROOT / "results" / (__import__("os").environ.get("V12_OUT") or "v12.json")).write_text(json.dumps(out, indent=1))
    print(json.dumps(pairs, indent=1))


if __name__ == "__main__":
    main()
