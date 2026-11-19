"""Evaluate a fixed edit/no-edit gate against saved full SpecRef dev edits, on CPU.

    python scripts/t7_checker_gate.py --cache cache
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide import checker  # noqa: E402
from guide.answers import SCORER_VERSION, extract_with_method, normalize_number  # noqa: E402
from guide.config import load_config  # noqa: E402
from guide.evaluate import bootstrap_ci, check_eq1, fix_break, mcnemar_exact  # noqa: E402
from guide.pipeline import cache_dir, ids_sha256, run_ids  # noqa: E402

BASELINE = "decomp_specref_dev"
RESULT = ROOT / "results/rq9_checker_gate_dev"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score(text, gold):
    value, _ = extract_with_method(text)
    return int(value is not None and value == gold)


def counts(before, after):
    fb = fix_break(before, after)
    assert check_eq1(fb)
    return {**fb.as_dict(), "fixed": int(after[before == 0].sum()),
            "broken": int((1 - after[before == 1]).sum()), "correct": int(after.sum())}


def evaluate(cache):
    cfg = load_config(ROOT / "configs" / f"{BASELINE}.yaml")
    cfg["paths"]["cache"] = str(cache)
    folder = ROOT / "results" / BASELINE
    evidence = json.loads((folder / "verification.json").read_text())
    source = folder / "per_problem.jsonl"
    draft_path = cache_dir(cfg) / "drafts.jsonl"
    assert sha(source) == evidence["per_problem_sha256"] and sha(draft_path) == evidence["drafts_sha256"]
    assert json.loads((folder / "manifest.json").read_text())["scorer_version"] == SCORER_VERSION == "gsm8k-v3"
    rows = [json.loads(line) for line in source.read_text().splitlines()]
    ids = [p["id"] for p in rows]
    assert cfg["data"]["split"] == "dev" and ids == run_ids(cfg)
    assert ids_sha256(ids) == evidence["ids_sha256"] and len(set(ids)) == len(ids)
    drafts = {d["id"]: d for d in map(json.loads, draft_path.read_text().splitlines())}
    records = []
    for row in rows:
        draft = drafts[row["id"]]
        # Gold and edit outcomes are used only after the gate decision.
        flagged = checker.check(draft["draft"], draft["question"]).flagged_lines
        gold = normalize_number(draft["gold"])
        before, edited = score(draft["draft"], gold), score(row["edited"], gold)
        assert (before, edited) == (row["before"], row["after"])
        records.append({"id": row["id"], "flagged_lines_zero_based": flagged, "before": before,
                        "always_edit": edited, "gated": edited if flagged else before})
    before, after, gated = (np.array([r[k] for r in records]) for k in ("before", "always_edit", "gated"))
    edited_n = sum(bool(r["flagged_lines_zero_based"]) for r in records)
    share = edited_n / len(records)
    keep, always, gate = counts(before, before), counts(before, after), counts(before, gated)
    delta = gated - after
    measures = {"accuracy": (gated, after), "fix_rate": (gated[before == 0], after[before == 0]),
                "break_rate": (1 - gated[before == 1], 1 - after[before == 1])}
    differences = {}
    for key, (a, b) in measures.items():
        differences[key] = {"gate_minus_always": float((a - b).mean()), "ci95": bootstrap_ci(a - b),
                            "exact": mcnemar_exact(a, b)}
    assert int(delta.sum()) == always["broken"] - gate["broken"] - (always["fixed"] - gate["fixed"])
    return {
        "baseline": BASELINE, "cohort": "original exploratory dev pilot", "scorer": SCORER_VERSION,
        "ids_sha256": evidence["ids_sha256"], "drafts_sha256": evidence["drafts_sha256"],
        "per_problem_sha256": evidence["per_problem_sha256"], "checker_sha256": sha(ROOT / "src/guide/checker.py"),
        "gate": "edit when the raw draft and question yield any checker-flagged line", "edited_n": edited_n,
        "abstained_n": len(records) - edited_n, "always_keep": keep, "always_edit": always, "checker_gate": gate,
        "fixes_forfeited": always["fixed"] - gate["fixed"], "breaks_avoided": always["broken"] - gate["broken"],
        "uniform_gate_expectation_at_same_edit_count": {
            "expected_fixed": share * always["fixed"], "expected_broken": share * always["broken"],
            "expected_correct": keep["correct"] + share * (always["correct"] - keep["correct"])},
        "paired_vs_always_edit": differences, "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "cache")
    result = evaluate(parser.parse_args().cache)
    destination = RESULT / "gate.json"
    if destination.exists():
        assert json.loads(destination.read_text()) == json.loads(json.dumps(result)), "stored gate analysis differs"
    else:
        RESULT.mkdir(exist_ok=True)
        with destination.open("x") as f:
            f.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: result[k] for k in ("edited_n", "abstained_n", "fixes_forfeited", "breaks_avoided")}))


if __name__ == "__main__":
    main()
