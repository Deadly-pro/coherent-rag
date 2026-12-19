import json
from types import SimpleNamespace as NS

import pytest

from coherent_rag import pipeline
from coherent_rag.access import AuditLog, Budget, BudgetExceeded, Principal, apply_acl
from coherent_rag.cache import AnswerCache
from coherent_rag.ingest import ingest_directory
from coherent_rag.llm import CostTracker
from coherent_rag.registry import Registry
from coherent_rag.retrieve import HybridRetriever

PUB, OPS = Principal("pat", frozenset()), Principal("ops1", frozenset({"ops"}))


def make(tmp_acl=None):
    reg = Registry(":memory:")
    reg.upsert_chunk("secret.md::c0000", "secret.md", "The launch code is ZULU-42 and the launch code is stored in the vault.")
    reg.upsert_chunk("open.md::c0000", "open.md", "The launch window opens at noon each Tuesday for visitors.")
    for i in range(10):
        reg.upsert_chunk(f"f{i}.md::c0000", f"f{i}.md", f"Unrelated filler text number {i} about weather and gardens.")
        reg.set_acl(f"f{i}.md", ["public"])
    reg.set_acl("secret.md", ["ops"])
    reg.set_acl("open.md", ["public"])
    r = HybridRetriever(reg); r.build_index()
    return reg, r


def test_restricted_best_match_is_never_returned_and_k_is_still_filled():
    reg, r = make()
    q = "what is the launch code"
    assert r.search(q, k=1)[0].chunk_id == "secret.md::c0000"            # unfiltered: the secret is the best match
    got = r.search(q, k=5, principal=PUB)
    assert len(got) == 5 and all(c.chunk_id != "secret.md::c0000" for c in got)  # filtered BEFORE the cut
    assert r.search(q, k=1, principal=OPS)[0].chunk_id == "secret.md::c0000"


def test_doc_without_acl_is_hidden_and_revocation_needs_no_rebuild():
    reg, r = make()
    reg.upsert_chunk("new.md::c0000", "new.md", "Brand new launch code appendix.")
    r2 = HybridRetriever(reg); r2.build_index()
    assert all(c.chunk_id != "new.md::c0000" for c in r2.search("launch code appendix", k=12, principal=OPS))  # no ACL rows -> hidden
    reg.set_acl("secret.md", [])  # revoke ops access; same index object
    assert all(c.chunk_id != "secret.md::c0000" for c in r.search("launch code", k=12, principal=OPS))


def test_apply_acl_first_match_wins_and_reports_unmatched():
    reg = Registry(":memory:")
    for d in ("a_x.md", "a_y.md", "b.md"):
        reg.upsert_chunk(f"{d}::c0000", d, "text")
    out = apply_acl(reg, {"a_x*": ["ops"], "a_*": ["dev"]})
    assert out == {"docs": 3, "unmatched_hidden": 1}
    assert reg.visible_doc_ids({"ops"}) == {"a_x.md"} and reg.visible_doc_ids({"dev"}) == {"a_y.md"}


def _answering(monkeypatch, calls):
    def gen(model, msgs, **kw):
        calls.append(msgs[-1]["content"])
        return NS(text=json.dumps({"answer": "ZULU-42" if "ZULU-42" in msgs[-1]["content"] else "noon",
                                   "cited_chunk_ids": ["secret.md::c0000" if "ZULU-42" in msgs[-1]["content"] else "open.md::c0000"],
                                   "confidence": 0.9, "answerable": True}), cost_usd=0.001, latency_s=0.0)
    monkeypatch.setattr(pipeline, "generate", gen)


def test_cache_never_leaks_across_visibility_but_shares_within_it(monkeypatch):
    reg, r = make(); calls = []; _answering(monkeypatch, calls); cache = AnswerCache(reg)
    ask = lambda who: pipeline.answer_question("what is the launch code", r, mode="tiered", workhorse="w", oracle="o",
                                               tracker=CostTracker(1.0), cache=cache, principal=who, guard=False)
    a_ops = ask(OPS)
    assert "ZULU-42" in a_ops.answer
    a_pub = ask(PUB)                                     # different visible set -> different key -> miss, answered from public context only
    assert not a_pub.cache_hit and "ZULU-42" not in a_pub.answer
    assert ask(OPS).cache_hit                            # same visibility -> hit
    assert ask(Principal("pat2", frozenset())).cache_hit # identical visible set, different user -> shared hit is safe


