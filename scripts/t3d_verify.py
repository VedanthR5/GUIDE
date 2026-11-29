"""Independently replay T3-D counts, exact-count pairing and paired break tests from saved grades.

    python scripts/t3d_verify.py

Reads only the committed mask plan, base outcomes and Plus summaries. It does not import the
grading or reporting code. The receipt must match results/t3d_mbpp_test/verification.json.
"""
from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from math import comb, isclose
from pathlib import Path

DIRECTORY = Path("results/t3d_mbpp_test")
TARGETS = ("specref", "topk")
METHODS = ("statement", "entropy")


def read(name):
    return json.loads((DIRECTORY / name).read_text())


def exact_p(gains, losses):
    n = gains + losses
    if n == 0:
        return Fraction(1)
    return min(Fraction(1), Fraction(2 * sum(comb(n, i) for i in range(min(gains, losses) + 1)), 2**n))


def suite_outcomes(suite, base_rows):
    """Per-draft (draft passed, {arm: edit passed}) for the base or Plus cohort."""
    if suite == "base":
        return {row["id"]: (row["draft"]["correct"],
                            {f"{t}_{m}": row[f"{t}_{m}"]["correct"] for t in TARGETS for m in METHODS})
                for row in base_rows}

    def passed(record):
        return record["base_status"] == record["plus_status"] == "pass"

    sources = {f"{t}_{m}": read(f"plus_{t}_{m}.json")["per_problem"] for t in TARGETS for m in METHODS}
    first = next(iter(sources.values()))
    result = {row["id"]: (passed(row["draft"]), {}) for row in first}
    if len(result) != len(first):
        raise ValueError("Duplicate MBPP+ IDs")
    for arm, rows in sources.items():
        if [row["id"] for row in rows] != list(result):
            raise ValueError(f"MBPP+ IDs differ for {arm}")
        for row in rows:
            if passed(row["draft"]) != result[row["id"]][0]:
                raise ValueError(f"MBPP+ draft verdict differs for {arm} {row['id']}")
            result[row["id"]][1][arm] = passed(row["edit"])
    return result


def check_pairs(plan, ids):
    """Every draft carries one statement and one entropy mask of exactly the same count, per target."""
    rows = {row["id"]: row for row in plan["per_problem"]}
    if sorted(rows) != sorted(ids) or len(rows) != len(plan["per_problem"]):
        raise ValueError("Mask plan IDs differ from the graded cohort")
    pairs = 0
    for ident, row in rows.items():
        for target in TARGETS:
            mask = row["targets"][target]
            statement, entropy = mask["statement"], mask["entropy"]
            if len(set(statement)) != len(statement) or len(set(entropy)) != len(entropy):
                raise ValueError(f"Repeated mask position on {ident} {target}")
            if not len(statement) == len(entropy) == mask["actual"]:
                raise ValueError(f"Unequal pair count on {ident} {target}")
            if mask["actual"] > mask["target"] or mask["gap"] != mask["target"] - mask["actual"]:
                raise ValueError(f"Budget gap mismatch on {ident} {target}")
            if any(not 0 <= position < row["tokens"] for position in statement + entropy):
                raise ValueError(f"Mask position outside the draft on {ident} {target}")
            pairs += 1
    return pairs


def check_suite(suite, outcomes, saved, base_by_id):
    breaks_tested = 0
    for target in TARGETS:
        entry = saved[target]
        for method in METHODS:
            arm = f"{target}_{method}"
            fixes = sum(not before and edits[arm] for before, edits in outcomes.values())
            breaks = sum(before and not edits[arm] for before, edits in outcomes.values())
            right = sum(before for before, _ in outcomes.values())
            replay = {"n": len(outcomes), "n_right": right, "n_wrong": len(outcomes) - right,
                      "fixes": fixes, "breaks": breaks}
            if any(entry[method][key] != value for key, value in replay.items()):
                raise ValueError(f"Count replay mismatch for {suite} {arm}")
            if suite == "base":
                valid = sum(before and not edits[arm] and base_by_id[key][arm]["compile_success"]
                            for key, (before, edits) in outcomes.items())
                if entry[method]["syntax"]["breaks_with_valid_code"] != valid:
                    raise ValueError(f"Valid-code break replay mismatch for {arm}")
        right = [edits for before, edits in outcomes.values() if before]
        statement_only = sum(not e[f"{target}_statement"] and e[f"{target}_entropy"] for e in right)
        entropy_only = sum(e[f"{target}_statement"] and not e[f"{target}_entropy"] for e in right)
        test = entry["mcnemar"]["breaks"]
        if (test["n10"], test["n01"]) != (statement_only, entropy_only) or \
                not isclose(test["p"], float(exact_p(statement_only, entropy_only)), abs_tol=1e-12):
            raise ValueError(f"Break McNemar replay mismatch for {suite} {target}")
        breaks_tested += 1
    return breaks_tested


def main():
    summary_bytes = (DIRECTORY / "paired_summary.json").read_bytes()
    summary = json.loads(summary_bytes)
    plan = read("mask_plan.json")
    base_rows = read("base_outcomes.json")
    base_by_id = {row["id"]: row for row in base_rows}
    sizes, tests, pairs = {}, 0, None
    for suite in ("base", "plus"):
        outcomes = suite_outcomes(suite, base_rows)
        if suite == "base":
            pairs = check_pairs(plan, list(outcomes))
        elif not set(outcomes) <= set(base_by_id):
            raise ValueError("MBPP+ cohort is not a subset of the MBPP test drafts")
        sizes[suite] = len(outcomes)
        tests += check_suite(suite, outcomes, summary["suites"][suite], base_by_id)
    receipt = {"paired_summary_sha256": hashlib.sha256(summary_bytes).hexdigest(),
               "verified_cohort_sizes": sizes, "verified_matched_pairs": pairs,
               "verified_break_comparisons": tests, "human_review": "not required, automated replay accepted (decisions.md, 2026-11-29)"}
    content = json.dumps(receipt, indent=2) + "\n"
    path = DIRECTORY / "verification.json"
    if path.exists():
        if path.read_text() != content:
            raise ValueError(f"Replay differs from {path}")
    else:
        with path.open("x") as out:
            out.write(content)


if __name__ == "__main__":
    main()
