"""Independently replay T3-C counts and paired exact tests from saved grades."""
from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from math import comb, isclose
from pathlib import Path

ROOT = Path("results")
COMPARISON = ROOT / "t3c_comparison"


def outcomes(directory, suite):
    if suite == "base":
        records = json.loads((directory / "base_outcomes.json").read_text())

        def correct(item):
            return item["correct"]
    else:
        records = json.loads((directory / "plus_summary.json").read_text())["per_problem"]

        def correct(item):
            return item["base_status"] == item["plus_status"] == "pass"

    result = {row["id"]: (int(correct(row["draft"])), int(correct(row["edit"]))) for row in records}
    if len(result) != len(records):
        raise ValueError(f"Duplicate score IDs in {directory}")
    return result


def verify_suite(benchmark, suite, report, arms):
    baseline = outcomes(ROOT / f"t3b_{benchmark}_specref_cut_test", suite)
    nright = sum(draft for draft, _ in baseline.values())
    all_runs = {}
    for policy, entry in report["policies"].items():
        runs = [outcomes(ROOT / f"t3c_{benchmark}_{policy}_s{arm['seed']}", suite)
                for arm in arms if arm["policy"] == policy]
        runs = runs or [baseline]
        all_runs[policy] = runs
        if any(run.keys() != baseline.keys() or
               any(run[key][0] != baseline[key][0] for key in baseline) for run in runs):
            raise ValueError(f"Draft cohort mismatch for {benchmark} {suite} {policy}")
        fixes = Fraction(sum(edit for run in runs for draft, edit in run.values() if draft == 0), len(runs))
        breaks = Fraction(sum(1 - edit for run in runs for draft, edit in run.values() if draft == 1), len(runs))
        accuracy = (nright + fixes - breaks) / len(baseline)
        for field, replayed in (("a", accuracy), ("mean_fixes", fixes), ("mean_breaks", breaks)):
            if not isclose(entry[field], float(replayed), abs_tol=1e-12):
                raise ValueError(f"Replay mismatch for {benchmark} {suite} {policy} {field}")
    for comparison, entry in report["comparisons"].items():
        treatment, control = comparison.split("_vs_")
        a, b = all_runs[treatment][0], all_runs[control][0]
        gains = sum(a[key][1] > b[key][1] for key in a)
        losses = sum(a[key][1] < b[key][1] for key in a)
        n = gains + losses
        p = min(Fraction(1), Fraction(2 * sum(comb(n, i) for i in range(min(gains, losses) + 1)), 2**n))
        saved = entry["mcnemar_seed_0"]
        if (gains, losses) != (saved["n01"], saved["n10"]) or not isclose(saved["p"], float(p), abs_tol=1e-12):
            raise ValueError(f"McNemar replay mismatch for {benchmark} {suite} {comparison}")
    return {"cases": len(baseline), "policies": len(all_runs), "paired_tests": len(report["comparisons"])}


def main():
    report_bytes = (COMPARISON / "paired_summary.json").read_bytes()
    manifest = json.loads((ROOT / "t3_code_freeze" / "t3c_manifest.json").read_text())
    report = json.loads(report_bytes)
    checks = {f"{benchmark}_{suite}": verify_suite(benchmark, suite, result, manifest["arms"])
              for benchmark, suites in report["benchmarks"].items() for suite, result in suites.items()}
    receipt = {"paired_summary_sha256": hashlib.sha256(report_bytes).hexdigest(),
               "method": "Independent exact counts and rational binomial McNemar from grading files",
               "verified": checks, "human_spot_checks": "not required, automated replay accepted (decisions.md, 2026-11-29)"}
    content = json.dumps(receipt, indent=2) + "\n"
    path = COMPARISON / "verification.json"
    if path.exists():
        if path.read_text() != content:
            raise ValueError(f"Replay differs from {path}")
    else:
        with path.open("x") as out:
            out.write(content)


if __name__ == "__main__":
    main()
