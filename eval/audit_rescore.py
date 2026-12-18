"""Rescore saved V1.2 answers with scorer v2 (stemming + extended stopwords). Free. Reports verdict flips per arm."""
import json, sys
sys.path.insert(0, "src")
from coherent_rag.metrics import answer_correct
g = [json.loads(l) for l in open("eval/golden_real.jsonl")]
old = json.load(open("results/v12.json"))["arms"]
out = {}
for a, v in old.items():
    new = []
    for x, r in zip(g, v["per_item"]):
        if x["unanswerable"]:
            new.append(r["correct"])  # abstention verdict unchanged by the text scorer
        else:
            abst = r["answer"].strip() == "" or r["answer"].lower().startswith(("the provided context does not", "the context does not"))
            new.append(int(r["correct"] or (not abst and answer_correct(x["answer"], r["answer"]))) if r["correct"] else int(answer_correct(x["answer"], r["answer"]) and not abst))
    up = sum(1 for o, n, x in zip((p["correct"] for p in v["per_item"]), new, g) if n and not o)
    down = sum(1 for o, n in zip((p["correct"] for p in v["per_item"]), new) if o and not n)
    out[a] = {"old_acc": v["accuracy"], "new_acc": round(sum(new) / len(new), 4), "flipped_up": up, "flipped_down": down}
    out[a]["per_item"] = new
    print(a, {k: val for k, val in out[a].items() if k != "per_item"})
json.dump(out, open("results/audit_rescore.json", "w"))
