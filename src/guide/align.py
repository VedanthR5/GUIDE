"""Phi-2 -> LLaDA token alignment (proposal §4 Baseline).

Phi-2 and LLaDA split text differently. Each LLaDA token takes the highest
score of the Phi-2 tokens whose character spans overlap it.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np

Span = tuple[int, int]  # [start, end) character offsets into the draft text


def transfer_scores(src_spans: Sequence[Span], src_scores: Sequence[float],
                    dst_spans: Sequence[Span], default: float = 0.0) -> np.ndarray:
    out = np.full(len(dst_spans), default, dtype=float)
    j0 = 0
    for i, (ds, de) in enumerate(dst_spans):
        if de <= ds:
            continue
        while j0 < len(src_spans) and src_spans[j0][1] <= ds:
            j0 += 1
        best = None
        j = j0
        while j < len(src_spans) and src_spans[j][0] < de:
            ss, se = src_spans[j]
            if se > ds and ss < de:
                best = src_scores[j] if best is None else max(best, src_scores[j])
            j += 1
        if best is not None:
            out[i] = best
    return out


def line_token_ids(line_spans: Sequence[Span], token_spans: Sequence[Span]) -> list[list[int]]:
    """Which tokens belong to each line (used by the router and line masking)."""
    groups: list[list[int]] = [[] for _ in line_spans]
    for t, (ts, te) in enumerate(token_spans):
        for l, (ls, le) in enumerate(line_spans):
            if ts < le and te > ls:
                groups[l].append(t)
                break
    return groups
