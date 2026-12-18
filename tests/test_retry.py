import json
from types import SimpleNamespace as NS

from coherent_rag import pipeline
from coherent_rag.llm import CostTracker


class FakeRetriever:
    def __init__(self): self.ks = []
    def search(self, q, k=5):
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
    assert len(calls) == 2  # draft + oracle escalation, no retry
