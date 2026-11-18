"""Gold-blind extraction and exact comparison for GSM8K-style answers."""

from __future__ import annotations

import re
from fractions import Fraction

# Literal, line-prefixed boundaries verified on both pilot arms and dev references.
# Never use "Question " here: numbered reasoning subquestions must survive.
SCORER_VERSION = "gsm8k-v3"
STOP_STRINGS = (
    "\nFollow-up", "\nExercise", "\nPh.D.-level Essay:", "\nTopic:",
    "\nComplete detailed textbook-level solutions", "\nQuestion:",
)
SCORING_STOP_STRINGS = STOP_STRINGS + (
    "\nNow, let's move on to", "<|begin_logical_puzzles|>",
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

_STEP = re.compile(r"(?im)^[ \t]*(?:Step[ \t]+(?P<step>\d+)[.:)]|\d+[.)](?=[ \t]|$))[ \t]*")
_DIRECTIVE = re.compile(r"^(?:Calculate|Compute|Determine|Find|Report|Round|Solve|Write)\b", re.I)
_CONCLUSION_CUE = re.compile(r"^(?:So|Therefore|Thus|Hence|Consequently),", re.I)
_ORDINAL_SUFFIX = re.compile(r"(?:st|nd|rd|th)\b", re.I)

def _step_intro(match: re.Match, text: str) -> bool:
    """Answer: 1. First ... introduces numbered reasoning, not a numeric claim."""
    if re.search(r"\bfinal\b", match[0], re.I):
        return False
    if re.fullmatch(r"\d+", match["num"]) is None:
        return False
    tail = text[match.end():]
    if re.match(r"\.[ \t]*(?:First\b|Next\b|Step\b)", tail, re.I):
        return True
    next_step = int(match["num"]) + 1
    return bool(re.match(r"\.[ \t\n]", tail) and re.search(rf"(?m)^[ \t]*{next_step}[.)][ \t]", tail))


def _conclusion(text: str) -> Fraction | None:
    """First quantity in the final prose sentence, excluding setup and equations.

    Strip list ordinals and a leading purpose clause ("To reach 40 pounds,")
    before reading the main claim. Equations retain the last-number fallback.
    This is a lexical heuristic, not semantic verification of the requested task.
    """
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    sentence = next((s.strip() for s in reversed(sentences) if s.strip()), "")
    sentence = re.sub(r"^To\b[^,]+,[ \t]*", "", sentence, flags=re.I)
    if re.search(r"[=+*/×÷]|\\(?:frac|dfrac)", sentence) or sentence.endswith(("?", ":")):
        return None
    values = [match for match in _NUM_RE.finditer(sentence) if not _ORDINAL_SUFFIX.match(sentence, match.end())]
    if not values:
        return None
    # A discourse cue can introduce a conclusion with one or more quantities.
    # In other prose, this rule only disambiguates multiple quantities.
    prefix = sentence[:values[0].start()]
    if _CONCLUSION_CUE.match(sentence) or (len(values) > 1 and len(re.findall(r"[a-z]+", prefix, re.I)) >= 2):
        return normalize_number(values[0][0])
    return None


def trim_at_stop(text: str) -> tuple[str, str | None]:
    """Return the exact prefix before the earliest literal stop, and that stop."""
    return _trim_at_markers(text, STOP_STRINGS)


def trim_for_scoring(text: str) -> tuple[str, str | None]:
    """Trim generation stops and scoring-only tangents without changing stored text."""
    return _trim_at_markers(text, SCORING_STOP_STRINGS)


def _trim_at_markers(text: str, markers: tuple[str, ...]) -> tuple[str, str | None]:
    matches = [(index, marker) for marker in markers if (index := text.find(marker)) >= 0]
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
    """Gold-blind scorer, shared by drafts and edits.

    Conflicting explicit numeric claims abstain as ambiguous. Agreeing claims
    prefer box, hash, phrase, then an answer token. A boxed percent N% means N
    percentage points (60%, including 60\\%, is 60 rather than 0.6).
    Without explicit claims, try the final prose sentence before last-number.
    Malformed boxes and unfinished equations still block these fallbacks.
    """
    kept, _ = trim_for_scoring(text)
    claims = []
    step_intros = []
    for method, pattern in (("boxed", _BOX), ("hash", _HASH), ("phrase", _PHRASE),
                            ("answer_token", _TOKEN_ANSWER)):
        for match in pattern.finditer(kept):
            if method == "phrase" and _step_intro(match, kept):
                step_intros.append((match.start(), match.start("num")))
                continue
            value = normalize_number(match["num"])
            if value is not None:
                claims.append((value, method))
    if len({value for value, _ in claims}) > 1:
        return None, "ambiguous"
    if claims:
        return claims[0]

    for start, end in reversed(step_intros):
        kept = kept[:start] + kept[end:]
    kept = re.sub(r"<\|[^>]*\|>", "", kept).rstrip()
    last_line = kept.rsplit("\n", 1)[-1]
    step = _STEP.match(last_line)
    if step:
        content = last_line[step.end():].strip()
        if not content and not step["step"] and not _STEP.search(kept[:-len(last_line)]):
            return normalize_number(last_line.strip().rstrip(".)")), "last_number"
        if not content or ("=" not in content and (
                _DIRECTIVE.match(content) or (step["step"] and not _NUM_RE.search(content)))):
            return None, "none"
    kept = _STEP.sub("", kept)
    if r"\boxed" in kept or kept.endswith("="):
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
