"""Evaluation harness for coherent-rag.

Modes:
  baseline  - frontier-only answers on the golden set
  tiered    - cheap workhorse with oracle escalation (no answer cache)
  cached    - tiered + hash-keyed answer cache, evaluated across mutations

Every mode must run against the same retriever and golden set and write JSON
results under ``results/``. Results are an offline eval on a fixed corpus.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def load_jsonl(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["baseline", "tiered", "cached"], required=True)
    parser.add_argument("--golden", type=Path, default=ROOT / "eval" / "golden.jsonl")
    parser.add_argument("--mutations", type=Path, default=ROOT / "eval" / "mutations.jsonl")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    if not args.golden.exists():
        print(
            f"missing golden set: {args.golden}\n"
            "Author eval/golden.jsonl (80-120 Q/A pairs) first; see eval/README.md.",
            file=sys.stderr,
        )
        return 2

    golden = load_jsonl(args.golden)
    print(f"loaded {len(golden)} golden items; mode={args.mode}")

    # TODO(V1): wire retriever, LLM tiers, answer cache, citation checks and metrics.
    # Metrics to emit: faithfulness, citation_precision, abstention_accuracy,
    # cost_per_query_usd, escalation_rate, stale_answer_rate, p95_latency_s.
    raise NotImplementedError("wire evaluation pipeline before authoring golden set results")


if __name__ == "__main__":
    raise SystemExit(main())
