"""Free, deterministic access-control demo (no model calls). Corpus projects are split into 3 groups; for each principal we run every
real-set and hard-set question through filtered retrieval and report: (1) chunks from documents the principal may NOT see that were
returned (must be 0), (2) recall@5 on the questions whose gold chunks are all visible, filtered vs unfiltered (the cost of filtering),
(3) questions whose gold is hidden (the system should not be able to answer these for that principal)."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from coherent_rag.access import Principal, apply_acl
from coherent_rag.ingest import ingest_directory
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever

RULES = {**{f"{p}_*": ["infra"] for p in ("systemd", "openvpn", "cryptsetup", "audit", "sudo")},
         **{f"{p}_*": ["libs"] for p in ("gc", "pcre2", "libsamplerate", "userspace-rcu")},
         **{f"{p}_*": ["boot"] for p in ("limine-snapper-sync", "limine")}}   # limine-snapper-sync listed first: first match wins
reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data/corpus_real"); acl = apply_acl(reg, RULES)
R = HybridRetriever(reg); R.build_index(); doc = {c.chunk_id: c.doc_id for c in R._chunks}
load = lambda p: [json.loads(l) for l in open(ROOT / p)]
sets = {"real": [x for x in load("eval/golden_real.jsonl") if not x["unanswerable"]], "hard": load("eval/golden_hard.jsonl")}
out = {"acl": acl, "principals": {}}
for g in ("infra", "libs", "boot", "nogroup"):
    P = Principal(g, frozenset() if g == "nogroup" else frozenset({g})); vis = reg.visible_doc_ids(P.groups); row = {"visible_docs": len(vis)}
    for name, xs in sets.items():
        leaked = ret = n_vis = hit_f = hit_u = n_hidden = hidden_top5 = 0
        for x in xs:
            got = [c.chunk_id for c in R.search(x["question"], k=5, principal=P)]; ret += len(got)
            leaked += sum(doc[c] not in vis for c in got)
            gold_visible = all(doc[c] in vis for c in x["gold_chunk_ids"])
            if gold_visible:
                n_vis += 1; hit_f += set(x["gold_chunk_ids"]) <= set(got)
                hit_u += set(x["gold_chunk_ids"]) <= {c.chunk_id for c in R.search(x["question"], k=5)}
            else:
                n_hidden += 1; hidden_top5 += any(c in x["gold_chunk_ids"] for c in got)
        row[name] = {"questions": len(xs), "chunks_returned": ret, "restricted_chunks_returned": leaked,
                     "gold_visible_questions": n_vis, "recall5_filtered": round(hit_f / n_vis, 3) if n_vis else None,
                     "recall5_unfiltered_same_questions": round(hit_u / n_vis, 3) if n_vis else None,
                     "gold_hidden_questions": n_hidden, "hidden_gold_chunks_in_top5": hidden_top5}
    out["principals"][g] = row; print(g, json.dumps(row), flush=True)
json.dump(out, open(ROOT / "results/acl_demo.json", "w"), indent=1)
