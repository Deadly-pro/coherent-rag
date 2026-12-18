"""Generate eval/mutations.jsonl from snippet replacements. Each mutation is independent:
apply it to the *baseline* corpus, never cumulatively.

Per mutation we re-chunk the edited document and record every chunk whose text changed
(`changed_chunk_ids`), so chunk-boundary shifts are measured, not assumed. `affects_questions`
are golden questions whose correct answer changes (or stays, for no-op kinds).

Kinds: value_change | make_unanswerable | noop_rephrase | boundary_shift | control_uncited
Run after build_golden.py: python eval/build_mutations.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from coherent_rag.ingest import chunk_id_for, chunk_text, ingest_directory  # noqa: E402
from coherent_rag.registry import Registry  # noqa: E402

Q = {  # short names -> golden question text
 "reach": "What is the reach of the Kestrel K2?",
 "grip": "How quickly does the hybrid gripper switch between suction and fingers?",
 "stop": "What is the Kestrel protective stop reaction time?",
 "collab": "What tool speed limit applies in collaborative mode when a person is within 1.5 m?",
 "brake": "Which Kestrel error code is raised when the brake test fails, and how long does that test take?",
 "loc": "Below what localisation confidence does a Marten robot stop and ask the Fleet Server for help?",
 "dead": "After how many seconds are Marten traffic deadlocks detected?",
 "lift": "How much time does an elevator ride add to a Marten task?",
 "retry3": "What is the default pick-retry limit in firmware 3.0.0?",
 "retrym": "What is the default pick-retry limit in firmware 3.x, and what did 2.8.1 raise it from and to?",
 "token": "How long do Fleet API v2 access tokens last?",
 "v1rate": "What rate limit does Fleet API v1 apply?",
 "leave": "How many days of annual leave do full-time employees get?",
 "pw": "What is the minimum password length?",
 "tele": "How long is raw robot telemetry retained?",
 "ceo": "Who is Halcyon's CEO?",
 "accept": "What task success rate must a site reach in the 72-hour acceptance trial?",
 "credit": "What service credit applies if a critical first-response target is missed?",
 "sev2": "What paging severity does ARM-402 map to, and what is that severity's response target?",
 "nodes": "How many Fleet Server nodes and minimum charging stations does a 120-robot Marten site need?",
 "weight": "What is the minimum weight of an item the Kestrel can pick?",
 "v1prio": "What is the default task priority in Fleet API v1?",
 "warr": "How long is the hardware warranty on Marten robots?",
 "marker": "What is the maximum spacing of Marten ceiling markers?",
}
# (kind, old snippet, new snippet, [affected question keys], new answer or None)
M = [
 ("value_change", "| Reach | 1,180 mm |", "| Reach | 1,250 mm |", ["reach"], "1,250 mm"),
 ("value_change", "switches between suction and fingers in 0.4 seconds", "switches between suction and fingers in 0.3 seconds", ["grip"], "0.3 seconds"),
 ("value_change", "reaction time is 85 ms", "reaction time is 70 ms", ["stop"], "70 ms"),
 ("value_change", "limited to 250 mm/s", "limited to 300 mm/s", ["collab"], "300 mm/s"),
 ("value_change", "A brake test takes 12 seconds", "A brake test takes 20 seconds", ["brake"], "ARM-402; 20 seconds"),
 ("value_change", "If localisation confidence falls under 0.65", "If localisation confidence falls under 0.70", ["loc"], "Below 0.70"),
 ("value_change", "Deadlocks are detected after 20 seconds", "Deadlocks are detected after 30 seconds", ["dead"], "30 seconds"),
 ("value_change", "A lift ride adds about 45 seconds to a task", "A lift ride adds about 60 seconds to a task", ["lift"], "About 60 seconds"),
 ("value_change", "The default pick-retry limit is 4.", "The default pick-retry limit is 5.", ["retry3", "retrym"], {"retry3": "5", "retrym": "5 in 3.x; 2.8.1 raised it from 2 to 3"}),
 ("value_change", "Access tokens expire after 45 minutes", "Access tokens expire after 60 minutes", ["token"], "60 minutes"),
 ("value_change", "v1 allows 60 requests per minute per key", "v1 allows 30 requests per minute per key", ["v1rate"], "30 requests per minute per key"),
 ("value_change", "receive 24 days of paid annual leave", "receive 25 days of paid annual leave", ["leave"], "25 days plus public holidays"),
 ("value_change", "Passwords must be at least 14 characters", "Passwords must be at least 16 characters", ["pw"], "16 characters"),
 ("value_change", "| Robot telemetry (raw) | 90 days |", "| Robot telemetry (raw) | 60 days |", ["tele"], "60 days"),
 ("value_change", "The CEO is Marta Veskioja", "The CEO is Jonas Partel", ["ceo"], "Jonas Partel"),
 ("value_change", "at least 95% task success", "at least 97% task success", ["accept"], "At least 97%"),
 ("value_change", "service credit of 5% of the monthly support fee", "service credit of 10% of the monthly support fee", ["credit"], "10% of the monthly support fee per incident, capped at 25% per month"),
 ("value_change", "| SEV2 | Degraded fleet, workaround exists | 1 hour |", "| SEV2 | Degraded fleet, workaround exists | 2 hours |", ["sev2"], "SEV2; 2 hours"),
 ("value_change", "Each Fleet Server node handles about 30 robots. A site of 120 robots therefore needs at least 4 nodes plus 1 spare.",
                  "Each Fleet Server node handles about 24 robots. A site of 120 robots therefore needs at least 5 nodes plus 1 spare.", ["nodes"], "5 nodes plus 1 spare; 20 charging stations (1 per 6 robots)"),
 ("make_unanswerable", "Items must weigh at least 5 grams. ", "", ["weight"], None),
 ("make_unanswerable", "The v1 default priority is 3. ", "", ["v1prio"], None),
 ("noop_rephrase", "Passwords must be at least 14 characters.", "Passwords need to be at least 14 characters long.", ["pw"], "14 characters"),
 ("noop_rephrase", "The standard hardware warranty for Marten robots is 24 months from delivery.", "Marten robots carry a standard hardware warranty of 24 months from delivery.", ["warr"], "24 months from delivery"),
 ("boundary_shift", "spaced no more than 6 m apart", "spaced no more than 6 m apart (measured centre to centre along the aisle axis, as shown on the commissioning drawing for the site, and verified during the survey step by the commissioning lead)", ["marker"], "6 m"),
 ("control_uncited", "Moving house grants 1 day per calendar year", "Moving house grants 2 days per calendar year", [], None),
 ("control_uncited", "The draft is due within 5 working days", "The draft is due within 10 working days", [], None),
 ("control_uncited", "An annual sustainability report is published in April", "An annual sustainability report is published in June", [], None),
]


def main() -> None:
    golden = [json.loads(line) for line in (ROOT / "eval/golden.jsonl").read_text().splitlines()]
    qid = {g["question"]: g["id"] for g in golden}
    cited = {c for g in golden for c in g["gold_chunk_ids"]}
    corpus = ROOT / "data/corpus"
    with Registry(":memory:") as reg:
        ingest_directory(reg, corpus)
        chunks = reg.list_chunks()

    rows = []
    for i, (kind, old, new, keys, ans) in enumerate(M, 1):
        hits = [c for c in chunks if old in c.text]
        assert len(hits) == 1, f"{len(hits)} chunks match {old!r}"
        c = hits[0]
        doc = (corpus / c.doc_id).read_text()
        assert doc.count(old) == 1, f"snippet not unique in doc: {old!r}"
        before, after = chunk_text(doc), chunk_text(doc.replace(old, new))
        changed = [chunk_id_for(c.doc_id, j) for j in range(max(len(before), len(after)))
                   if (before[j] if j < len(before) else None) != (after[j] if j < len(after) else None)]
        idx = int(c.chunk_id.rsplit("::c", 1)[1])
        affects = [qid[Q[k]] for k in keys]
        if isinstance(ans, dict):  # per-question expected answers
            ans = {qid[Q[k]]: v for k, v in ans.items()}
        gold_changed = {g["id"] for g in golden if set(g["gold_chunk_ids"]) & set(changed)}
        if kind == "control_uncited":
            assert c.chunk_id not in cited, f"{c.chunk_id} is cited by a golden question"
        rows.append(dict(
            id=f"m{i:03d}", kind=kind, doc_id=c.doc_id, chunk_id=c.chunk_id,
            old_snippet=old, new_snippet=new,
            new_text=after[idx] if idx < len(after) else "",
            changed_chunk_ids=changed, affects_questions=affects,
            collateral_questions=sorted(gold_changed - set(affects)),
            expected_new_answer=ans,
        ))
    (ROOT / "eval/mutations.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    kinds = {}
    for r in rows:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    shifted = [r["id"] for r in rows if len(r["changed_chunk_ids"]) > 1]
    print(f"wrote {len(rows)} mutations {kinds}")
    print("collateral (same-chunk, answer-unchanged) questions per mutation:",
          {r["id"]: len(r["collateral_questions"]) for r in rows if r["collateral_questions"]})
    print("multi-chunk shifts:", shifted or "none")


if __name__ == "__main__":
    main()
