"""Free check: would a semantic cache (with or without hash gating) serve one question's answer to a DIFFERENT
question about the same passage? Pairs = questions written from the same source chunk with different gold answers."""
import json, sys, itertools
from pathlib import Path
import numpy as np
sys.path.insert(0, "src")
from coherent_rag.ingest import ingest_directory
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever
g = [json.loads(l) for l in open("eval/golden_real.jsonl") if l.strip()]
reg = Registry(":memory:"); ingest_directory(reg, Path("data/corpus_real")); r = HybridRetriever(reg); r.build_index()
ans = [x for x in g if not x["unanswerable"]]
emb = {x["id"]: v for x, v in zip(ans, r._model.encode([x["question"] for x in ans], normalize_embeddings=True))}
top = {x["id"]: frozenset(c.chunk_id for c in r.search(x["question"], k=5)) for x in ans}
by_src = {}
for x in ans: by_src.setdefault(x["source_chunk"], []).append(x)
pairs = [(a, b) for v in by_src.values() for a, b in itertools.combinations(v, 2) if a["answer"].lower() != b["answer"].lower()]
sims = np.array([float(emb[a["id"]] @ emb[b["id"]]) for a, b in pairs])
same_top = np.array([top[a["id"]] == top[b["id"]] for a, b in pairs])
out = {"hard_negative_pairs": len(pairs), "same_top5_set": round(float(same_top.mean()), 3)}
for t in (0.80, 0.85, 0.90, 0.95):
    out[f"sim>={t}"] = round(float((sims >= t).mean()), 3)
    out[f"sim>={t}_and_same_top5"] = round(float(((sims >= t) & same_top).mean()), 3)
print(json.dumps(out, indent=1)); json.dump(out, open("results/audit_semantic_falsehits.json", "w"), indent=1)
