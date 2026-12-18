"""Retrieval recall on the golden set: dense vs BM25 vs hybrid (RRF). Writes results/retrieval.json.

Recall@k = fraction of answerable questions whose gold chunks are ALL in the top-k.
Run: python eval/retrieval_check.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from coherent_rag.ingest import ingest_directory  # noqa: E402
from coherent_rag.registry import Registry  # noqa: E402
from coherent_rag.retrieve import HybridRetriever  # noqa: E402

golden = [json.loads(x) for x in (ROOT / "eval/golden.jsonl").read_text().splitlines()]
answerable = [g for g in golden if not g["unanswerable"]]
with Registry(":memory:") as reg:
    ingest_directory(reg, ROOT / "data/corpus")
    r = HybridRetriever(reg)
    r.build_index()
    out = {"n_questions": len(answerable), "n_chunks": len(reg.list_chunks()), "recall": {}, "misses_hybrid_k5": []}
    for mode in ("dense", "sparse", "hybrid"):
        for k in (1, 3, 5):
            hit = 0
            for g in answerable:
                got = {c.chunk_id for c in r.search(g["question"], k=k, mode=mode)}
                ok = set(g["gold_chunk_ids"]) <= got
                hit += ok
                if mode == "hybrid" and k == 5 and not ok:
                    out["misses_hybrid_k5"].append({"id": g["id"], "q": g["question"], "gold": g["gold_chunk_ids"], "got": sorted(got)})
            out["recall"][f"{mode}@{k}"] = round(hit / len(answerable), 3)
(ROOT / "results").mkdir(exist_ok=True)
(ROOT / "results/retrieval.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out["recall"], indent=1)); print("hybrid@5 misses:", len(out["misses_hybrid_k5"]))
