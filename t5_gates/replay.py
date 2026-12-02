"""Independent replay of the scored numbers (protocol rule 8).

It rebuilds every arm's per-problem outcome from the saved sources with its own short code path, not
`t5_gates.score`, then checks the counts, fixes, breaks and exact McNemar counts in the summary.
"""
from __future__ import annotations

import json
from collections import Counter
from fractions import Fraction
from math import comb
from pathlib import Path

from .common import GATES, LINE_ROUTERS, PRIMARY_GATE, RESULTS, rows


def _num(a):
    if a in (None, "None"):
        return None
    from guide.answers import normalize_number
    return normalize_number(a)


def _flag(score, cut):
    return score is None or score > cut


def _arms(ids, gold, s64, s8, preds, frozen, linetail, soft) -> dict[str, list[int]]:
    before = [int(s64[p]["before"]) for p in ids]
    spec = [int(round(s64[p]["after"])) for p in ids]
    out = {"draft": before, "specref_s64": spec, "specref_s8": [int(round(s8[p]["after"])) for p in ids]}
    votes = []
    for p in ids:
        answers = [a for a in (_num(s64[p]["draft_extracted_answer"]), _num(s64[p]["extracted_answer"]),
                               _num(s8[p]["extracted_answer"])) if a is not None]
        top = Counter(answers).most_common(1)
        pick = top[0][0] if top and top[0][1] >= 2 else (_num(s64[p]["extracted_answer"])
                                                         if _num(s64[p]["extracted_answer"]) is not None
                                                         else _num(s64[p]["draft_extracted_answer"]))
        votes.append(int(pick is not None and pick == _num(gold[p])))
    out["vote_s8"] = votes
    for g in GATES:
        for cname, cut in frozen["gate_cutoffs"].items():
            out[f"{g}_gate@{cname}"] = [spec[i] if _flag(preds["gates"][g][p], cut) else before[i]
                                        for i, p in enumerate(ids)]
    be = frozen["gate_cutoffs"]["break_even"]
    out["gru_gate_plus_vote"] = [votes[i] if _flag(preds["gates"][PRIMARY_GATE][p], be) else before[i]
                                 for i, p in enumerate(ids)]
    out["perfect_gate"] = [spec[i] if before[i] == 0 else before[i] for i in range(len(ids))]
    top = lambda name, p: max((s for _, s in preds["lines"][name].get(p, [])), default=0.0)  # noqa: E731
    rcut = frozen["line_cutoffs_0.25"]["router"]
    out["router_gate@0.25"] = [spec[i] if top("router", p) > rcut else before[i] for i, p in enumerate(ids)]
    k = sum(_flag(preds["gates"][PRIMARY_GATE][p], be) for p in ids)
    chosen = set(sorted(range(len(ids)), key=lambda i: -top("entropy_router", ids[i]))[:k])
    out["entropy_gate@same_count"] = [spec[i] if i in chosen else before[i] for i in range(len(ids))]
    for level, rows_ in (soft or {}).items():
        out[f"soft_hint{level}"] = [int(round(rows_[p]["after"])) for p in ids]
    if linetail is not None:
        for r in LINE_ROUTERS:
            for name in (f"{r}_tail", f"{r}_tail_entropy"):
                out[name] = [int(linetail[p]["arms"][name]["correct"]) for p in ids]
    return out


def _mcnemar(a, b):
    wins = sum(x == 1 and y == 0 for x, y in zip(a, b))
    losses = sum(x == 0 and y == 1 for x, y in zip(a, b))
    n, k = wins + losses, min(wins, losses)
    p = float(min(Fraction(1), Fraction(2 * sum(comb(n, i) for i in range(k + 1)), 2 ** n))) if n else 1.0
    return wins, losses, p


def _saved(summary: dict):
    """The saved sources behind a dev or test summary, read directly from results/."""
    from .cli import FIT, LINETAIL_DEV, LINETAIL_TEST, SOFT_DEV, SPECREF_DEV400, SPECREF_S8_DEV
    from .common import DEV100_RUN, TEST_RUNS
    from .inputs import dev100_ids, dev400_ids, saved_test_ids
    pp = lambda run: {r["id"]: r for r in rows(RESULTS / run / "per_problem.jsonl")}  # noqa: E731
    lt = lambda run: {r["id"]: r for r in json.loads((RESULTS / run / "rows.json").read_text())}  # noqa: E731
    if set(summary["sets"]) == {"test"}:
        preds = json.loads((FIT / "predictions_test.json").read_text())
        return [("test", saved_test_ids())], preds, pp(TEST_RUNS[0]), pp(TEST_RUNS[1]), lt(LINETAIL_TEST), None
    preds = json.loads((FIT / "predictions_dev.json").read_text())
    soft = {level: pp(run) for level, run in SOFT_DEV.items()}
    return ([("dev400", dev400_ids()), ("dev100", dev100_ids())], preds, {**pp(DEV100_RUN), **pp(SPECREF_DEV400)},
            pp(SPECREF_S8_DEV), lt(LINETAIL_DEV), soft)


def replay(summary_path: Path) -> dict:
    from .cli import FIT
    summary = json.loads(Path(summary_path).read_text())
    frozen = json.loads((FIT / "frozen.json").read_text())
    sets, preds, s64, s8, linetail, soft = _saved(summary)
    report, problems = {}, []
    for name, ids in sets:
        ids = sorted(ids)
        arms = _arms(ids, preds["gold"], s64, s8, preds, frozen, linetail, soft if name == "dev400" else None)
        saved = summary["sets"][name]["arms"]
        if set(saved) != set(arms):
            problems.append(f"{name}: summary arms {sorted(set(saved) ^ set(arms))} differ from the replay's")
            continue
        before = arms["draft"]
        checked = 0
        for arm, values in arms.items():
            entry = saved[arm]
            got = {"correct": sum(values), "fixes": sum(v == 1 and b == 0 for v, b in zip(values, before)),
                   "breaks": sum(v == 0 and b == 1 for v, b in zip(values, before))}
            for key, value in got.items():
                if entry[key] != value:
                    problems.append(f"{name} {arm} {key}: summary {entry[key]}, replay {value}")
            ref = entry.get("reference")
            if ref:
                wins, losses, p = _mcnemar(values, arms[ref])
                vs = entry["vs_reference"]
                if (vs["wins"], vs["losses"]) != (wins, losses) or abs(vs["p"] - p) > 1e-9:
                    problems.append(f"{name} {arm} vs {ref}: summary {vs['wins']}/{vs['losses']}, replay {wins}/{losses}")
            checked += 1
        report[name] = {"arms_checked": checked, "n": len(ids)}
    if problems:
        raise ValueError("Replay disagrees with the summary:\n" + "\n".join(problems))
    return {"summary": str(summary_path), "sets": report, "agrees": True}
