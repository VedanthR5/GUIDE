"""Gold-blind extraction and exact comparison for GSM8K-style answers."""

from __future__ import annotations

import re
from fractions import Fraction

# Literal, line-prefixed boundaries verified on both pilot arms and dev references.
# Never use "Question " here: numbered reasoning subquestions must survive.
SCORER_VERSION = "gsm8k-v2"
STOP_STRINGS = (
    "\nFollow-up", "\nExercise", "\nPh.D.-level Essay:", "\nTopic:",
    "\nComplete detailed textbook-level solutions", "\nQuestion:",
)

_DECIMAL = r"(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
_LATEX_FRAC = r"\\(?:d?frac)\s*\{\s*([+-]?\d+)\s*\}\s*\{\s*([+-]?\d+)\s*\}"
_NUMBER = r"(?:[+-]?(?:\\?\$)?|(?:\\?\$)[+-]?)" + rf"(?:{_LATEX_FRAC}|{_DECIMAL}(?:[ \t]*/[ \t]*[+-]?{_DECIMAL})?)"
_NUM_RE = re.compile(_NUMBER)
_BOX = re.compile(r"\\boxed\s*\{\s*(?P<num>" + _NUMBER + r")(?:\\?%)?\s*\}")
# Explicit claims may wrap the value in inline/display LaTeX delimiters.
_VALUE = r"[ \t]*(?:\\[\(\[]\s*)?(?P<num>" + _NUMBER + ")"
_HASH = re.compile(r"####" + _VALUE)
_PHRASE = re.compile(r"\b(?:the\s+)?(?:final\s+)?answer(?:\s+is\b[ \t]*:?|[ \t]*:|[ \t]+)" + _VALUE, re.I)

_TOKEN_ANSWER = re.compile(r"<\|answer(?:_\d+)?\|>" + _VALUE, re.I)


def _step_intro(match: re.Match, text: str) -> bool:
    """Answer: 1. First ... introduces numbered reasoning, not a numeric claim."""
    if re.search(r"\bfinal\b", match[0], re.I):
        return False
    return (re.fullmatch(r"\d+", match["num"]) is not None
            and re.match(r"\.[ \t]*(?:First\b|Next\b|Step\b)", text[match.end():], re.I) is not None
            or re.fullmatch(r"\d+", match["num"]) is not None
            and re.match(r"\.[ \t]*\n", text[match.end():]) is not None
            and re.search(r"(?m)^\s*2\.\s", text[match.end():]) is not None)


def _conclusion(text: str) -> Fraction | None:
    """First quantity in the final prose sentence, excluding setup and equations.

    Strip list ordinals and a leading purpose clause ("To reach 40 pounds,")
    before reading the main claim. Equations retain the last-number fallback.
    This is a lexical heuristic, not semantic verification of the requested task.
    """
    text = re.sub(r"<\|[^>]*\|>", "", text)
    text = re.sub(r"(?m)^\s*(?:Step[ \t]+)?\d+[.:][ \t]+", "", text)
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    sentence = next((s.strip() for s in reversed(sentences) if s.strip()), "")
    sentence = re.sub(r"^To\b[^,]+,[ \t]*", "", sentence, flags=re.I)
    if (re.search(r"[=+*/×÷]|\\(?:frac|dfrac)", sentence)
            or not re.search(r"\b(?:is|are|was|were|has|have|had|needs?|takes?|will|can|saves?|should)\b",
                             sentence, re.I)):
        return None
    match = _NUM_RE.search(sentence)
    return normalize_number(match[0]) if match else None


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
    """Gold-blind v2 scorer, shared by drafts and edits.

    Conflicting explicit numeric claims abstain as ambiguous. Agreeing claims
    prefer box, hash, phrase, then an answer token. A boxed percent N% means N
    percentage points (60%, including 60\\%, is 60 rather than 0.6).
    Without explicit claims, try the final prose sentence before last-number.
    Malformed boxes and unfinished equations still block these fallbacks.
    """
    kept, _ = trim_at_stop(text)
    claims = []
    for method, pattern in (("boxed", _BOX), ("hash", _HASH), ("phrase", _PHRASE),
                            ("answer_token", _TOKEN_ANSWER)):
        for match in pattern.finditer(kept):
            if method == "phrase" and _step_intro(match, kept):
                continue
            value = normalize_number(match["num"])
            if value is not None:
                claims.append((value, method))
    if len({value for value, _ in claims}) > 1:
        return None, "ambiguous"
    if claims:
        return claims[0]

    if r"\boxed" in kept or kept.rstrip().endswith("="):
        return None, "none"
    conclusion = _conclusion(kept)
    if conclusion is not None:
        return conclusion, "conclusion"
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
