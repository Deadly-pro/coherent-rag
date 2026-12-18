"""Decisive cache experiment (real docs, flash model): which cache design serves paraphrases WITHOUT serving stale/wrong answers?

Stream = for every answerable question, its paraphrase and an exact repeat, shuffled, after the corpus changed.
Scenarios: S1 value edits (index rebuilt) | S2 superseding docs inserted (index rebuilt) | S3 same inserts, index LAGGING.
Arms: no cache; exact+TTL; exact+hash gate (current design); semantic (no gate / hash-valid / hash-valid + same top-5 set,
each also with an index-version check). 'Wrong' = served answer fails the CURRENT gold while a fresh answer passes.
Retrieval is the old retriever (no contextual header) so the warm answers come free from the disk cache."""
import json, random, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings
from coherent_rag.ingest import ingest_directory
from coherent_rag.metrics import answer_correct
from coherent_rag.pipeline import answer_question
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever
from run_eval import LLM_CACHE, Ledger, load_jsonl

st = Settings.from_env(); tr = Ledger(st.max_spend_usd); F = st.workhorse_model
G = [x for x in load_jsonl(ROOT / "eval/golden_real.jsonl") if not x["unanswerable"]]
PARA = {p["id"]: p["paraphrase"] for p in load_jsonl(ROOT / "eval/paraphrases.jsonl")}
TAUS = (0.85, 0.90, 0.95)
N_CHG, SEED = 12, 7

def build(mut=None):
    reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data/corpus_real")
    if mut: mut(reg)
    r = HybridRetriever(reg, contextual_header=False); r.build_index(); r.built_version = reg.ver = getattr(reg, "ver", 0)
    return reg, r

base_reg, base_r = build()
emb_model = base_r._model
texts = {c.chunk_id: c.text for c in base_reg.list_chunks()}
def literal(x):
    a = x["answer"].replace("`", "").strip(); t = texts[x["gold_chunk_ids"][0]]
    return a if len(a) >= 3 and a in t and x["kind"] == "single" else None
cands = [x for x in G if literal(x)]
rnd = random.Random(SEED); rnd.shuffle(cands)
EDIT, ERR = cands[:N_CHG], cands[N_CHG:2 * N_CHG]

def ans(r, q):  # fresh answer: (abstained, text, ctx{id:hash}, top5 set)
    a = answer_question(q, r, mode="baseline", workhorse=F, oracle=F, tracker=tr, llm_cache_dir=LLM_CACHE)
    ctx = r.search(q, k=5)
    return {"abst": a.abstained, "text": a.answer, "hashes": {c.chunk_id: c.content_hash for c in ctx}, "set": frozenset(c.chunk_id for c in ctx), "cost": a.cost_usd}

def scenario(name):
    if name == "S0":  # nothing changed: pure hit-rate / false-hit measurement
        return base_reg, base_r, {x["id"]: x["answer"] for x in G}, set()
    if name == "S1":
        def mut(reg):
            for i, x in enumerate(EDIT):
                cid = x["gold_chunk_ids"][0]; rec = reg.get_chunk(cid)
                reg.upsert_chunk(cid, rec.doc_id, rec.text.replace(literal(x), f"ZETA-{i}", 1))
            reg.ver = 1
        reg, r = build(mut); gold = {x["id"]: f"ZETA-{i}" for i, x in enumerate(EDIT)}; changed = EDIT
    else:
        def mut(reg):
            for i, x in enumerate(ERR):
                reg.upsert_chunk(f"errata.md::c{i:04d}", "errata.md", f"Correction notice (supersedes earlier documentation). Question: {x['question']} Current answer: ZETA-{i}.")
            reg.ver = 1
        reg, r = build(mut) if name == "S2" else (None, None)
        if name == "S3":  # index lags: registry gets the new chunks, the retriever keeps the old index
            reg, _ = build(mut); r = base_r; r.built_version = 0
        gold = {x["id"]: f"ZETA-{i}" for i, x in enumerate(ERR)}; changed = ERR
    gold_cur = {x["id"]: gold.get(x["id"], x["answer"]) for x in G}
    # drop siblings whose own gold literal was overwritten by an edit
    skip = set()
    if name == "S1":
        for x in G:
            if x["id"] not in gold and not answer_correct(x["answer"], reg.get_chunk(x["gold_chunk_ids"][0]).text) and x["gold_chunk_ids"][0] in {c["gold_chunk_ids"][0] for c in EDIT}: skip.add(x["id"])
    return reg, r, gold_cur, skip

