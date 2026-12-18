"""Generate eval/golden.jsonl. Gold chunk ids are resolved from quoted evidence snippets, so
labels follow the corpus/chunker. Each snippet must match exactly one chunk, else we fail.

Run: python eval/build_golden.py
Tuple: (question, answer, [evidence snippets])  - no evidence + answer None => unanswerable.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from coherent_rag.ingest import ingest_directory  # noqa: E402
from coherent_rag.registry import Registry  # noqa: E402

SINGLE = [
 ("What is the maximum payload of the Kestrel K2?", "14.5 kg", ["| Maximum payload | 14.5 kg |"]),
 ("What payload and pick rate did the older Kestrel K1 have?", "9 kg payload and 410 picks per hour", ["K1, which had a payload of 9 kg and a pick rate of 410 picks per hour"]),
 ("When did Kestrel K1 units reach end of sale?", "30 June 2025", ["K1 units reached end of sale on 30 June 2025"]),
 ("How many cycles is the Kestrel suction cup set rated for before replacement?", "20,000 cycles", ["The suction cup set is rated for 20,000 cycles before replacement"]),
 ("How quickly does the hybrid gripper switch between suction and fingers?", "0.4 seconds", ["switches between suction and fingers in 0.4 seconds"]),
 ("At how many operating hours is the grease on Kestrel joints 4 to 6 replaced?", "6,000 hours", ["joints 4 to 6 at 6,000 hours"]),
 ("What torque is specified for the K2 base plate bolts?", "79 Nm (four M12 bolts)", ["four M12 bolts torqued to 79 Nm"]),
 ("What is the minimum weight of an item the Kestrel can pick?", "5 grams", ["Items must weigh at least 5 grams"]),
 ("What is the reach of the Kestrel K2?", "1,180 mm", ["| Reach | 1,180 mm |"]),
 ("Which ISO 13849-1 performance level is the Kestrel K2 certified to?", "Performance Level d (PL d)", ["certified to Performance Level d (PL d)"]),
 ("What is the Kestrel protective stop reaction time?", "85 ms", ["reaction time is 85 ms"]),
 ("What tool speed limit applies in collaborative mode when a person is within 1.5 m?", "250 mm/s", ["limited to 250 mm/s"]),
 ("What is the worst-case Kestrel stopping distance at full speed with a 14.5 kg payload?", "310 mm", ["worst-case stopping distance is 310 mm"]),
 ("How long is the safety course operators must complete before using the teach pendant?", "4 hours", ["4-hour safety course"]),
 ("How long are safety validation reports retained under the data retention policy?", "7 years", ["| Safety validation reports | 7 years |"]),
 ("What resolution is the Kestrel K2 wrist camera?", "2.3 megapixels", ["resolution of 2.3 megapixels"]),
 ("How long does hand-eye calibration take on firmware 2.x?", "About 25 minutes", ["On firmware 2.x the routine takes about 25 minutes"]),
 ("What ambient light range does the Kestrel vision system operate in?", "100 to 1,500 lux", ["between 100 and 1,500 lux"]),
 ("How many SKUs can the Kestrel controller catalogue hold?", "Up to 50,000", ["catalogue of up to 50,000 SKUs"]),
 ("What is the rated load of the Marten M1-HD?", "750 kg", ["| Rated load | 300 kg | 750 kg |"]),
 ("How long is the runtime of the Marten M1?", "9 hours", ["| Runtime | 9 hours | 11 hours |"]),
 ("How many robots per site does Fleet Server release 4.2 support?", "Up to 120", ["up to 120 robots per site in release 4.2"]),
 ("How much does the Marten M1 weigh?", "92 kg", ["weighs 92 kg"]),
 ("What is the minimum aisle width for the Marten M1-HD?", "1.8 m", ["for the M1-HD it is 1.8 m"]),
 ("What is the recommended action for error code NAV-118?", "Inspect for obstruction, then clear remotely (bumper contact)", ["| NAV-118 | Bumper contact | Inspect for obstruction, then clear remotely |"]),
 ("How long is the hardware warranty on Marten robots?", "24 months from delivery", ["warranty for Marten robots is 24 months from delivery"]),
 ("What covers Marten batteries under warranty?", "12 months or 800 charge cycles, whichever comes first", ["Batteries are covered for 12 months or 800 charge cycles"]),
 ("Below what localisation confidence does a Marten robot stop and ask the Fleet Server for help?", "Below 0.65", ["If localisation confidence falls under 0.65"]),
 ("At what distance does a Marten robot stop and wait for an obstacle?", "0.8 m", ["At 0.8 m it stops and waits"]),
 ("What is the maximum spacing of Marten ceiling markers?", "6 m", ["spaced no more than 6 m apart"]),
 ("After how many seconds are Marten traffic deadlocks detected?", "20 seconds", ["Deadlocks are detected after 20 seconds"]),
 ("What speed limit applies to Marten robots near charging stations?", "0.8 m/s", ["0.8 m/s near charging stations"]),
 ("What share of cells changing in a zone triggers a mandatory map re-validation run?", "More than 15%", ["A change of more than 15% of the cells in a zone"]),
 ("How much time does an elevator ride add to a Marten task?", "About 45 seconds", ["A lift ride adds about 45 seconds to a task"]),
 ("What charge current does the CS-2 charging station provide?", "50 A", ["| Charge current | 25 A | 50 A |"]),
 ("At what charge level do Marten robots always return to charge?", "20%", ["Robots always return to charge at 20%"]),
 ("At what contact resistance does a charging station raise a wear alert?", "Above 15 milliohms", ["resistance exceeds 15 milliohms"]),
 ("What is the pendant session timeout in firmware 2.8.1?", "15 minutes of inactivity", ["The pendant session timeout is 15 minutes of inactivity."]),
 ("What is the default pick-retry limit in firmware 3.0.0?", "4", ["The default pick-retry limit is 4."]),
 ("Which port does the local diagnostics UI use in firmware 2.9.0?", "8080", ["The default network port for the local diagnostics UI is 8080"]),
 ("Which firmware release dropped support for K1 hardware?", "3.0.0", ["Drops support for K1 hardware"]),
 ("Below what grip-quality score is a pick automatically retried?", "Below 55", ["grip-quality score below 55 are automatically retried"]),
 ("What legacy service on which port was disabled in firmware 2.9.3?", "Telnet on port 2323", ["port 2323"]),
 ("When does firmware 3.0.x reach end of support?", "30 September 2026", ["Firmware 3.0.x reaches end of support on 30 September 2026"]),
 ("How long does a firmware 3.x upgrade take?", "About 14 minutes", ["The upgrade takes about 14 minutes"]),
 ("At what share of rated cycles do firmware 3.2.0 predictive wear alerts fire for suction cups?", "85%", ["An alert is raised at 85% of rated cycles"]),
 ("What rate limit does Fleet API v1 apply?", "60 requests per minute per key", ["v1 allows 60 requests per minute per key"]),
 ("What rate limit does Fleet API v2 apply?", "600 requests per minute per client", ["v2 allows 600 requests per minute per client"]),
 ("How long do Fleet API v2 access tokens last?", "45 minutes", ["Access tokens expire after 45 minutes"]),
 ("Which header carries the API key in Fleet API v1?", "X-Halcyon-Key", ["sent in the `X-Halcyon-Key` header"]),
 ("What is the maximum page size in Fleet API v2?", "250", ["maximum of 250 with the `limit` parameter"]),
 ("What is the default task priority in Fleet API v1?", "3", ["The v1 default priority is 3"]),
 ("What is the default task priority in Fleet API v2?", "5 (range 1 to 10)", ["Priority ranges from 1 to 10"]),
 ("How long are Idempotency-Key values remembered?", "24 hours", ["Keys are remembered for 24 hours"]),
 ("How many times is a failed webhook delivery retried?", "Up to 6 times", ["retried up to 6 times"]),
 ("What is the maximum number of webhook endpoints per account?", "10", ["up to 10 webhook endpoints"]),
 ("What does error code SRV-503 mean?", "Task queue saturated: more than 5,000 tasks pending for one site", ["SRV-503 means the task queue is saturated"]),
 ("How many days of annual leave do full-time employees get?", "24 days plus public holidays", ["receive 24 days of paid annual leave"]),
 ("How many unused leave days can be carried over, and by when must they be used?", "Up to 5 days, by 31 March", ["Up to 5 unused days may be carried"]),
 ("How much paid parental leave do primary caregivers get?", "20 weeks", ["Primary caregivers receive 20 weeks"]),
 ("What is the nightly hotel limit for international travel?", "190 EUR", ["| Hotel (per night, international) | 190 EUR |"]),
 ("What is the mileage reimbursement rate?", "0.30 EUR per kilometre", ["reimbursed at 0.30 EUR per kilometre"]),
 ("What is the one-time home office equipment allowance?", "400 EUR", ["one-time allowance of 400 EUR"]),
 ("How many working days per year may an employee work from another country?", "Up to 20", ["up to 20 working days per calendar year"]),
 ("How long is the standard probation period?", "6 months", ["The standard probation period is 6 months"]),
 ("What is the annual learning budget?", "1,200 EUR", ["learning budget of 1,200 EUR per year"]),
 ("What are the core working hours?", "10:00 to 15:00 local time", ["Core hours are 10:00 to 15:00"]),
 ("Who is Halcyon's CEO?", "Marta Veskioja", ["The CEO is Marta Veskioja"]),
 ("How large was the Series A round?", "18 million EUR", ["Series A round of 18 million EUR"]),
 ("How many employees work in the Tallinn office?", "118", ["Tallinn office houses engineering and management and has 118 employees"]),
 ("What is the minimum password length?", "14 characters", ["Passwords must be at least 14 characters"]),
 ("Within how long must a suspected security incident be reported?", "4 hours of discovery", ["within 4 hours of discovery"]),
 ("How quickly must critical vulnerabilities be patched?", "7 days", ["Critical vulnerabilities must be patched within 7 days"]),
 ("How long is raw robot telemetry retained?", "90 days", ["| Robot telemetry (raw) | 90 days |"]),
 ("How often are production databases backed up and how long are backups kept?", "Every 6 hours; kept 35 days", ["backed up every 6 hours"]),
 ("How many approvals does a change to main need?", "At least 2, one from a code owner", ["at least 2 approvals"]),
 ("What branch coverage is required for safety-critical code?", "95%", ["Safety-critical code needs 95% branch coverage"]),
 ("What is the response target for a SEV1 incident?", "15 minutes", ["| SEV1 | Customer site fully stopped | 15 minutes |"]),
 ("How much is the weekly on-call allowance?", "350 EUR", ["allowance of 350 EUR per week served"]),
 ("What error rate over what period triggers a Fleet Server rollback?", "More than 2% over 10 minutes", ["error rate exceeds 2% over 10 minutes"]),
 ("When are the Fleet Server maintenance windows?", "Tuesdays and Thursdays 01:00 to 03:00 local site time", ["Maintenance windows are Tuesdays and Thursdays"]),
 ("What is the first-response target for critical issues on the Premier Plus plan?", "20 minutes", ["| Premier Plus | 20 minutes |"]),
 ("What service credit applies if a critical first-response target is missed?", "5% of the monthly support fee per incident, capped at 25% per month", ["service credit of 5% of the monthly support fee"]),
 ("What task success rate must a site reach in the 72-hour acceptance trial?", "At least 95%", ["at least 95% task success over a 72-hour production trial"]),
 ("How many Marten robots does one charging station need to be provided per, at commissioning?", "One station per 6 robots", ["one station is required per 6 robots"]),
 ("What is the standard supplier payment term?", "45 days from invoice", ["standard payment term is 45 days from invoice"]),
 ("What share of employees may be rated Exceeds in a review cycle?", "No more than 15%", ["No more than 15% of employees may be rated Exceeds"]),
 ("How recyclable is the Marten M1 by mass?", "87%", ["Marten M1 is 87% recyclable by mass"]),
]

MULTI = [
 ("Until when is the Kestrel K1 supported, and which firmware line do K1 arms stay on?", "Until 31 December 2027; firmware 2.9.x", ["end of support on 31 December 2027", "K1 stays on firmware 2.9.x"]),
 ("What is the default pick-retry limit in firmware 3.x, and what did 2.8.1 raise it from and to?", "4 in 3.x; 2.8.1 raised it from 2 to 3", ["The default pick-retry limit is 4.", "Raised the default pick-retry limit from 2 to 3"]),
 ("When a Marten robot drops to 15% charge, which webhook event fires and which payload field carries the level?", "robot.low_battery; charge_percent", ["emits the robot.low_battery webhook event", "`charge_percent`"]),
 ("What paging severity does ARM-402 map to, and what is that severity's response target?", "SEV2; 1 hour", ["any ARM-4xx code, are treated as SEV2", "| SEV2 | Degraded fleet, workaround exists | 1 hour |"]),
 ("How many Fleet Server nodes and minimum charging stations does a 120-robot Marten site need?", "4 nodes plus 1 spare; 20 charging stations (1 per 6 robots)", ["at least 4 nodes plus 1 spare", "one station is required per 6 robots"]),
 ("After upgrading to firmware 3.x, which port must firewalls allow and is TLS required?", "Port 8443; yes, TLS required", ["now requires TLS", "firewall rules need updating from port 8080 to 8443"]),
 ("Which Kestrel error code is raised when the brake test fails, and how long does that test take?", "ARM-402; 12 seconds", ["| ARM-402 | Joint brake test failed at power-up", "A brake test takes 12 seconds"]),
 ("Which API version supports webhooks, and when does the other version stop working?", "v2 only; v1 is switched off on 31 March 2026", ["Webhooks are available on API v2 only", "will be switched off on 31 March 2026"]),
]

UNANSWERABLE = [
 "What is the rated payload of the Kestrel K3?",
 "How much does a Kestrel K2 cost?",
 "What is on Halcyon's product roadmap for 2027?",
 "What is the CEO's annual salary?",
 "What is the rated load of the Marten M2?",
 "What is the rate limit for Fleet API v3?",
 "What is the ingress protection rating of the Kestrel K1?",
 "How many days of paternity leave does Dutch law give Rotterdam employees?",
 "How many people does Halcyon employ in 2026?",
 "When is firmware 4.0 for the Kestrel released?",
 "What is Halcyon's total revenue in EUR for 2025?",
 "What is the maximum backoff delay for webhook retries?",
]


def main() -> None:
    with Registry(":memory:") as reg:
        ingest_directory(reg, ROOT / "data" / "corpus")
        chunks = reg.list_chunks()

    def resolve(snippet: str) -> str:
        hits = [c.chunk_id for c in chunks if snippet in c.text]
        assert len(hits) == 1, f"{len(hits)} chunks match {snippet!r}: {hits}"
        return hits[0]

    rows = []
    for kind, items in (("single", SINGLE), ("multi", MULTI)):
        for q, a, ev in items:
            rows.append(dict(question=q, answer=a, gold_chunk_ids=sorted({resolve(e) for e in ev}),
                             unanswerable=False, kind=kind))
    for q in UNANSWERABLE:
        rows.append(dict(question=q, answer=None, gold_chunk_ids=[], unanswerable=True, kind="unanswerable"))
    for i, r in enumerate(rows, 1):
        r["id"] = f"q{i:03d}"
    out = ROOT / "eval" / "golden.jsonl"
    out.write_text("".join(json.dumps({"id": r.pop("id"), **r}) + "\n" for r in rows))
    multi_ok = all(len(r["gold_chunk_ids"]) == 2 for r in rows if r["kind"] == "multi")
    print(f"wrote {len(rows)} questions ({len(SINGLE)} single, {len(MULTI)} multi, "
          f"{len(UNANSWERABLE)} unanswerable); multi-chunk all span 2 chunks: {multi_ok}")


if __name__ == "__main__":
    main()
