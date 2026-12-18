"""One paraphrase per answerable real-doc question, written by the cheap workhorse (not by the evaluated cache)."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "eval"))
from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
from coherent_rag.config import Settings
from coherent_rag.llm import generate
from run_eval import LLM_CACHE, Ledger, load_jsonl
P = ("Rewrite the question below using clearly different wording and sentence structure, keeping exactly the same meaning "
     "and keeping every technical identifier, name and number unchanged. Do NOT answer it. Output only the rewritten question.\n\nQuestion: ")
st = Settings.from_env(); tr = Ledger(st.max_spend_usd); out = []
for x in load_jsonl(ROOT / "eval/golden_real.jsonl"):
    if x["unanswerable"]: continue
    t = generate(st.workhorse_model, [{"role": "user", "content": P + x["question"]}], tracker=tr, max_tokens=1500, cache_dir=LLM_CACHE).text.strip().strip('"')
    out.append({"id": x["id"], "paraphrase": t})
(ROOT / "eval/paraphrases.jsonl").write_text("\n".join(json.dumps(o) for o in out) + "\n")
print(len(out), "paraphrases, spent", round(tr.spent_usd, 3))
