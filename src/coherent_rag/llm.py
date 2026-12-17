"""LiteLLM wrapper with cost tracking and a fail-closed spend cap."""

from __future__ import annotations

from dataclasses import dataclass


class SpendCapExceeded(RuntimeError):
    """Raised before a call that would exceed the configured run budget."""


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    cost_usd: float
    latency_s: float


class CostTracker:
    def __init__(self, max_spend_usd: float) -> None:
        self.max_spend_usd = max_spend_usd
        self.spent_usd = 0.0

    @property
    def remaining_usd(self) -> float:
        return max(0.0, self.max_spend_usd - self.spent_usd)

    def check(self, projected_cost_usd: float = 0.0) -> None:
        if self.spent_usd + projected_cost_usd > self.max_spend_usd:
            raise SpendCapExceeded(
                f"spent ${self.spent_usd:.4f} + projected ${projected_cost_usd:.4f} "
                f"exceeds cap ${self.max_spend_usd:.4f}"
            )

    def record(self, cost_usd: float) -> None:
        self.spent_usd += cost_usd
        self.check()


def generate(
    model: str,
    messages: list[dict[str, str]],
    *,
    tracker: CostTracker | None = None,
    temperature: float = 0.0,
) -> LLMResult:
    """Single chat completion via litellm; records cost into ``tracker``."""
    raise NotImplementedError("V1 step 3: wrap litellm.completion with cost accounting")
