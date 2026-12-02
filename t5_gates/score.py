"""Score every setup on one evaluation set (docs/tasks/T5-draft-gates.md, Setups and Statistics).

Inputs are saved outcomes only: SpecRef S=64 and S=8 per-problem rows, gate and line scores, line plus tail rows
in `guide.t5_refine.refine_arms` format, and Soft hint per-problem rows. Nothing here calls a model.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from .common import GATES, LINE_ROUTERS, PRIMARY_GATE, SEED

RANDOM_DRAWS = 10_000
CURVE_STEPS = range(10, 101, 10)


def normalize(answer):
    from guide.answers import normalize_number
    return None if answer in (None, "None") else normalize_number(answer)


def vote(draft, s64, s8):
    """Majority of the non-missing answers. Without a majority, SpecRef S=64's answer, else the draft's."""
    votes = [a for a in (draft, s64, s8) if a is not None]
    if votes:
        top, n = Counter(votes).most_common(1)[0]
        if n >= 2:
            return top
    return s64 if s64 is not None else draft


def flags(scores: dict, ids: list[str], cutoff: float) -> np.ndarray:
    """A gate edits a draft when its score is above the cutoff. Unscored drafts (None) are always edited."""
    return np.array([scores[p] is None or scores[p] > cutoff for p in ids])


def ranked(scores: dict, ids: list[str]) -> np.ndarray:
    """Draft order by score, highest first, unscored drafts first, ties in ID order."""
    s = np.array([np.inf if scores[p] is None else scores[p] for p in ids], float)
    return np.argsort(-s, kind="stable")


def _stats(values, before, ref, masked=None, edited=None) -> dict:
    from guide.evaluate import bootstrap_ci, mcnemar_exact
    wrong, right = before == 0, before == 1
    out = {"n": len(values), "correct": int(values.sum()), "accuracy": float(values.mean()),
           "fixes": int((wrong & (values == 1)).sum()), "initially_wrong": int(wrong.sum()),
           "breaks": int((right & (values == 0)).sum()), "initially_right": int(right.sum())}
    out["fix_rate"] = out["fixes"] / out["initially_wrong"] if out["initially_wrong"] else None
    out["break_rate"] = out["breaks"] / out["initially_right"] if out["initially_right"] else None
    if edited is not None:
        out["edited"] = int(np.sum(edited))
        out["share_edited"] = float(np.mean(edited))
    if masked is not None:
        out["masked_share_mean"] = float(np.mean(masked))
    if ref is not None:
        test = mcnemar_exact(values, ref)
        out["vs_reference"] = {"wins": test["n10"], "losses": test["n01"], "p": test["p"],
                               "delta_accuracy": float((values - ref).mean()),
                               "paired_ci95": list(bootstrap_ci(values - ref, seed=SEED))}
    return out


def score_set(ids: list[str], gold: dict, s64: dict, s8: dict, preds: dict, frozen: dict,
              linetail: dict | None = None, soft: dict | None = None) -> dict:
    """One evaluation set. `s64` and `s8` map ID to per-problem rows, `linetail` maps ID to a refine_arms row,
    and `soft` maps a level name to per-problem rows."""
    ids = sorted(ids)
    before = np.array([int(s64[p]["before"]) for p in ids])
    if any(int(s8[p]["before"]) != b for p, b in zip(ids, before)):
        raise ValueError("SpecRef S=64 and S=8 disagree on draft correctness")
    spec = np.array([int(round(s64[p]["after"])) for p in ids])
    spec_masked = np.array([s64[p]["masked_share"] for p in ids])
    goldv = [normalize(gold[p]) for p in ids]
    answers = [(normalize(s64[p]["draft_extracted_answer"]), normalize(s64[p]["extracted_answer"]),
                normalize(s8[p]["extracted_answer"])) for p in ids]
    votes = np.array([int(vote(*a) == g) for a, g in zip(answers, goldv)])
    n = len(ids)
    arms: dict[str, tuple] = {  # name -> (values, reference name, masked shares or None, edited flags or None)
        "draft": (before, "specref_s64", np.zeros(n), np.zeros(n, bool)),
        "specref_s64": (spec, None, spec_masked, np.ones(n, bool)),
        "specref_s8": (np.array([int(round(s8[p]["after"])) for p in ids]), "specref_s64",
                       np.array([s8[p]["masked_share"] for p in ids]), np.ones(n, bool)),
        "vote_s8": (votes, "specref_s64", None, np.ones(n, bool)),
    }

    def gated(fl):
        return np.where(fl, spec, before), "specref_s64", np.where(fl, spec_masked, 0.0), fl

    gate_flags = {}
    for g in GATES:
        for cname, cut in frozen["gate_cutoffs"].items():
            fl = flags(preds["gates"][g], ids, cut)
            gate_flags[(g, cname)] = fl
            arms[f"{g}_gate@{cname}"] = gated(fl)
    primary = gate_flags[(PRIMARY_GATE, "break_even")]
    k = int(primary.sum())
    arms["gru_gate_plus_vote"] = (np.where(primary, votes, before), "specref_s64", None, primary)
    router_max = {p: max((s for _, s in preds["lines"]["router"].get(p, [])), default=0.0) for p in ids}
    arms["router_gate@0.25"] = gated(flags(router_max, ids, frozen["line_cutoffs_0.25"]["router"]))
    entropy_max = {p: max((s for _, s in preds["lines"]["entropy_router"].get(p, [])), default=0.0) for p in ids}
    fl = np.zeros(n, bool)
    fl[ranked(entropy_max, ids)[:k]] = True
    arms["entropy_gate@same_count"] = gated(fl)
    arms["perfect_gate"] = gated(before == 0)
    for level, rows_ in (soft or {}).items():
        arms[f"soft_hint{level}"] = (np.array([int(round(rows_[p]["after"])) for p in ids]), "specref_s64",
                                     np.array([rows_[p]["masked_share"] for p in ids]), np.ones(n, bool))
    if linetail is not None:
        for r in LINE_ROUTERS:
            for name in (f"{r}_tail", f"{r}_tail_entropy"):
                cells = [linetail[p]["arms"][name] for p in ids]
                arms[name] = (np.array([c["correct"] for c in cells]),
                              f"{r}_tail_entropy" if name == f"{r}_tail" else None,
                              np.array([c["masked_share"] for c in cells]), np.array([c["edited_draft"] for c in cells]))

    out = {"n": n, "draft_correct": int(before.sum()), "arms": {},
           "outcomes": {"ids": ids, **{name: [int(v) for v in a[0]] for name, a in arms.items()}}}
    for name, (values, ref_name, masked, edited) in arms.items():
        entry = _stats(values, before, arms[ref_name][0] if ref_name else None, masked, edited)
        entry["reference"] = ref_name
        if ref_name != "specref_s64" and name != "specref_s64":
            entry["vs_specref"] = _stats(values, before, spec)["vs_reference"]
        out["arms"][name] = entry
    if soft:
        out["soft_detail"] = {level: _soft_detail(rows_, ids) for level, rows_ in soft.items()}

    rng = np.random.default_rng(SEED)
    rand = np.array([gated(np.isin(np.arange(n), rng.choice(n, k, replace=False)))[0].sum()
                     for _ in range(RANDOM_DRAWS)])
    primary_correct = arms[f"{PRIMARY_GATE}_gate@break_even"][0].sum()
    out["random_gate_same_count"] = {"k": k, "draws": RANDOM_DRAWS, "mean_correct": float(rand.mean()),
                                     "share_at_or_above_primary": float((rand >= primary_correct).mean())}
    out["curves"] = {}
    for g in GATES:
        order = ranked(preds["gates"][g], ids)
        out["curves"][g] = {}
        for q in CURVE_STEPS:
            fl = np.zeros(n, bool)
            fl[order[:round(n * q / 100)]] = True
            out["curves"][g][str(q)] = int(gated(fl)[0].sum())
    return out


def _soft_detail(rows_: dict, ids: list[str]) -> dict:
    """Mean strength, touched share, forward passes and share of tokens changed (decisions.md, 2026-11-19)."""
    cells = [rows_[p] for p in ids]
    tokens = sum(c["counts"]["tokens"] for c in cells)
    return {"mean_strength": float(np.mean([c["masked_share"] for c in cells])),
            "touched_share": float(np.mean([c["touched_share"] for c in cells])),
            "forward_passes_mean": float(np.mean([c["forward_passes"] for c in cells])),
            "changed_token_share": (sum(c["changed_tokens"] for c in cells) / tokens) if tokens else None}


def compare_edits(pinned: dict, saved: dict, ids: list[str]) -> dict:
    """Two SpecRef runs on the same drafts, field by field: the mask, the edited text, the answer and its score."""
    fields = ("masked_view", "edited", "extracted_answer", "after")
    differ = {f: [p for p in ids if str(pinned[p][f]) != str(saved[p][f])] for f in fields}
    return {"n": len(ids), "identical_edits": len(ids) - len(differ["edited"]),
            "pinned_correct": int(sum(round(float(pinned[p]["after"])) for p in ids)),
            "saved_correct": int(sum(round(float(saved[p]["after"])) for p in ids)), "differ": differ}
