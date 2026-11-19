"""Summarize frozen code transitions and prepare the already selected human sample."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from t3_grade_control import save, verified_inputs

from guide.code_prompt import extract_completion


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.run_dir
    _, problems, drafts, edits, _ = verified_inputs(root)
    outcomes = json.loads((root / "base_outcomes.json").read_text())
    canonical = json.loads((root / "canonical.json").read_text())["rows"]
    draft_states = Counter(d["status"] for d in canonical if not d["correct"])
    source_failures = Counter(r["draft"]["status"] for r in outcomes if not r["draft"]["correct"] and r["edit"]["correct"])
    edit_failures = Counter(r["edit"]["status"] for r in outcomes if r["draft"]["correct"] and not r["edit"]["correct"])
    save(root / "outcome_diagnostics.json", {"fixes_by_draft_status": dict(source_failures),
                                              "breaks_by_edit_status": dict(edit_failures),
                                              "canonical_failures_by_status": dict(draft_states)})
    # Every failing draft and edit by status, so extraction failures can be separated from wrong code.
    save(root / "failure_status_counts.json", {
        "n": len(outcomes),
        **{f"{arm}_failures_by_status": dict(Counter(r[arm]["status"] for r in outcomes if not r[arm]["correct"]))
           for arm in ("draft", "edit")},
        "extraction_failed_both_arms": sum(r["draft"]["status"] == r["edit"]["status"] == "extraction_failed"
                                           for r in outcomes)})
    problem_by_id = {p.id: p for p in problems}
    sample = json.loads((root / "spot_check_selection.json").read_text())["ids"]
    if len(sample) != 10 or len(set(sample)) != 10 or set(sample) - problem_by_id.keys():
        raise ValueError("Human review requires the preselected ten benchmark IDs")
    packet = []
    for ident in sample:
        p = problem_by_id[ident]
        draft, edit = drafts[ident]["draft"], edits[ident]["edit"]
        packet.append({"id": ident, "prompt": p.prefix, "entry_point": p.entry_point,
                       "test_setup": p.setup, "tests": p.tests, "draft": draft, "edit": edit,
                       "extracted_draft": extract_completion(p, draft).source,
                       "extracted_edit": extract_completion(p, edit).source,
                       "human_spot_check": None})
    save(root / "spot_check_packet.json", packet)


if __name__ == "__main__":
    main()
