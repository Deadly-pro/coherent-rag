"""Evaluation harness for coherent-rag (offline eval on a fixed synthetic corpus).

Modes:
  baseline - frontier (oracle) model answers every question
  tiered   - cheap workhorse, escalate to the oracle via the router (no answer cache)
  cached   - tiered + registry-gated answer cache, replayed across the 27 mutations,
             compared with a naive query-keyed cache that never invalidates

All modes share the retriever and golden set. LLM responses are cached on disk and every live
dollar goes into a ledger, so the spend cap (COHERENT_RAG_MAX_SPEND_USD) holds across runs.
Usage: python eval/run_eval.py --mode baseline|tiered|cached [--limit N]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from coherent_rag.cache import AnswerCache  # noqa: E402
from coherent_rag.config import Settings  # noqa: E402
from coherent_rag.ingest import ingest_directory, ingest_document  # noqa: E402
from coherent_rag.llm import CostTracker  # noqa: E402
from coherent_rag.metrics import answer_correct, citation_supported  # noqa: E402
from coherent_rag.pipeline import answer_question  # noqa: E402
from coherent_rag.registry import Registry  # noqa: E402
from coherent_rag.retrieve import HybridRetriever  # noqa: E402

RUNS = ROOT / "results" / "runs"
LLM_CACHE = str(RUNS / "llmcache")
LEDGER = RUNS / "spend.json"


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


class Ledger(CostTracker):
    """CostTracker whose spend persists across processes (fail closed on the total)."""

    def __init__(self, cap: float) -> None:
        super().__init__(cap)
        self.spent_usd = json.loads(LEDGER.read_text())["spent_usd"] if LEDGER.exists() else 0.0

    def record(self, cost_usd: float) -> None:
        RUNS.mkdir(parents=True, exist_ok=True)
        self.spent_usd += cost_usd
        LEDGER.write_text(json.dumps({"spent_usd": self.spent_usd}))
        self.check()


def correct(g: dict, a) -> bool:
    return a.abstained if g["unanswerable"] else (not a.abstained and answer_correct(g["answer"], a.answer))


def score(golden: list[dict], answers: list, texts: dict[str, str]) -> dict:
    ans = [(g, a) for g, a in zip(golden, answers)]
    answerable = [(g, a) for g, a in ans if not g["unanswerable"]]
    unans = [(g, a) for g, a in ans if g["unanswerable"]]
    answered = [(g, a) for g, a in answerable if not a.abstained and a.cited_ids]
    prec = [len(set(a.cited_ids) & set(g["gold_chunk_ids"])) / len(a.cited_ids) for g, a in answered]
    faith = [citation_supported(a.answer, [texts[c] for c in a.cited_ids if c in texts]) for g, a in answered]
    lat = sorted(a.latency_s for a in answers)
    esc = [(g, a) for g, a in ans if a.draft is not None and a.tier == "L3_oracle"]
    # an escalation was "needed" if the workhorse draft alone would have been wrong
    needed = [not ((g["unanswerable"] and not a.draft["answerable"]) or
                   (not g["unanswerable"] and a.draft["answerable"] and answer_correct(g["answer"], a.draft["answer"])))
              for g, a in esc]
    m = lambda xs: round(sum(xs) / len(xs), 4) if xs else None  # noqa: E731
    out = {
        "n": len(ans),
        "accuracy": m([correct(g, a) for g, a in ans]),
        "answer_accuracy_answerable": m([correct(g, a) for g, a in answerable]),
        "abstention_accuracy_unanswerable": m([a.abstained for g, a in unans]),
        "false_abstain_rate_answerable": m([a.abstained for g, a in answerable]),
        "citation_precision": m(prec),
        "faithfulness_citation_level": m(faith),
        "cost_total_usd": round(sum(a.cost_usd for a in answers), 5),
        "cost_per_query_usd": round(sum(a.cost_usd for a in answers) / len(answers), 6),
        "p95_latency_s": round(lat[min(len(lat) - 1, int(0.95 * len(lat)))], 2),
        "median_latency_s": round(statistics.median(lat), 2),
    }
    drafts = [(g, a) for g, a in ans if a.draft is not None]
    if drafts:
        out["escalation_rate"] = round(len(esc) / len(ans), 4)
        out["escalation_precision"] = m(needed)
        out["workhorse_only_accuracy"] = m([
            (a.draft["answerable"] is False) if g["unanswerable"]
            else (a.draft["answerable"] and answer_correct(g["answer"], a.draft["answer"])) for g, a in drafts])
        out["workhorse_only_cost_usd"] = round(sum(a.draft["cost"] for g, a in drafts), 5)
    return out


def build(db: str | Path = ":memory:"):
    reg = Registry(db)
    ingest_directory(reg, ROOT / "data" / "corpus")
    r = HybridRetriever(reg)
    r.build_index()
    return reg, r


def run_questions(golden, retriever, mode, st, tracker, cache=None):
    out = []
    for i, g in enumerate(golden, 1):
        out.append(answer_question(g["question"], retriever, mode=mode, workhorse=st.workhorse_model,
                                   oracle=st.oracle_model, tracker=tracker, cache=cache,
                                   llm_cache_dir=LLM_CACHE))
        if i % 20 == 0:
            print(f"  {i}/{len(golden)}  spent ${tracker.spent_usd:.3f}", flush=True)
    return out


def replay_mutations(golden, mutations, warm_db, warm, naive, st, tracker):
    """Apply each mutation independently to a copy of the warm state; compare cache policies."""
    gid = {g["id"]: g for g in golden}
    rows = []
    for m in mutations:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "r.sqlite"
            shutil.copy(warm_db, db)
            reg = Registry(db)
            doc_path = ROOT / "data" / "corpus" / m["doc_id"]
            ingest_document(reg, m["doc_id"], doc_path.read_text().replace(m["old_snippet"], m["new_snippet"], 1))
            retr = HybridRetriever(reg)
            retr.build_index()
            cache = AnswerCache(reg)
            affected = set(m["affects_questions"])
            miss_other = hit_other = 0
            for g in golden:  # lookup-only pass over ALL questions (free, local)
                ctx = retr.search(g["question"], k=5)
                hit = cache.lookup(g["question"], {c.chunk_id: c.content_hash for c in ctx}).hit
                if g["id"] not in affected:
                    miss_other, hit_other = miss_other + (not hit), hit_other + hit
            for qid in sorted(affected):
                g, old = gid[qid], warm[qid]
                if not correct(g, old):
                    continue  # nothing to go stale: the cached answer was already wrong
                exp = m["expected_new_answer"]
                exp = exp.get(qid) if isinstance(exp, dict) else exp
                new_gold = {**g, "answer": exp, "unanswerable": exp is None}
                noop = m["kind"] in ("noop_rephrase", "boundary_shift")  # answer is unchanged by design
                naive_ok = correct(new_gold, old)  # naive cache serves `old` unchanged
                ctx = retr.search(g["question"], k=5)
                lookup = cache.lookup(g["question"], {c.chunk_id: c.content_hash for c in ctx})
                if lookup.hit:  # gated cache still served it (changed chunk not in its context)
                    d = json.loads(lookup.answer)
                    new = type(old)(g["question"], d["answer"], d["abstained"], d["cited"], d["tier"], "cache_hit", 0.0, 0.0, True)
                else:
                    new = answer_question(g["question"], retr, mode="tiered", workhorse=st.workhorse_model,
                                          oracle=st.oracle_model, tracker=tracker, cache=cache, llm_cache_dir=LLM_CACHE)
                rows.append({"mutation": m["id"], "kind": m["kind"], "question": qid, "noop": noop,
                             "naive_stale": (not naive_ok) and not noop, "gated_hit": lookup.hit,
                             "gated_stale": lookup.hit and not correct(new_gold, new) and not noop,
                             "regenerated_correct": (not lookup.hit) and correct(new_gold, new),
                             "regen_cost_usd": new.cost_usd,
                             "other_misses": miss_other, "other_hits": hit_other})
            reg.close()
        print(f"  {m['id']} {m['kind']:<18} done  spent ${tracker.spent_usd:.3f}", flush=True)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["baseline", "tiered", "cached"], required=True)
    ap.add_argument("--limit", type=int, default=None, help="first N golden questions (smoke test)")
    args = ap.parse_args()
    st = Settings.from_env()
    tracker = Ledger(st.max_spend_usd)
    golden = load_jsonl(ROOT / "eval/golden.jsonl")[: args.limit]
    print(f"mode={args.mode} questions={len(golden)} cap=${st.max_spend_usd} already_spent=${tracker.spent_usd:.3f}")
    tracker.check()
    RUNS.mkdir(parents=True, exist_ok=True)
    result = {"label": "offline eval on a fixed synthetic corpus", "mode": args.mode,
              "workhorse": st.workhorse_model, "oracle": st.oracle_model, "n_questions": len(golden)}

    if args.mode in ("baseline", "tiered"):
        reg, retr = build()
        answers = run_questions(golden, retr, args.mode, st, tracker)
        texts = {c.chunk_id: c.text for c in reg.list_chunks()}
        result["summary"] = score(golden, answers, texts)
        result["rows"] = [{"id": g["id"], "correct": correct(g, a), "tier": a.tier, "reason": a.reason,
                           "cost_usd": a.cost_usd, "answer": a.answer, "cited": a.cited_ids} for g, a in zip(golden, answers)]
    else:
        warm_db = RUNS / "warm.sqlite"
        warm_db.unlink(missing_ok=True)
        reg, retr = build(warm_db)
        cache = AnswerCache(reg)
        answers = run_questions(golden, retr, "tiered", st, tracker, cache=cache)
        warm = {g["id"]: a for g, a in zip(golden, answers)}
        reg.close()
        muts = [m for m in load_jsonl(ROOT / "eval/mutations.jsonl")
                if all(q in warm for q in m["affects_questions"])]
        rows = replay_mutations(golden, muts, warm_db, warm, None, st, tracker)
        stale = [r for r in rows if not r["noop"]]
        n = len(stale) or 1
        others = sum(r["other_misses"] + r["other_hits"] for r in rows) or 1
        result["summary"] = {
            "mutations_replayed": len(muts), "affected_answers_scored": len(rows),
            "stale_answer_rate_naive_cache": round(sum(r["naive_stale"] for r in stale) / n, 4),
            "stale_answer_rate_gated_cache": round(sum(r["gated_stale"] for r in stale) / n, 4),
            "gated_cache_hit_on_changed_fact_rate": round(sum(r["gated_hit"] for r in stale) / n, 4),
            "regenerated_correct_rate": round(sum(r["regenerated_correct"] for r in stale) / n, 4),
            "needless_invalidation_rate": round(sum(r["other_misses"] for r in rows) / others, 4),
            "regen_cost_usd": round(sum(r["regen_cost_usd"] for r in rows), 5),
        }
        result["rows"] = rows

    result["spent_usd_cumulative"] = round(tracker.spent_usd, 4)
    out = ROOT / "results" / (f"{args.mode}.json" if args.limit is None else f"{args.mode}.smoke.json")
    out.write_text(json.dumps(result, indent=1))
    print(json.dumps(result["summary"], indent=1))
    print(f"wrote {out.relative_to(ROOT)}; cumulative spend ${tracker.spent_usd:.3f} of ${st.max_spend_usd}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
