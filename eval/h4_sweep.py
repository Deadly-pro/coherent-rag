"""Free retrieval sweep on the hard set (no LLM calls). Tune on dev; run `--test NAME` once for the winner.
Metric: strict recall (all gold chunks returned) and partial recall (mean fraction of gold chunks returned), plus mean returned chars.
Chunking never changes here, so chunk-id recall equals evidence-quote recall.
Caveat: every hard question's chunks come from ONE document, so doc-aware ideas (neighbour expansion) are flattered."""
import json, math, re, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from coherent_rag.ingest import ingest_directory
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever, rrf_fuse

g = [json.loads(l) for l in open(ROOT / "eval/golden_hard.jsonl")]
reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data/corpus_real")
R = HybridRetriever(reg); R.build_index()
by_id = {c.chunk_id: c for c in R._chunks}; order = [c.chunk_id for c in R._chunks]; pos = {c: i for i, c in enumerate(order)}
_ce = None
def ce():
    global _ce
    if _ce is None:
        from sentence_transformers import CrossEncoder
        _ce = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    return _ce

def pool_ids(q, n=30):  # fused candidate ids, best first
    s = rrf_fuse(R._dense_ids(q, n), R._sparse_ids(q, n))
    return sorted(s, key=lambda c: (-s[c], c))
def parts(q):
    ps = [p.strip() for p in re.split(r",\s*(?:and\s+)?|\s+and\s+|;", q.rstrip("? ")) if len(p.strip()) > 12]
    return ps if len(ps) > 1 else [q]
def rr_merge(lists, k):  # round-robin, dedupe
    out = []
    for i in range(max(map(len, lists))):
        for l in lists:
            if i < len(l) and l[i] not in out: out.append(l[i])
    return out[:k]
def rerank(q, ids, k):
    sc = ce().predict([(q, by_id[c].text) for c in ids]); return [ids[i] for i in np.argsort(-sc, kind="stable")[:k]]
def mmr(q, ids, k, lam=0.7):
    qv = R._model.encode([R._QUERY_PREFIX + q], normalize_embeddings=True)[0]
    V = np.stack([R._index.reconstruct(pos[c]) for c in ids]); rel = V @ qv; sel = []
    while len(sel) < min(k, len(ids)):
        best = max((i for i in range(len(ids)) if i not in sel), key=lambda i: lam * rel[i] - (1 - lam) * max([float(V[i] @ V[j]) for j in sel], default=0))
        sel.append(best)
    return [ids[i] for i in sel]
def neigh(ids):
    out = list(ids)
    for c in ids:
        for d in (-1, 1):
            j = pos[c] + d
            if 0 <= j < len(order) and order[j].split("::")[0] == c.split("::")[0] and order[j] not in out: out.append(order[j])
    return out

S = {
 "base": lambda q, k: pool_ids(q)[:k],
 "rulesplit": lambda q, k: rr_merge([pool_ids(p) for p in parts(q)] + [pool_ids(q)], k),
 "rerank50": lambda q, k: rerank(q, pool_ids(q, 50)[:50], k),
 "mmr": lambda q, k: mmr(q, pool_ids(q), k),
 "neighbours": lambda q, k: neigh(pool_ids(q)[:max(1, k // 3)]),   # ~k chunks returned
 "split+rerank": lambda q, k: rr_merge([rerank(p, pool_ids(p, 30)[:30], k) for p in parts(q)], k),
 "split+mmr": lambda q, k: rr_merge([mmr(p, pool_ids(p), k) for p in parts(q)] + [pool_ids(q)], k),
 "split+rerank+full": lambda q, k: rerank(q, list(dict.fromkeys(sum([pool_ids(p, 30)[:15] for p in parts(q)], []) + pool_ids(q)[:15])), k),
}
def run(name, xs, k):
    f = S[name]; strict = part = chars = 0
    for x in xs:
        got = f(x["question"], k); gs = set(x["gold_chunk_ids"]); h = len(gs & set(got))
        strict += h == len(gs); part += h / len(gs); chars += sum(len(by_id[c].text) for c in got) / len(got)
    n = len(xs); return {"strict": round(strict / n, 3), "partial": round(part / n, 3), "avg_chars_per_chunk": round(chars / n)}
def main():
    if "--test" in sys.argv:
        name = sys.argv[sys.argv.index("--test") + 1]; xs = [x for x in g if x["split"] == "test"]
        res = {"strategy": name, "n": len(xs), **{f"k{k}": {"base": run("base", xs, k), name: run(name, xs, k)} for k in (5, 8)}}
        print(json.dumps(res, indent=1)); json.dump(res, open(ROOT / "results/h4_sweep_test.json", "w"), indent=1)
    else:
        xs = [x for x in g if x["split"] == "dev"]; res = {"n": len(xs)}
        for name in S:
            res[name] = {f"k{k}": run(name, xs, k) for k in (5, 8)}; print(f"{name:20s}", res[name], flush=True)
        json.dump(res, open(ROOT / "results/h4_sweep_dev.json", "w"), indent=1)

if __name__ == "__main__":
    main()
