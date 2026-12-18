"""Hash-keyed answer cache on top of the registry.

Build order step 5. An answer is keyed by (exact query_text, chunk ids and hashes of the
retrieved top-k context), so a changed context cannot hit. `gate_ok` is for semantic lookup (eval only).
"""

from __future__ import annotations

from dataclasses import dataclass

from .registry import CachedAnswer, Registry


@dataclass(frozen=True)
class CacheLookup:
    hit: bool
    answer: str | None
    model: str | None
    cost_usd: float


class AnswerCache:
    def __init__(self, registry: Registry) -> None:
        self.registry = registry

    def lookup(self, query_text: str, cited_hashes: dict[str, str]) -> CacheLookup:
        """Return a valid cached answer, or a miss if absent/stale."""
        cached: CachedAnswer | None = self.registry.get_cached_answer(query_text, cited_hashes)
        if cached is None:
            return CacheLookup(hit=False, answer=None, model=None, cost_usd=0.0)
        return CacheLookup(
            hit=True, answer=cached.answer, model=cached.model, cost_usd=0.0
        )

    def store(
        self,
        query_text: str,
        cited_hashes: dict[str, str],
        answer: str,
        model: str,
        cost_usd: float,
    ) -> str:
        """Store an answer keyed by query + cited hashes; returns cache key."""
        return self.registry.store_answer(
            query_text, cited_hashes, answer, model, cost_usd
        )


def gate_ok(registry: Registry, stored_hashes: dict[str, str], current_hashes: dict[str, str]) -> bool:
    """A cached answer may be served only if the retrieved context is identical now (same chunk ids AND hashes)
    and every stored chunk is still current. Hash-validity alone is NOT enough: a newly inserted superseding chunk
    leaves every old hash valid but changes the retrieved set (see docs/cache-experiment.md)."""
    return stored_hashes == current_hashes and registry.are_valid(stored_hashes)
