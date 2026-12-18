"""H4: build a HARD, held-out question set over the real docs (eval/golden_hard.jsonl).

Difficulty comes from needing 2-3 separate chunks (not obscure facts; see docs/h5-closed-book.md). Written by gemini-3.8-flash
without seeing any pipeline output. Source chunks exclude every chunk used by golden_real.jsonl, so this set is held out from
all rules tuned so far. Every answerable question carries one verbatim evidence quote per chunk; each must match exactly one chunk.
Items get split=dev/test alternately: tune on dev, report on test.
"""
import json, random, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings
from coherent_rag.ingest import ingest_directory
from coherent_rag.llm import generate
from coherent_rag.registry import Registry
from run_eval import LLM_CACHE, Ledger, load_jsonl

WRITER, SEED, N2, N3 = "gemini-3.8-flash", 41, 70, 40
norm = lambda s: re.sub(r"\s+", " ", s).strip().lower()
PROMPT = """You write HARD evaluation questions for a retrieval QA test. Below are {n} PASSAGES from the same document set. Write ONE question
that can only be answered by combining a fact from EACH passage (compare two values, combine conditions, pick the one that satisfies
both constraints, list items from different places). It must be impossible to answer from any single passage. Self-contained wording
that names the tool/topic and does not mention 'passage'. The answer must be SHORT (max 12 words) and made of names, flags, numbers or
values that literally appear in the passages (no free-form explanation). Give one verbatim evidence sentence/line per passage, copied exactly.
Return ONLY JSON: {{"question":..,"answer":..,"evidence":["<from A>","<from B>"{c}]}}
{body}"""

def jload(t):
    m = re.search(r"\{.*\}", t, re.S)
    try: return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError: return None

st = Settings.from_env(); tr = Ledger(st.max_spend_usd)
reg = Registry(":memory:"); ingest_directory(reg, ROOT / "data/corpus_real")
chunks = [{"id": r.chunk_id, "doc": r.doc_id, "text": r.text} for r in reg.list_chunks()]
used = {c for x in load_jsonl(ROOT / "eval/golden_real.jsonl") for c in x["gold_chunk_ids"] + [x["source_chunk"]]}
good = [c for c in chunks if c["id"] not in used and 300 <= len(c["text"]) <= 1000 and sum(ch.isalpha() for ch in c["text"]) > .6 * len(c["text"])]
by_doc = {}
for c in good: by_doc.setdefault(c["doc"], []).append(c)
by_doc = {d: v for d, v in by_doc.items() if len(v) >= 3}
rnd = random.Random(SEED); docs = sorted(by_doc); out = []
def owner(q):
    q = norm(q); h = [c for c in chunks if q and q in norm(c["text"])]; return h[0]["id"] if len(h) == 1 else None
jobs = [(2, docs[i % len(docs)]) for i in range(N2)] + [(3, docs[i % len(docs)]) for i in range(N3)]
dropped = 0
for n, d in jobs:
    ps = rnd.sample(by_doc[d], n)
    body = "".join(f"\nPASSAGE {'ABC'[i]}:\n{p['text']}\n" for i, p in enumerate(ps))
    r = generate(WRITER, [{"role": "user", "content": PROMPT.format(n=n, c=',"<from C>"' if n == 3 else "", body=body)}],
                 tracker=tr, max_tokens=6000, cache_dir=LLM_CACHE)
    j = jload(r.text)
    ev = j.get("evidence") if j else None
    ids = [owner(e) for e in ev] if isinstance(ev, list) else []
    if not (j and j.get("question") and j.get("answer") and len(ids) == n and all(ids) and len(set(ids)) == n):
        dropped += 1; continue
    out.append({"question": j["question"], "answer": j["answer"], "gold_chunk_ids": ids, "unanswerable": False,
                "kind": f"hard{n}", "source_chunk": ps[0]["id"]})
seen, final = set(), []
for g in out:
    k = norm(g["question"])
    if k not in seen:
        seen.add(k); final.append({"id": f"h{len(final)+1:03d}", "split": "dev" if len(final) % 2 == 0 else "test", **g})
(ROOT / "eval/golden_hard.jsonl").write_text("\n".join(json.dumps(g) for g in final) + "\n")
print(len(final), "kept,", dropped, "dropped; kinds", {k: sum(g["kind"] == k for g in final) for k in ("hard2", "hard3")},
      "docs", len({g["gold_chunk_ids"][0].split("::")[0] for g in final}), f"spent_cumulative ${tr.spent_usd:.4f}")