import os
HALF = os.environ.get("WARM") == "half"   # only even-indexed questions are in the warm cache; the rest test sibling confusion
WARMSET = {x["id"] for i, x in enumerate(G) if not HALF or i % 2 == 0}
stream = [(x["id"], PARA[x["id"]], "para") for x in G] + [(x["id"], x["question"], "repeat") for x in G if x["id"] in WARMSET]
random.Random(1).shuffle(stream)
allq = sorted({q for _, q, _ in stream} | {x["question"] for x in G})
E = dict(zip(allq, emb_model.encode(allq, normalize_embeddings=True)))
warm0 = {x["id"]: ans(base_r, x["question"]) for x in G}   # free: disk-cached flash answers

ARMS = [("none", None)] + [(f"exact_ttl{t}", ("ttl", t)) for t in (50, 10**9)] + [("exact_hash", ("eh", 0)), ("exact_hash_idxver", ("eh", 1))]
for t in TAUS: ARMS += [(f"sem{t}_nogate", ("sem", t, 0, 0, 0)), (f"sem{t}_hash", ("sem", t, 1, 0, 0)),
                        (f"sem{t}_hash_top5", ("sem", t, 1, 1, 0)), (f"sem{t}_hash_top5_idxver", ("sem", t, 1, 1, 1))]

def run(name):
    reg, r, gold_cur, skip = scenario(name)
    fresh = {}
    def F_(q):
        if q not in fresh: fresh[q] = ans(r, q)
        return fresh[q]
    res = {}
    for arm, spec in ARMS:
        entries = [{"q": x["question"], "e": E[x["question"]], "a": warm0[x["id"]], "t": 0} for x in G if x["id"] in WARMSET]  # warm cache, t=0
        n = hits = wrong = paraH = repH = unH = unN = 0
        for t, (qid, q, kind) in enumerate(stream, 1):
            if qid in skip: continue
            n += 1; f = F_(q); cur = f; hit = None; unc = kind == "para" and qid not in WARMSET; unN += unc
            if spec is not None:
                kind_, *p = spec
                if kind_ == "ttl":
                    hit = next((e for e in entries if e["q"] == q and t - e["t"] <= p[0]), None)
                elif kind_ == "eh":
                    if not (p[0] and r.built_version != reg.ver):
                        hit = next((e for e in entries if e["q"] == q and e["a"]["hashes"] == f["hashes"] and reg.are_valid(e["a"]["hashes"])), None)
                else:
                    tau, hv, tp, iv = p
                    if not (iv and r.built_version != reg.ver):
                        qe = E[q]; best = max(entries, key=lambda e: float(e["e"] @ qe)); 
                        if float(best["e"] @ qe) >= tau and (not hv or reg.are_valid(best["a"]["hashes"])) and (not tp or best["a"]["set"] == f["set"]):
                            hit = best
            if hit is not None:
                hits += 1; served = hit["a"]; (paraH if kind == "para" else repH).__class__
                unH += unc
                if kind == "para": paraH += 1
                else: repH += 1
                g = gold_cur[qid]; ok_s = (not served["abst"]) and answer_correct(g, served["text"]); ok_f = (not f["abst"]) and answer_correct(g, f["text"])
                wrong += (not ok_s) and ok_f
            else:
                entries.append({"q": q, "e": E[q], "a": f, "t": t})
        res[arm] = {"n": n, "hit_rate": round(hits / n, 3), "paraphrase_hit_rate": round(paraH / len(G), 3), "repeat_hit_rate": round(repH / max(1, len(WARMSET)), 3),
                    "uncached_original_hit_rate": round(unH / unN, 3) if unN else None,
                    "wrong_served": wrong, "unsafe_rate": round(wrong / n, 4), "false_hit_rate": round(wrong / hits, 4) if hits else 0.0}
        print(name, f"{arm:28s}", res[arm], flush=True)
    return res

out = {s: run(s) for s in os.environ.get("SCEN", "S1,S2,S3").split(",")}
out["spent_cumulative"] = tr.spent_usd
json.dump(out, open(ROOT / ("results/cache_sim_half.json" if HALF else "results/cache_sim.json"), "w"), indent=1)
