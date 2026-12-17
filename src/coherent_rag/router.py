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
    min_score_margin: float = 0.05
    min_confidence: float = 0.55
    require_citation_support: bool = True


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
    ) -> TierDecision:
        """Choose a tier; must be deterministic and unit-testable."""
        raise NotImplementedError("V1 step 4: implement escalation rule")
