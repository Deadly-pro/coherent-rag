"""Answer one question: retrieve -> (cache) -> workhorse draft -> router -> maybe oracle."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from .access import AuditLog, Budget, Principal
from .cache import AnswerCache
from .llm import CostTracker, generate
from .metrics import citation_supported
from .retrieve import HybridRetriever, RetrievedChunk
from .router import Router, Tier

DEFAULT_RETRY_K = 12  # recommended retry_k; measured offline (docs/retrieval-diagnosis.md, retry_k.py), kept opt-in so older experiment scripts replay unchanged


SYSTEM = (
    "You answer questions using ONLY the context chunks provided. Each chunk is labelled with "
    "its id in square brackets. If the context does not contain the answer, set answerable to "
    "false and do not guess. Reply with ONE JSON object and nothing else:\n"
    '{"answer": "<short answer>", "cited_chunk_ids": ["<id>", ...], '
    '"confidence": <0.0-1.0>, "answerable": <true|false>}'
)


@dataclass
class Answer:
    question: str
    answer: str
    abstained: bool
    cited_ids: list[str]
    tier: str
    reason: str
    cost_usd: float  # money this answer cost (0 on a cache hit)
    latency_s: float
    cache_hit: bool = False
    context_ids: list[str] = field(default_factory=list)
    draft: dict | None = None  # the workhorse draft, kept for escalation-precision scoring


def parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        d = {}
    ok = isinstance(d.get("answer"), str)
    return {
        "answer": d["answer"] if ok else text.strip(),
        "cited": [str(c) for c in d.get("cited_chunk_ids", []) if isinstance(c, str)] if ok else [],
        "confidence": float(d["confidence"]) if ok and isinstance(d.get("confidence"), (int, float)) else 0.0,
        "answerable": bool(d.get("answerable", True)) if ok else True,
        "parsed": ok,
    }


def _messages(question: str, ctx: list[RetrievedChunk]) -> list[dict[str, str]]:
    body = "\n\n".join(f"[{c.chunk_id}]\n{c.text}" for c in ctx)
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Context:\n{body}\n\nQuestion: {question}"}]


def answer_question(
    question: str,
    retriever: HybridRetriever,
    *,
    mode: str,
    workhorse: str,
    oracle: str,
    tracker: CostTracker,
    router: Router | None = None,
    cache: AnswerCache | None = None,
    llm_cache_dir: str | None = None,
    k: int = 5,
    retry_k: int | None = None,
    guard: bool = True,
    principal: Principal | None = None,
    budget: Budget | None = None,
    audit: AuditLog | None = None,
) -> Answer:
    """mode: 'baseline' (oracle only) or 'tiered' (workhorse, escalate via router).
    retry_k (tiered mode only): if the workhorse draft abstains, retrieve retry_k chunks and ask again (retrieval retry, see docs/failure-analysis.md H2).
    principal: only documents this principal may see are retrieved (None = trusted batch path, no filtering). Applies to the first search AND the retry.
    budget: per-principal spend check before every model call (raises BudgetExceeded); an exhausted escalation allowance keeps the cheap draft.
    audit: append one JSON line per call (query hash, chunk ids, tier, cache hit, cost)."""
    t0 = time.time()
    ctx = retriever.search(question, k=k, principal=principal)
    ret_t = time.time() - t0
    lat = 0.0  # LLM latency only (a disk-cached call still reports its original latency)
    hashes = {c.chunk_id: c.content_hash for c in ctx}
    ids = [c.chunk_id for c in ctx]
    if cache is not None:
        hit = cache.lookup(question, hashes)
        if hit.hit:
            d = json.loads(hit.answer)
            if audit:
                audit.log(principal=principal, question=question, chunk_ids=ids, tier=d["tier"], reason="cache_hit", cache_hit=True, cost_usd=0.0)
            return Answer(question, d["answer"], d["abstained"], d["cited"], d["tier"], "cache_hit",
                          0.0, ret_t, True, ids, None)

    msgs = _messages(question, ctx)
    cost, draft, tier, reason = 0.0, None, Tier.ORACLE.value, "baseline"
    texts = {c.chunk_id: c.text for c in ctx}
    if mode == "tiered":
        if budget:
            budget.check()
        r = generate(workhorse, msgs, tracker=tracker, cache_dir=llm_cache_dir)
        cost += r.cost_usd
        lat += r.latency_s
        if budget:
            budget.spent_usd += r.cost_usd
        p = parse(r.text)
        if retry_k and retry_k > k and not p["answerable"]:  # retry the cheap model with more context before routing
            if budget:
                budget.check()
            ctx = retriever.search(question, k=retry_k, principal=principal)
            msgs, texts = _messages(question, ctx), {c.chunk_id: c.text for c in ctx}
            r = generate(workhorse, msgs, tracker=tracker, cache_dir=llm_cache_dir)
            cost += r.cost_usd
            lat += r.latency_s
            if budget:
                budget.spent_usd += r.cost_usd
            p = parse(r.text)
        supported = citation_supported(p["answer"], [texts[c] for c in p["cited"] if c in texts])
        draft = {**p, "supported": supported, "cost": r.cost_usd, "latency_s": r.latency_s}
        decision = (router or Router()).decide(
            question=question, retrieved=ctx, draft_answer=p["answer"] if p["parsed"] else None,
            confidence=p["confidence"], citation_ok=supported or not p["answerable"],
            flagged_unanswerable=not p["answerable"])
        tier, reason = decision.tier.value, decision.reason
        if tier == Tier.ORACLE.value and budget and not budget.can_escalate():
            tier, reason = Tier.WORKHORSE.value, "escalation_budget_exhausted"
        final, model = p, workhorse
    if mode == "baseline" or tier == Tier.ORACLE.value:
        if budget:
            budget.check()
            budget.escalations += 1
        r = generate(oracle, msgs, tracker=tracker, cache_dir=llm_cache_dir)
        cost += r.cost_usd
        lat += r.latency_s
        if budget:
            budget.spent_usd += r.cost_usd
        final, model = parse(r.text), oracle
        if guard and draft and draft["answerable"] and draft["supported"]:
            # Accept guard: never let escalation replace a supported draft with an abstention or an unsupported answer.
            o_sup = citation_supported(final["answer"], [texts[c] for c in final["cited"] if c in texts])
            if not final["answerable"] or not o_sup:
                final, model, tier, reason = draft, workhorse, Tier.WORKHORSE.value, reason + "+kept_draft"
    out = Answer(question, final["answer"], not final["answerable"], final["cited"], tier, reason,
                 cost, ret_t + lat, False, ids, draft)
    if audit:
        audit.log(principal=principal, question=question, chunk_ids=[c.chunk_id for c in ctx], tier=tier, reason=reason, cache_hit=False, cost_usd=cost)
    if cache is not None:
        # The key must describe the context the answer was ACTUALLY built from. After a retry that is the retry context, not the first top-k:
        # otherwise an edit to a retried-in chunk would not invalidate the answer, and a user who cannot see that chunk could be served it.
        hashes = {c.chunk_id: c.content_hash for c in ctx}
        cache.store(question, hashes, json.dumps({"answer": out.answer, "abstained": out.abstained,
                    "cited": out.cited_ids, "tier": tier}), model, cost)
    return out
