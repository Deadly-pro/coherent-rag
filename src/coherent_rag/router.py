"""Tier router: cheap workhorse first, frontier oracle only on escalation.

Build order step 4. Escalation signals:
  - low retrieval score margin between top-2 candidates
  - low self-reported confidence from the cheap draft
  - failed citation check (draft cites a chunk that does not support the claim)
  - query flagged unanswerable or sources conflicting
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .retrieve import RetrievedChunk


class Tier(str, Enum):
    WORKHORSE = "L2_workhorse"
    ORACLE = "L3_oracle"


@dataclass(frozen=True)
class TierDecision:
    tier: Tier
    reason: str


@dataclass(frozen=True)
class RouterConfig:
    # relative gap (s1-s2)/s1 between top-2 fused scores; 0 = signal off. RRF scores are
    # rank-based and weakly informative, so this stays off unless an ablation shows it helps.
    min_score_margin: float = 0.0
    min_confidence: float = 0.55
    require_citation_support: bool = True
    # Abstaining is the right behaviour on unanswerable questions and Opus reads the same chunks, so by default an abstention is
    # accepted (the pipeline's retry_k handles retrieval failures). docs/offline-hypotheses.md: escalating abstentions cost 37% of tiered spend for 0 fixes.
    escalate_on_abstain: bool = False


class Router:
    def __init__(self, config: RouterConfig | None = None) -> None:
        self.config = config or RouterConfig()

    def decide(
        self,
        *,
        question: str,
        retrieved: list[RetrievedChunk],
        draft_answer: str | None = None,
        confidence: float | None = None,
        citation_ok: bool | None = None,
        flagged_unanswerable: bool = False,
    ) -> TierDecision:
        """Choose a tier; deterministic. First matching escalation signal wins."""
        c = self.config
        if draft_answer is None:
            return TierDecision(Tier.ORACLE, "no_draft")
        if flagged_unanswerable:
            if c.escalate_on_abstain:
                return TierDecision(Tier.ORACLE, "flagged_unanswerable")
            return TierDecision(Tier.WORKHORSE, "abstain_accepted")
        if confidence is None or confidence < c.min_confidence:
            return TierDecision(Tier.ORACLE, "low_confidence")
        if c.require_citation_support and not citation_ok:
            return TierDecision(Tier.ORACLE, "citation_check_failed")
        if c.min_score_margin > 0 and len(retrieved) >= 2 and retrieved[0].score > 0:
            if (retrieved[0].score - retrieved[1].score) / retrieved[0].score < c.min_score_margin:
                return TierDecision(Tier.ORACLE, "low_retrieval_margin")
        return TierDecision(Tier.WORKHORSE, "accepted")
