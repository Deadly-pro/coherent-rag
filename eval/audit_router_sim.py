"""Offline router simulation from saved flash drafts + oracle answers (old retriever, scorer v2). Free.
Excludes the 6 'unanswerable' items found to be answerable (label errors) -> evaluable n."""
import json, sys, collections
sys.path.insert(0, "src")
from coherent_rag.metrics import answer_correct
g = [json.loads(l) for l in open("eval/golden_real.jsonl")]
raw = json.load(open("results/audit_raw.json"))
BAD = {"r020", "r052", "r064", "r078", "r102", "r110"}  # audited: question IS answerable from the corpus
rows = []
for x, r in zip(g, raw):
    if x["id"] in BAD: continue
    d, o = r["draft"], r["oracle"]
    hit = None if x["unanswerable"] else all(c in r["ctx"] for c in x["gold_chunk_ids"])
    ok = lambda ans, abst: abst if x["unanswerable"] else (not abst and answer_correct(x["answer"], ans))  # noqa: E731
    rows.append({"id": x["id"], "unans": x["unanswerable"], "hit": hit, "reason": r["reason"],
                 "flash_ok": ok(d["answer"], not d["answerable"]), "flash_cost": d["cost"], "conf": d["confidence"],
                 "oracle_ok": ok(o["answer"], o["abstained"]), "oracle_cost": o["cost"]})
n = len(rows); print("evaluable n =", n)
ct = collections.defaultdict(lambda: collections.Counter())
for r in rows:
    k = r["reason"]; ct[k]["n"] += 1; ct[k]["unans"] += r["unans"]; ct[k]["retr_miss"] += (r["hit"] is False)
    ct[k]["flash_ok"] += r["flash_ok"]; ct[k]["oracle_ok"] += r["oracle_ok"]
    ct[k]["oracle_fixes"] += (r["oracle_ok"] and not r["flash_ok"]); ct[k]["oracle_breaks"] += (r["flash_ok"] and not r["oracle_ok"])
print("by router reason:"); [print(" ", k, dict(v)) for k, v in ct.items()]
pols = {"flash_only": lambda r: False, "oracle_only": lambda r: True, "current": lambda r: r["reason"] != "accepted",
        "no_unanswerable_escalation": lambda r: r["reason"] in ("citation_check_failed", "low_confidence", "no_draft"),
        "only_citation_fail": lambda r: r["reason"] == "citation_check_failed"}
def ev(rs, esc):
    acc = sum((r["oracle_ok"] if esc(r) else r["flash_ok"]) for r in rs) / len(rs)
    cost = sum(r["flash_cost"] + (r["oracle_cost"] if esc(r) else 0) if esc(r) else r["flash_cost"] for r in rs)
    if esc is pols["oracle_only"]: cost = sum(r["oracle_cost"] for r in rs)
    return round(acc, 4), round(cost, 4)
res = {}
for name, esc in pols.items():
    res[name] = {"all": ev(rows, esc), "dev": ev(rows[0::2], esc), "test": ev(rows[1::2], esc)}
    print(f"{name:28s}", res[name])
json.dump({"n": n, "by_reason": {k: dict(v) for k, v in ct.items()}, "policies": res}, open("results/audit_router_sim.json", "w"), indent=1)
