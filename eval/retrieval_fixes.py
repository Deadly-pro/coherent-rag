"""Free retrieval diagnosis + fixes (no model calls). Pool=20 to match production search().
Part A: where do gold chunks rank, what fills the top 5 on missed questions, are labels lost with section headings.
Part B: fixes tuned on hard-dev, winners run once on hard-test, and checked on the real set (single-fact, must not drop).
Caveat: questions were written by an LLM reading the chunks, so they echo chunk wording (favours keyword search)."""
import json, re, sys, collections
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from coherent_rag.ingest import ingest_directory, chunk_text
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever, rrf_fuse

POOL = 20
reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data/corpus_real")
R = HybridRetriever(reg); R.build_index(); by = {c.chunk_id: c for c in R._chunks}
load = lambda p: [json.loads(l) for l in open(ROOT / p)]
hard, real = load("eval/golden_hard.jsonl"), [x for x in load("eval/golden_real.jsonl") if not x["unanswerable"]]

# section path per chunk: headings preceding the chunk in its source doc
sect = {}
for doc in sorted({c.doc_id for c in R._chunks}):
    text = (ROOT / "data/corpus_real" / doc).read_text(); cur = 0; hs = []
    for i, ch in enumerate(chunk_text(text)):
        p = text.find(ch[:80], cur); p = cur if p < 0 else p; cur = p
        hs = [l.strip("# ").strip() for l in text[:p].splitlines() if l.startswith("#")]
        own = [l.strip("# ").strip() for l in ch.splitlines() if l.startswith("#")]
        sect[f"{doc}::c{i:04d}"] = [h for h in hs[-2:] if h not in own]   # last 2 headings not already inside the chunk
STOP = set("which what when where does that this with from into have used uses default value whose their there about between".split())
terms = lambda s: {t for t in re.findall(r"[a-zA-Z_$-]{5,}", s.lower()) if t not in STOP}

def top(q, k=5): s = rrf_fuse(R._dense_ids(q, POOL), R._sparse_ids(q, POOL)); return sorted(s, key=lambda c: (-s[c], c))[:k]
A = {}
for name, xs in (("hard", hard), ("real", real)):
    occ = collections.Counter(); found = collections.Counter(); lost_label = 0; miss_chunks = 0; ranks = collections.Counter()
    for x in xs:
        g = set(x["gold_chunk_ids"]); t = top(x["question"])
        if g <= set(t): continue
        found["partly found" if g & set(t) else "no gold chunk found"] += 1
        for c in t:
            if c in g: occ["other gold chunk (question's own)"] += 1
            elif by[c].doc_id == by[next(iter(g))].doc_id: occ["same document, not gold"] += 1
            else: occ["other document"] += 1
        for cid in g - set(t):
            miss_chunks += 1
            qt = terms(x["question"]); inchunk = {w for w in qt if w in by[cid].text.lower()}
            inhead = {w for w in qt if w in " ".join(sect[cid]).lower()} - inchunk
            lost_label += bool(inhead)
        full = sorted(rrf_fuse(R._dense_ids(x["question"], POOL), R._sparse_ids(x["question"], POOL)).items(), key=lambda kv: (-kv[1], kv[0]))
        order = [c for c, _ in full]
        for cid in g - set(t): ranks["6-10" if cid in order[5:10] else "11-20" if cid in order[10:] else "not in pool of 20"] += 1
    A[name] = {"questions_missed": sum(found.values()), "found_status": dict(found), "top5_occupants_of_missed": dict(occ),
               "missed_gold_chunks": miss_chunks, "rank_of_missed_gold": dict(ranks),
               "missed_gold_where_a_question_term_is_only_in_heading": lost_label}
    print(name, json.dumps(A[name], indent=1), flush=True)
json.dump(A, open(ROOT / "results/retrieval_diagnosis.json", "w"), indent=1)

# ---- Part B: fixes
CODE = re.compile(r"\$[A-Za-z_]+|--[a-z][a-z-]+|\b\w+=|\b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b|\w+\(\)|`[^`]+`")
def weighted(rv, q, k, ws=1.0, pool=POOL):
    w = ws if CODE.search(q) else 1.0
    d, s = rv._dense_ids(q, pool), rv._sparse_ids(q, pool); sc = {}
    for r, c in enumerate(d, 1): sc[c] = sc.get(c, 0) + 1 / (60 + r)
    for r, c in enumerate(s, 1): sc[c] = sc.get(c, 0) + w / (60 + r)
    return sorted(sc, key=lambda c: (-sc[c], c))[:k]
def parts(q):
    ps = [p.strip() for p in re.split(r",\s*(?:and\s+)?|\s+and\s+|;", q.rstrip("? ")) if len(p.strip()) > 12]; return ps if len(ps) > 1 else [q]
def rr(lists, k=None):
    out = []
    for i in range(max(map(len, lists))):
        for l in lists:
            if i < len(l) and l[i] not in out: out.append(l[i])
    return out[:k] if k else out
class Sect(HybridRetriever):   # F2: section path in the indexed text
    def _indexed(self, c): return super()._indexed(c).replace("\n", " | " + " > ".join(sect[c.chunk_id]) + "\n", 1) if sect[c.chunk_id] else super()._indexed(c)
S2 = Sect(reg); S2._model = R._model; S2.build_index()
V = {  # name -> f(question, k) -> ids
 "base": lambda q, k: weighted(R, q, k),
 "F1 split, equal budget (k)": lambda q, k: rr([weighted(R, p, 20) for p in parts(q)], k),
 "F1b split, 3 per part (budget = 3 x parts)": lambda q, k: rr([weighted(R, p, 3) for p in parts(q)]),
 "F2 section path": lambda q, k: weighted(S2, q, k),
 "F3 keyword x2 on code-like queries": lambda q, k: weighted(R, q, k, 2.0),
 "F3b keyword x3": lambda q, k: weighted(R, q, k, 3.0),
 "F2+F3": lambda q, k: weighted(S2, q, k, 2.0),
 "F1+F2": lambda q, k: rr([weighted(S2, p, 20) for p in parts(q)], k),
}
def ev(xs, f, k):
    ok = n = 0; 
    for x in xs: ids = f(x["question"], k); ok += set(x["gold_chunk_ids"]) <= set(ids); n += len(ids)
    return round(ok / len(xs), 3), round(n / len(xs), 1)
dev = [x for x in hard if x["split"] == "dev"]; test = [x for x in hard if x["split"] == "test"]
B = {}
for name, f in V.items():
    B[name] = {"hard_dev": {f"k{k}": ev(dev, f, k) for k in (5, 8)}, "real_all": {f"k{k}": ev(real, f, k) for k in (5, 8)}}
    print(f"{name:45s}", B[name], flush=True)
json.dump(B, open(ROOT / "results/retrieval_fixes_dev.json", "w"), indent=1)
if "--test" in sys.argv:
    names = sys.argv[sys.argv.index("--test") + 1].split("|")
    T = {n: {f"k{k}": ev(test, V[n], k) for k in (5, 8)} for n in ["base"] + names}; print("TEST", json.dumps(T, indent=1))
    json.dump(T, open(ROOT / "results/retrieval_fixes_test.json", "w"), indent=1)
