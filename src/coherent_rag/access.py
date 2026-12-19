"""Access control primitives: who is asking (Principal), what they may spend (Budget), and a record of what happened (AuditLog).

Scope: this is a LIBRARY-level control. Identity must be established by the caller (login, SSO, a gateway); nothing here authenticates.
Documents are visible to a principal only if the document has an ACL row for one of the principal's groups or for ``public``.
A document with no ACL rows is HIDDEN from any principal (fail closed). ``principal=None`` means the trusted batch path: no filtering.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import yaml

PUBLIC = "public"


@dataclass(frozen=True)
class Principal:
    user_id: str
    groups: frozenset[str] = frozenset()


class BudgetExceeded(RuntimeError):
    """A principal's spend limit was reached; raised before the call that would exceed it."""


@dataclass
class Budget:
    """Per-principal limits. Spend is checked before every model call (fail closed); escalations degrade gracefully (keep the cheap draft)."""
    max_usd: float
    max_escalations: int | None = None
    spent_usd: float = 0.0
    escalations: int = 0

    def check(self) -> None:
        if self.spent_usd >= self.max_usd:
            raise BudgetExceeded(f"budget ${self.max_usd:.4f} reached (spent ${self.spent_usd:.4f})")

    def can_escalate(self) -> bool:
        return self.max_escalations is None or self.escalations < self.max_escalations


@dataclass
class AuditLog:
    """Append-only JSON lines. Stores a hash of the query, not its text."""
    path: Path
    _n: int = field(default=0, init=False)

    def log(self, *, principal: Principal | None, question: str, chunk_ids: list[str], tier: str, reason: str, cache_hit: bool, cost_usd: float) -> None:
        rec = {"t": round(time.time(), 3), "user": principal.user_id if principal else None,
               "q_sha256": hashlib.sha256(question.encode()).hexdigest(), "chunks": chunk_ids, "tier": tier,
               "reason": reason, "cache_hit": cache_hit, "cost_usd": round(cost_usd, 6)}
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a") as f:
            f.write(json.dumps(rec) + "\n")


def load_acl(path: str | Path) -> dict[str, list[str]]:
    """YAML mapping of doc_id glob -> list of groups, e.g. {"systemd_*": ["ops"], "gc_*": ["public"]}. First match wins."""
    return {str(k): [str(g) for g in v] for k, v in (yaml.safe_load(Path(path).read_text()) or {}).items()}


def apply_acl(registry, rules: dict[str, list[str]]) -> dict[str, int]:
    """Set ACL rows for every ingested document from glob rules (first match wins). Documents matching no rule keep NO rows (hidden)."""
    docs = sorted({c.doc_id for c in registry.list_chunks()})
    unmatched = 0
    for d in docs:
        groups = next((g for pat, g in rules.items() if fnmatch.fnmatch(d, pat)), None)
        if groups is None:
            unmatched += 1
            registry.set_acl(d, [])
        else:
            registry.set_acl(d, groups)
    return {"docs": len(docs), "unmatched_hidden": unmatched}
