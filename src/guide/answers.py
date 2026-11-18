"""Gold-blind extraction and exact comparison for GSM8K-style answers."""

from __future__ import annotations

import re
from fractions import Fraction

# The first two line prefixes occur in T0. The third is the historical Phi-2
# duplicate-prompt boundary. A numbered reasoning heading such as 'Question 1:'
# is part of the solution and must survive.
STOP_STRINGS = ("\nFollow-up Question", "\nComplete detailed textbook-level solutions", "\nQuestion:")

_DECIMAL = r"(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
_LATEX_FRAC = r"\\(?:d?frac)\s*\{\s*([+-]?\d+)\s*\}\s*\{\s*([+-]?\d+)\s*\}"
_NUMBER = r"(?:[+-]?(?:\\?\$)?|(?:\\?\$)[+-]?)" + rf"(?:{_LATEX_FRAC}|{_DECIMAL}(?:[ \t]*/[ \t]*[+-]?{_DECIMAL})?)"
_NUM_RE = re.compile(_NUMBER)
_BOX = re.compile(r"\\boxed\s*\{\s*(?P<num>" + _NUMBER + r")\s*\}")
# Explicit claims may wrap the value in inline/display LaTeX delimiters.
_VALUE = r"[ \t]*(?:\\[\(\[]\s*)?(?P<num>" + _NUMBER + ")"
_HASH = re.compile(r"####" + _VALUE)
_PHRASE = re.compile(r"\b(?:the\s+)?(?:final\s+)?answer(?:\s+is\b[ \t]*:?|[ \t]*:|[ \t]+)" + _VALUE, re.I)


def trim_at_stop(text: str) -> tuple[str, str | None]:
    """Return the exact prefix before the earliest literal stop, and that stop."""
    matches = [(index, marker) for marker in STOP_STRINGS if (index := text.find(marker)) >= 0]
    if not matches:
        return text, None
    index, marker = min(matches)
    return text[:index], marker


def normalize_number(text: str | None) -> Fraction | None:
    """Normalize currency, grouped decimals, and plain or LaTeX fractions exactly."""
    if text is None:
        return None
    value = text.strip().replace(r"\$", "").replace("$", "").replace(",", "").rstrip(".")
    try:
        latex = re.fullmatch(r"([+-]?)" + _LATEX_FRAC, value)
        if latex:
            sign, numerator, denominator = latex.groups()
            fraction = Fraction(int(numerator), int(denominator))
            return -fraction if sign == "-" else fraction
        if "/" in value:
            numerator, denominator = value.split("/", 1)
            return Fraction(numerator.strip()) / Fraction(denominator.strip())
        return Fraction(value)
    except (ValueError, ZeroDivisionError):
        return None


def gold_answer(gsm8k_answer_field: str) -> Fraction | None:
    """GSM8K reference solutions end with '#### <number>'."""
    match = _HASH.search(gsm8k_answer_field)
    return normalize_number(match["num"]) if match else None


def extract_with_method(text: str) -> tuple[Fraction | None, str]:
    """Take the last valid box, hash, or answer phrase, in that order.

    Otherwise use the last literal number of the kept response, unless a
    malformed box or an unfinished equation makes fallback unsafe. Never
    calculate a missing result or use the expected answer to break a tie.
    """
    kept, _ = trim_at_stop(text)
    for method, pattern in (("boxed", _BOX), ("hash", _HASH), ("phrase", _PHRASE)):
        for match in reversed(list(pattern.finditer(kept))):
            value = normalize_number(match["num"])
            if value is not None:
                return value, method
    if r"\boxed" in kept or kept.rstrip().endswith("="):
        return None, "none"
    matches = list(_NUM_RE.finditer(kept))
    if matches:
        value = normalize_number(matches[-1][0])
        if value is not None:
            return value, "last_number"
    return None, "none"


def extract_answer(generation: str) -> Fraction | None:
    return extract_with_method(generation)[0]


def is_correct(generation: str, gold: Fraction | None) -> bool:
    pred = extract_answer(generation)
    return pred is not None and gold is not None and pred == gold


def numbers_in(text: str) -> list[Fraction]:
    return [value for match in _NUM_RE.finditer(text) if (value := normalize_number(match[0])) is not None]
