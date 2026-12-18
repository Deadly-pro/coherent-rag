"""V1.2: build an independently-written question set over REAL docs (data/corpus_real).

Questions are written by gemini-3.8-flash (a third family: neither the DeepSeek workhorse nor the
Claude oracle) from sampled passages, without seeing any pipeline output. Every answerable question
must carry a verbatim evidence quote that matches exactly one chunk; otherwise it is dropped.
Unanswerable questions are LLM-written and NOT machine-validated (flagged in the output).
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings  # noqa: E402
from coherent_rag.ingest import ingest_directory  # noqa: E402
from coherent_rag.llm import generate  # noqa: E402
from coherent_rag.registry import Registry  # noqa: E402
from run_eval import LLM_CACHE, Ledger  # noqa: E402

WRITER = "gemini-3.8-flash"
N_SINGLE, N_MULTI, SEED = 42, 14, 12
norm = lambda s: re.sub(r"\s+", " ", s).strip().lower()  # noqa: E731

SINGLE = """You write evaluation questions for a retrieval QA test. Read the PASSAGE and write:
- 3 answerable questions, each answerable ONLY from this passage, each with a self-contained wording (it must make sense without seeing the passage, so name the tool/library/topic). Prefer specific facts: values, flags, names, versions, conditions.
- 1 unanswerable question that is on the same topic and sounds natural but whose answer is NOT stated in the passage (and is unlikely to be in nearby text).
For each answerable question give "answer" (shortest exact phrase, max 8 words, copied from the passage) and "evidence" (one verbatim sentence or line copied exactly from the passage that contains the answer).
Return ONLY JSON: {"answerable":[{"question":..,"answer":..,"evidence":..}],"unanswerable":[{"question":..}]}

PASSAGE:
"""
MULTI = """You write evaluation questions for a retrieval QA test. Below are two PASSAGES (A, B) from the same document. Write 1 question that needs a fact from A AND a fact from B to answer (e.g. combine two values, or compare two conditions). Self-contained wording; name the tool/topic. Give "answer" (short, max 12 words) and "evidence_a", "evidence_b": one verbatim sentence/line copied exactly from each passage.
Return ONLY JSON: {"question":..,"answer":..,"evidence_a":..,"evidence_b":..}

PASSAGE A:
"""


def jload(text):
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def owner(chunks, quote):
    q = norm(quote)
    hits = [c for c in chunks if q and q in norm(c["text"])]
    return hits[0]["id"] if len(hits) == 1 else None


def main():
    st = Settings.from_env()
    tr = Ledger(st.max_spend_usd)
    reg = Registry(":memory:")
    ingest_directory(reg, ROOT / "data" / "corpus_real")
    chunks = [{"id": r.chunk_id, "doc": r.doc_id, "text": r.text} for r in reg.list_chunks()]
    print(len(chunks), "chunks", flush=True)
    rnd = random.Random(SEED)
    good = [c for c in chunks if 400 <= len(c["text"]) <= 1000 and sum(ch.isalpha() for ch in c["text"]) > 0.6 * len(c["text"])]
    by_doc = {}
    for c in good:
        by_doc.setdefault(c["doc"], []).append(c)
    pick = []
    docs = sorted(by_doc)
    while len(pick) < N_SINGLE + N_MULTI:  # round-robin over docs so every doc is covered
        for d in docs:
            if by_doc[d] and len(pick) < N_SINGLE + N_MULTI:
                pick.append(by_doc[d].pop(rnd.randrange(len(by_doc[d]))))
    single, multi_src = pick[:N_SINGLE], pick[N_SINGLE:]
    out = []
    for c in single:
        d = jload(generate(WRITER, [{"role": "user", "content": SINGLE + c["text"]}], tracker=tr,
                           max_tokens=6000, cache_dir=LLM_CACHE).text)
        if not d:
            continue
        for q in d.get("answerable", []):
            gid = owner(chunks, q.get("evidence", ""))
            if gid and q.get("question") and q.get("answer"):
                out.append({"question": q["question"], "answer": q["answer"], "gold_chunk_ids": [gid],
                            "unanswerable": False, "kind": "single", "source_chunk": c["id"]})
        for q in d.get("unanswerable", [])[:1]:
            out.append({"question": q["question"], "answer": None, "gold_chunk_ids": [],
                        "unanswerable": True, "kind": "unanswerable_unvalidated", "source_chunk": c["id"]})
    for c in multi_src:  # pair with the next chunk of the same doc
        nxt = next((x for x in chunks if x["doc"] == c["doc"] and x["id"] > c["id"] and len(x["text"]) > 300), None)
        if not nxt:
            continue
        d = jload(generate(WRITER, [{"role": "user", "content": f"{MULTI}{c['text']}\n\nPASSAGE B:\n{nxt['text']}"}],
                           tracker=tr, max_tokens=6000, cache_dir=LLM_CACHE).text)
        if not d:
            continue
        a, b = owner(chunks, d.get("evidence_a", "")), owner(chunks, d.get("evidence_b", ""))
        if a and b and a != b and d.get("question") and d.get("answer"):
            out.append({"question": d["question"], "answer": d["answer"], "gold_chunk_ids": [a, b],
                        "unanswerable": False, "kind": "multi", "source_chunk": c["id"]})
    seen, final = set(), []
    for g in out:
        k = norm(g["question"])
        if k not in seen:
            seen.add(k)
            final.append({"id": f"r{len(final) + 1:03d}", **g})
    (ROOT / "eval" / "golden_real.jsonl").write_text("\n".join(json.dumps(g) for g in final) + "\n")
    kinds = {}
    for g in final:
        kinds[g["kind"]] = kinds.get(g["kind"], 0) + 1
    print(kinds, "docs covered:", len({g['source_chunk'].split('::')[0] for g in final}), f"spent ${tr.spent_usd:.3f}")


if __name__ == "__main__":
    main()
