"""Free (no LLM) retrieval sweep on the real-doc set. Tune on DEV (even index), report TEST (odd index)."""
import json, re, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import faiss
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer
from coherent_rag.ingest import ingest_directory
from coherent_rag.registry import Registry

PFX = "Represent this sentence for searching relevant passages: "
base_tok = lambda t: re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", t.lower())  # noqa: E731
def code_tok(t):  # keep identifiers whole AND split them (-DLARGE_CONFIG, openvpn_decrypt_aead)
    low = t.lower()
    whole = re.findall(r"[a-z0-9][a-z0-9_\-\.\$]*[a-z0-9]|[a-z0-9]", low)
    return base_tok(t) + [w for w in whole if re.search(r"[_\-\.\$]", w)]

def title(doc): return re.sub(r"[_\-]", " ", doc.rsplit(".", 1)[0])

def run(corpus, golden_path, variants):
    reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data" / corpus)
    ch = reg.list_chunks()
    g = [json.loads(l) for l in open(ROOT / "eval" / golden_path)]
    g = [x for x in g if not x["unanswerable"]]
    model = SentenceTransformer("BAAI/bge-small-en-v1.5")
    emb = {}
    for hdr in (False, True):
        txt = [(f"{title(c.doc_id)}\n" if hdr else "") + c.text for c in ch]
        emb[hdr] = np.asarray(model.encode(txt, normalize_embeddings=True), dtype="float32")
    qv = np.asarray(model.encode([PFX + x["question"] for x in g], normalize_embeddings=True), dtype="float32")
    out = {}
    for name, (hdr, tok, sw, pool) in variants.items():
        docs = [(f"{title(c.doc_id)}\n" if hdr else "") + c.text for c in ch]
        bm = BM25Okapi([tok(d) for d in docs])
        sims = qv @ emb[hdr].T
        ranks = []
        for i, x in enumerate(g):
            d = list(np.argsort(-sims[i])[:pool]); s = list(np.argsort(-bm.get_scores(tok(x["question"])), kind="stable")[:pool])
            sc = {}
            for r, j in enumerate(d, 1): sc[j] = sc.get(j, 0) + 1 / (60 + r)
            for r, j in enumerate(s, 1): sc[j] = sc.get(j, 0) + sw / (60 + r)
            ranks.append([ch[j].chunk_id for j in sorted(sc, key=lambda j: (-sc[j], j))])
        res = {}
        for k in (5, 8):
            hit = [all(c in r[:k] for c in x["gold_chunk_ids"]) for x, r in zip(g, ranks)]
            res[f"dev@{k}"] = round(float(np.mean(hit[0::2])), 3); res[f"test@{k}"] = round(float(np.mean(hit[1::2])), 3)
            res[f"all@{k}"] = round(float(np.mean(hit)), 3)
        out[name] = res
        print(f"{name:28s}", res, flush=True)
    return out

V = {"baseline": (False, base_tok, 1.0, 20), "+header": (True, base_tok, 1.0, 20),
     "+codetok": (False, code_tok, 1.0, 20), "+header+codetok": (True, code_tok, 1.0, 20),
     "+header+codetok sw1.5": (True, code_tok, 1.5, 20), "+header+codetok pool50": (True, code_tok, 1.0, 50),
     "+header+codetok sw1.5 p50": (True, code_tok, 1.5, 50)}
if __name__ == "__main__":
    res = {"real": run("corpus_real", "golden_real.jsonl", V), "synthetic": run("corpus", "golden.jsonl", V)}
    (ROOT / "results" / "retrieval_sweep.json").write_text(json.dumps(res, indent=1))
