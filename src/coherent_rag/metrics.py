"""Deterministic answer scoring. No LLM judge: cheap, reproducible, no self-preference bias.

ponytail: token-containment heuristics, not semantic equivalence. They over-credit an answer
that merely mentions the right number and under-credit rare paraphrases; the README must say so.
"""

from __future__ import annotations

import re

_STOP = {"that", "this", "with", "from", "have", "been", "which", "than", "more", "less",
         "each", "into", "also", "about", "after", "before", "their", "there", "when", "then",
         # v2 (audit 2026-12-18): pronouns/connectives that gold phrases carry but answers rephrase
         # function words only; semantic ones ("only", "what", "will", "where") stay required
         "they", "them", "thus", "therefore", "these", "those", "were", "such", "being", "whose"}


def _stem(t: str) -> str:
    """Crude suffix stripper so 'separates'/'separate', 'purposes'/'purpose', 'filing'/'file' match."""
    if t.isdigit() or any(c.isdigit() for c in t):
        return t
    for suf in ("ing", "ed", "es", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            t = t[: -len(suf)]
            break
    return t[:-1] if t.endswith("e") and len(t) > 3 else t


_STOP_S = {_stem(w) for w in _STOP}


def _toks(text: str) -> list[str]:
    text = re.sub(r"(?<=\d),(?=\d)", "", text.lower())  # 1,180 -> 1180
    return [_stem(t.rstrip(".")) for t in re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", text)]


def _required(gold: str) -> list[str]:
    # parentheticals in gold answers are explanation, not required content
    toks = _toks(re.sub(r"\([^)]*\)", " ", gold))
    nums = [t for t in toks if any(c.isdigit() for c in t)]
    words = [t for t in toks if len(t) >= 4 and t not in _STOP_S]
    return nums or words or toks  # short golds like "`U` key": fall back to every token


def answer_correct(gold: str | None, answer: str) -> bool:
    """True if every number in ``gold`` (or, with no numbers, every content word) is in ``answer``."""
    if gold is None:
        return False
    have = set(_toks(answer))
    req = _required(gold)
    return bool(req) and all(t in have for t in req)


def citation_supported(answer: str, cited_texts: list[str]) -> bool:
    """Does the cited text contain the claim's numbers (or, with none, most content words)?"""
    if not cited_texts:
        return False
    have = set(_toks(" ".join(cited_texts)))
    toks = _toks(answer)
    nums = [t for t in toks if any(c.isdigit() for c in t)]
    if nums:
        return all(t in have for t in nums)
    words = [t for t in toks if len(t) >= 4 and t not in _STOP_S]
    return bool(words) and sum(t in have for t in words) / len(words) >= 0.6