def test_retried_answers_do_not_hit_the_cache_under_the_top5_key(monkeypatch):
    # Regression: the key used to be the first top-5 hashes even when the answer came from the retry's top-12 context.
    reg, r = make(); seq = []
    def gen(model, msgs, **kw):
        seq.append(1)
        ans = {"answer": "no", "answerable": False, "cited_chunk_ids": [], "confidence": 0.0} if len(seq) == 1 else \
              {"answer": "noon", "answerable": True, "cited_chunk_ids": ["open.md::c0000"], "confidence": 0.9}
        return NS(text=json.dumps(ans), cost_usd=0.0, latency_s=0.0)
    monkeypatch.setattr(pipeline, "generate", gen)
    cache = AnswerCache(reg)
    kw = dict(mode="tiered", workhorse="w", oracle="o", tracker=CostTracker(1.0), cache=cache, retry_k=12, guard=False, principal=OPS)
    first = pipeline.answer_question("launch window noon", r, **kw)
    assert not first.cache_hit and len(seq) == 2         # abstained, retried
    again = pipeline.answer_question("launch window noon", r, **kw)
    assert not again.cache_hit                           # must NOT be served from the top-5 key


def test_budget_blocks_spend_and_escalation_allowance_keeps_draft(monkeypatch):
    reg, r = make(); calls = []; _answering(monkeypatch, calls)
    b = Budget(max_usd=0.0015)
    kw = dict(mode="tiered", workhorse="w", oracle="o", tracker=CostTracker(1.0), guard=False, principal=OPS, budget=b)
    pipeline.answer_question("launch window noon", r, **kw); pipeline.answer_question("launch window noon again", r, **kw)
    with pytest.raises(BudgetExceeded):
        pipeline.answer_question("launch window noon third", r, **kw)
    # low-confidence draft would escalate, but the escalation allowance is 0 -> keep the draft
    monkeypatch.setattr(pipeline, "generate", lambda *a, **k: NS(text=json.dumps({"answer": "x", "answerable": True, "cited_chunk_ids": [], "confidence": 0.1}), cost_usd=0.0, latency_s=0.0))
    out = pipeline.answer_question("q", r, **{**kw, "budget": Budget(max_usd=1.0, max_escalations=0)})
    assert out.reason == "escalation_budget_exhausted" and out.tier == "L2_workhorse"


def test_audit_log_has_query_hash_not_text(monkeypatch, tmp_path):
    reg, r = make(); calls = []; _answering(monkeypatch, calls)
    log = AuditLog(tmp_path / "audit.jsonl")
    pipeline.answer_question("what is the launch code", r, mode="tiered", workhorse="w", oracle="o", tracker=CostTracker(1.0),
                             principal=OPS, audit=log, guard=False)
    line = (tmp_path / "audit.jsonl").read_text()
    rec = json.loads(line)
    assert rec["user"] == "ops1" and len(rec["q_sha256"]) == 64 and "launch code" not in line.replace("secret.md", "")


def test_ingest_skips_symlink_outside_root_and_huge_files(tmp_path):
    root, outside = tmp_path / "root", tmp_path / "out"
    root.mkdir(); outside.mkdir()
    (root / "ok.md").write_text("fine doc")
    (outside / "private.md").write_text("private doc")
    (root / "link.md").symlink_to(outside / "private.md")
    (root / "huge.md").write_text("x" * 2_000_001)
    st = ingest_directory(Registry(":memory:"), root)
    assert st.documents == 1 and st.skipped_files == 2


def test_filter_happens_before_the_candidate_cut():
    # 25 restricted chunks outrank every public one, more than the 20-candidate pool: filtering AFTER the cut would return nothing.
    reg = Registry(":memory:")
    for i in range(25):
        reg.upsert_chunk(f"sec{i}.md::c0000", f"sec{i}.md", f"launch code launch code vault number {i}")
        reg.set_acl(f"sec{i}.md", ["ops"])
    for i in range(8):
        reg.upsert_chunk(f"pub{i}.md::c0000", f"pub{i}.md", f"visitors garden weather note {i}")
        reg.set_acl(f"pub{i}.md", ["public"])
    r = HybridRetriever(reg); r.build_index()
    got = r.search("launch code", k=5, principal=PUB)
    assert len(got) == 5 and all(c.chunk_id.startswith("pub") for c in got)
