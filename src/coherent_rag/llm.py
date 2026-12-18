"""Minimal LLM client for the opencode gateway with cost tracking and a fail-closed spend cap.

stdlib only. Two wire formats (OpenAI chat-completions, Anthropic messages). The gateway
returns the exact USD cost of each call in ``usage.cost``; the price table below is only a
fallback. Responses are cached on disk (keyed by model + request) so re-running an eval
never pays twice; a cached result still reports its original cost so cost metrics stay honest.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

BASE = "https://opencode.ai/inference"
# USD per 1M tokens (input, output), read from the gateway's /models on 2026-12-18.
MODELS = {
    "deepseek-v4.1-flash": ("openai", f"{BASE}/openai/v1/chat/completions", 0.12, 0.48),
    "deepseek-v4-pro": ("openai", f"{BASE}/openai/v1/chat/completions", 1.74, 3.48),
    "claude-opus-5-5": ("anthropic", f"{BASE}/anthropic/v1/messages", 4.0, 20.0),
    "gemini-3.8-flash": ("openai", f"{BASE}/openai/v1/chat/completions", 0.5, 3.0),  # price is a guess; usage.cost is authoritative
    "claude-haiku-5-5": ("anthropic", f"{BASE}/anthropic/v1/messages", 0.1, 0.5),
}


class SpendCapExceeded(RuntimeError):
    """Raised before a call that would exceed the configured run budget."""


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    cost_usd: float
    latency_s: float
    live: bool = True  # False when served from the disk cache (no money spent this run)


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


def _post(url: str, headers: dict, body: dict, retries: int = 3) -> dict:
    data = json.dumps(body).encode()
    for attempt in range(retries):
        # the gateway's CDN rejects urllib's default User-Agent (HTTP 403, error 1010)
        h = {"User-Agent": "coherent-rag-eval/0.1", **headers}
        req = urllib.request.Request(url, data=data, headers=h, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 529) and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"HTTP {e.code} from {url}: {e.read()[:300]!r}") from None
        except (urllib.error.URLError, TimeoutError):
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def _cost(usage: dict, model: str) -> float:
    if isinstance(usage.get("cost"), (int, float)):
        return float(usage["cost"])
    _, _, p_in, p_out = MODELS[model]
    n_in = usage.get("prompt_tokens", usage.get("input_tokens", 0))
    n_out = usage.get("completion_tokens", usage.get("output_tokens", 0))
    return (n_in * p_in + n_out * p_out) / 1e6


def generate(
    model: str,
    messages: list[dict[str, str]],
    *,
    tracker: CostTracker | None = None,
    temperature: float = 0.0,
    max_tokens: int = 1500,
    cache_dir: str | Path | None = None,
) -> LLMResult:
    """One chat completion; records cost into ``tracker`` and refuses past the cap."""
    api, url, _, _ = MODELS[model]
    key = hashlib.sha256(json.dumps([model, messages, temperature, max_tokens]).encode()).hexdigest()
    path = Path(cache_dir) / f"{key}.json" if cache_dir else None
    if path and path.exists():
        d = json.loads(path.read_text())
        return LLMResult(d["text"], model, d["cost_usd"], d["latency_s"], live=False)

    if tracker:
        tracker.check()
    token = os.environ["OPENCODE_API_KEY"]
    t0 = time.time()
    if api == "openai":
        body = {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
        out = _post(url, {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}, body)
        text = out["choices"][0]["message"].get("content") or ""
    else:
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        body = {"model": model, "max_tokens": max_tokens,
                "messages": [m for m in messages if m["role"] != "system"]}
        if system:
            body["system"] = system
        headers = {"x-api-key": token, "Authorization": f"Bearer {token}",
                   "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
        out = _post(url, headers, body)
        text = "".join(b.get("text", "") for b in out["content"] if b.get("type") == "text")
    res = LLMResult(text, model, _cost(out.get("usage", {}), model), time.time() - t0)
    if tracker:
        tracker.record(res.cost_usd)
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"text": res.text, "cost_usd": res.cost_usd, "latency_s": res.latency_s}))
    return res
