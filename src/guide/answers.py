"""Answer extraction and comparison for GSM8K-style math problems.

All functions are pure Python so they can be unit-tested on CPU.
"""
from __future__ import annotations

import re
from fractions import Fraction

_NUM = r"-?\$?\d[\d,]*(?:\.\d+)?"
_NUM_RE = re.compile(_NUM)
_ANSWER_PATTERNS = [
    re.compile(r"####\s*(" + _NUM + ")"),
    re.compile(r"\\boxed\{\s*(" + _NUM + r")\s*\}"),
    re.compile(r"[Tt]he (?:final )?answer is[:\s]*\$?\s*(" + _NUM + ")"),
    re.compile(r"[Aa]nswer[:\s]+\$?\s*(" + _NUM + ")"),
]


def normalize_number(text: str) -> Fraction | None:
    """Turn '1,200', '$1200', '1200.0' into the same exact value."""
    if text is None:
        return None
    t = text.strip().replace("$", "").replace(",", "").rstrip(".")
    if not t or t in {"-", "."}:
        return None
    try:
        return Fraction(t)
    except (ValueError, ZeroDivisionError):
        return None


def gold_answer(gsm8k_answer_field: str) -> Fraction | None:
    """GSM8K reference solutions end with '#### <number>'."""
    m = _ANSWER_PATTERNS[0].search(gsm8k_answer_field)
    return normalize_number(m.group(1)) if m else None


def extract_answer(generation: str) -> Fraction | None:
    """Extract the final numeric answer from a model's solution.

    Order: '####', '\\boxed{}', 'The answer is', 'Answer:', then the last number.
    """
    for pat in _ANSWER_PATTERNS:
        matches = pat.findall(generation)
        if matches:
            return normalize_number(matches[-1])
    nums = _NUM_RE.findall(generation)
    return normalize_number(nums[-1]) if nums else None


def is_correct(generation: str, gold: Fraction | None) -> bool:
    pred = extract_answer(generation)
    return pred is not None and gold is not None and pred == gold


def numbers_in(text: str) -> list[Fraction]:
    out = []
    for raw in _NUM_RE.findall(text):
        v = normalize_number(raw)
        if v is not None:
            out.append(v)
    return out
