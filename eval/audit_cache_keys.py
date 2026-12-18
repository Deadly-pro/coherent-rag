"""Free analysis: how many OTHER questions does an edit to one chunk invalidate under three key designs?
top5 = key on all retrieved chunks (current); cited = key on cited chunks only. Compared on the 75-chunk synthetic
corpus (27 real mutations) and the ~1000-chunk real corpus (every chunk that is some question's gold)."""
import json, sys, statistics as st
from pathlib import Path
sys.path.insert(0, "src")
from coherent_rag.ingest import ingest_directory
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever

def setup(corpus, golden):
    reg = Registry(":memory:"); ingest_directory(reg, Path("data") / corpus)
    r = HybridRetriever(reg, contextual_header=False); r.build_index()
    g = [json.loads(l) for l in open(f"eval/{golden}")]
    top = {x["id"]: {c.chunk_id for c in r.search(x["question"], k=5)} for x in g}
    return g, top, len(reg.list_chunks())

out = {}
g, top, nch = setup("corpus", "golden.jsonl")
cited = {row["id"]: set(row["cited"]) for row in json.load(open("results/tiered.json"))["rows"]}
muts = [json.loads(l) for l in open("eval/mutations.jsonl")]
tp, ci = [], []
for m in muts:
    ch = set(m["changed_chunk_ids"])
    tp.append(sum(1 for q in top if top[q] & ch)); ci.append(sum(1 for q in cited if cited[q] & ch))
out["synthetic"] = {"chunks": nch, "questions": len(g), "mean_invalidated_top5_key": round(st.mean(tp), 2),
                    "mean_invalidated_cited_key": round(st.mean(ci), 2),
                    "pct_questions_top5": round(100 * st.mean(tp) / len(g), 1), "pct_questions_cited": round(100 * st.mean(ci) / len(g), 1)}
g2, top2, nch2 = setup("corpus_real", "golden_real.jsonl")
gold = sorted({c for x in g2 for c in x["gold_chunk_ids"]})
tp2 = [sum(1 for q in top2 if c in top2[q]) for c in gold]
out["real"] = {"chunks": nch2, "questions": len(g2), "edited_chunks_sampled": len(gold),
               "mean_invalidated_top5_key": round(st.mean(tp2), 2), "pct_questions_top5": round(100 * st.mean(tp2) / len(g2), 1),
               "note": "each edit touches a gold chunk; ~1 question is truly affected, the rest is needless"}
print(json.dumps(out, indent=1)); json.dump(out, open("results/audit_cache_keys.json", "w"), indent=1)
