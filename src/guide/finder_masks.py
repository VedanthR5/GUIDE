"""Masks built from a finder's flagged line: the line itself, its numeric consequences, or everything after it.

T7 found that hiding only the human-verified first wrong line never repaired a draft, while hiding that
line and the later lines that depend on it often did. These helpers build the same two kinds of mask
from a finder's prediction instead of a human label, without any human input.
"""

from __future__ import annotations

import re

from . import checker
from .answers import normalize_number

_MARKER = re.compile(r"^\s*(?:step\s*)?\d+\s*[.:)]\s*", re.IGNORECASE)


def _numbers(text: str) -> set:
    return {v for v in (normalize_number(x) for x in checker._NUM_RE.findall(_MARKER.sub("", text))) if v is not None}


def trace_dependents(draft: str, question: str, start: int) -> list[int]:
    """Indices of later lines that reuse a value stated on line `start`, directly or through equations.

    Seeds are the results of the start line's equations, or, if it has none, its numbers that do not
    appear in the question. Numbers copied from the question never make a line dependent.
    """
    lines = checker.split_lines(draft)
    given = _numbers(question)
    equations = checker.parse_equations(lines[start])
    tainted = {eq.stated for eq in equations} if equations else _numbers(lines[start]) - given
    dependents = []
    for i in range(start + 1, len(lines)):
        equations = checker.parse_equations(lines[i])
        hit = False
        for eq in equations:
            if any(value in tainted for value in eq.operands):
                hit = True
                tainted.add(eq.stated)
        if not equations:
            hit = bool((_numbers(lines[i]) & tainted) - given)
        if hit:
            dependents.append(i)
    return dependents


def line_mask_tokens(ranges: dict[str, tuple[int, int]], lines: list[str], n_tokens: int,
                     tail_from: str | None = None) -> list[int]:
    """Sorted refiner token indices covering the given lines, plus every token from `tail_from` onward."""
    hidden = {i for line in lines for i in range(*ranges[line])}
    if tail_from is not None:
        hidden |= set(range(ranges[tail_from][0], n_tokens))
    return sorted(hidden)
