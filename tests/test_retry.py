import json
from types import SimpleNamespace as NS

from coherent_rag import pipeline
from coherent_rag.llm import CostTracker


class FakeRetriever:
    def __init__(self): self.ks = []
    def search(self, q, k=5, principal=None):
        self.ks.append(k)
        return [NS(chunk_id=f"c{i}", text=f"t{i}", content_hash=f"h{i}") for i in range(k)]


def test_abstain_triggers_one_retry_with_more_chunks(monkeypatch):
    seen = []
    def fake_generate(model, msgs, **kw):
        seen.append(msgs[-1]["content"].count("[c"))
        first = {"answer": "no", "answerable": False, "cited_chunk_ids": [], "confidence": 0.0}
        later = {"answer": "t0", "answerable": True, "cited_chunk_ids": ["c0"], "confidence": 0.9}
        ans = first if len(seen) == 1 else later
        return NS(text=json.dumps(ans), cost_usd=0.0, latency_s=0.0)
    monkeypatch.setattr(pipeline, "generate", fake_generate)
    r = FakeRetriever()
    out = pipeline.answer_question("q", r, mode="tiered", workhorse="w", oracle="o", tracker=CostTracker(1.0), retry_k=12)
    assert r.ks == [5, 12] and seen == [5, 12] and out.answer == "t0"


def test_no_retry_by_default(monkeypatch):
    calls = []
    monkeypatch.setattr(pipeline, "generate", lambda *a, **k: calls.append(1) or NS(
        text=json.dumps({"answer": "no", "answerable": False, "cited_chunk_ids": [], "confidence": 0.0}), cost_usd=0.0, latency_s=0.0))
    pipeline.answer_question("q", FakeRetriever(), mode="tiered", workhorse="w", oracle="o", tracker=CostTracker(1.0))
    assert len(calls) == 1  # abstention accepted: no retry, no escalation


def test_abstention_is_accepted_not_escalated_by_default():
    from coherent_rag.router import Router, Tier
    d = Router().decide(question="q", retrieved=[], draft_answer="no", confidence=0.0, citation_ok=True, flagged_unanswerable=True)
    assert d.tier == Tier.WORKHORSE and d.reason == "abstain_accepted"


def _run(monkeypatch, guard, oracle_json):
    draft = {"answer": "t0", "answerable": True, "cited_chunk_ids": ["c0"], "confidence": 0.3}  # low confidence -> escalate
    seq = [draft, oracle_json]
    monkeypatch.setattr(pipeline, "generate", lambda *a, **k: NS(text=json.dumps(seq.pop(0)), cost_usd=0.0, latency_s=0.0))
    return pipeline.answer_question("q", FakeRetriever(), mode="tiered", workhorse="w", oracle="o", tracker=CostTracker(1.0), guard=guard)


def test_guard_keeps_supported_draft_when_oracle_abstains(monkeypatch):
    abst = {"answer": "", "answerable": False, "cited_chunk_ids": [], "confidence": 0.0}
    assert _run(monkeypatch, True, abst).answer == "t0"
    assert _run(monkeypatch, False, abst).abstained


def test_guard_allows_supported_oracle_answer(monkeypatch):
    better = {"answer": "t1", "answerable": True, "cited_chunk_ids": ["c1"], "confidence": 0.9}
    assert _run(monkeypatch, True, better).answer == "t1"
