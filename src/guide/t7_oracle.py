"""Run the four reviewed T7 masks and summarize paired final-answer repairs."""
from __future__ import annotations

import hashlib
import json
import math
import time
from datetime import date

import numpy as np

from .answers import extract_with_method, normalize_number
from .evaluate import bootstrap_ci, mcnemar_exact
from .pipeline import problem_seed
from .refine import infill, tokenize_draft

FIRST = ("first_error", "first_error_entropy")
EXPANDED = ("first_error_and_dependencies", "expanded_entropy")


def budget_gate(approval, plan_hash, cost_hash, reserve, spent, ceiling):
    """Require a named approval for the same inputs and enough monthly budget."""
    if (not approval.get("approver", "").strip()
            or approval.get("plan_sha256") != plan_hash or approval.get("cost_sha256") != cost_hash):
        raise ValueError("Budget approval must identify the approver and bind the exact plan and cost files")
    date.fromisoformat(approval.get("approved_at", ""))
    maximum = approval["max_usd"]
    if not all(math.isfinite(x) and x >= 0 for x in (reserve, spent, ceiling, maximum)) or reserve <= 0:
        raise ValueError("Budget figures must be finite and the reserve must be positive")
    if reserve > maximum or spent + reserve > ceiling:
        raise ValueError("The oracle reserve exceeds the approved or remaining monthly budget")
    return reserve


def records_sha256(records):
    return hashlib.sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def checked_masks(arms, n_tokens):
    if set(arms) not in (set(FIRST), set(FIRST + EXPANDED)):
        raise ValueError("Missing or unexpected oracle arms")
    masks = {name: tuple(tokens) for name, tokens in arms.items()}
    for mask in masks.values():
        if (not mask or any(type(i) is not int or not 0 <= i < n_tokens for i in mask)
                or tuple(sorted(set(mask))) != mask):
            raise ValueError("Oracle masks must contain unique, ordered draft token indices")
    if any(len(masks[a]) != len(masks[b]) for a, b in (FIRST, EXPANDED) if a in masks):
        raise ValueError("Each entropy control must match its oracle token count")
    if EXPANDED[0] in masks and not set(masks[FIRST[0]]).issubset(masks[EXPANDED[0]]):
        raise ValueError("The expanded oracle must retain the first-error tokens")
    return masks


def refine_oracle(records, drafts, model, tokenizer, ref):
    """Evaluate each distinct mask once on the same draft and seed."""
    if ref != {"steps": 64, "temperature": 0.0, "seeds": [0]}:
        raise ValueError("T7 requires the frozen greedy S=64 settings")
    processed = set()
    for record in records:
        ident = record["id"]
        if ident in processed:
            raise ValueError("Duplicate oracle problem")
        processed.add(ident)
        draft = drafts[ident]
        question, text = draft["question"], draft["draft"]
        if hashlib.sha256(text.encode()).hexdigest() != record["draft_sha256"]:
            raise ValueError(f"Frozen draft differs for {ident}")
        gold = normalize_number(draft["gold"])
        before, _ = extract_with_method(text)
        if gold is None or before == gold:
            raise ValueError(f"Oracle must edit an initially wrong draft with a known gold answer: {ident}")
        _, tokens, _ = tokenize_draft(tokenizer, question, text)
        masks = checked_masks(record["masks"], len(tokens))
        by_mask = {}
        for indices in dict.fromkeys(masks.values()):
            hide = np.zeros(len(tokens), dtype=bool)
            hide[list(indices)] = True
            stats = {"check_visible": True}
            started = time.monotonic()
            edited = infill(model, tokenizer, question, text, hide, ref["steps"], temperature=ref["temperature"],
                            seed=problem_seed(ref["seeds"][0], ident), stats=stats)
            if stats["passes"] != min(len(indices), ref["steps"]):
                raise ValueError(f"Actual forward passes differ from expectation for {ident}")
            value, method = extract_with_method(edited)
            by_mask[indices] = {"masked_tokens": list(indices), "masked_share": len(indices) / len(tokens),
                                "forward_passes": stats["passes"], "seconds": time.monotonic() - started,
                                "edited": edited, "extract_method": method,
                                "extracted_answer": None if value is None else str(value), "correct": int(value == gold)}
        yield {"id": ident, "draft_sha256": record["draft_sha256"], "before": 0, "draft_tokens": len(tokens),
               "distinct_masks": len(by_mask), "arms": {name: by_mask[mask] for name, mask in masks.items()}}


def _paired(a, b):
    if not len(a):
        return {"n": 0, "fixes_oracle": 0, "fixes_entropy": 0, "delta_fix_rate": None,
                "paired_ci95": None, "mcnemar": None}
    change = a - b
    return {"n": len(a), "fixes_oracle": int(a.sum()), "fixes_entropy": int(b.sum()),
            "delta_fix_rate": float(change.mean()), "paired_ci95": bootstrap_ci(change),
            "mcnemar": mcnemar_exact(a, b)}


def summarize_oracle(rows):
    def outcome(arm, cohort):
        return np.array([row["arms"][arm]["correct"] for row in cohort], dtype=int)

    expanded = [row for row in rows if EXPANDED[0] in row["arms"]]
    first, entropy = (outcome(arm, rows) for arm in FIRST)
    more, more_entropy = (outcome(arm, expanded) for arm in EXPANDED)
    first_subset, entropy_subset = (outcome(arm, expanded) for arm in FIRST)
    extra = (more - first_subset) - (more_entropy - entropy_subset)
    added_tokens = np.array([row["arms"][FIRST[0]]["masked_tokens"] != row["arms"][EXPANDED[0]]["masked_tokens"]
                             for row in expanded], dtype=bool)
    arm_summary = {}
    for arm in FIRST + EXPANDED:
        entries = [row["arms"][arm] for row in rows if arm in row["arms"]]
        arm_summary[arm] = {
            "n": len(entries), "fixes": sum(row["correct"] for row in entries),
            **{f"{key}_mean": float(np.mean([row[key] for row in entries])) if entries else None
               for key in ("masked_share", "seconds", "forward_passes")},
        }
    return {"first_error_vs_entropy": _paired(first, entropy), "expanded_vs_entropy": _paired(more, more_entropy),
            "expanded_vs_entropy_with_added_tokens": _paired(more[added_tokens], more_entropy[added_tokens]),
            "incremental_dependency_effect": {"n": len(extra), "delta_fix_rate": float(extra.mean()) if len(extra) else None,
                                              "paired_ci95": bootstrap_ci(extra) if len(extra) else None},
            "arms": arm_summary, "distinct_masks": sum(row["distinct_masks"] for row in rows)}
