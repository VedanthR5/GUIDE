"""Regrade the saved MBPP validation drafts and edits under extraction v3 and compare with v2.

Validation only. The v2 outcomes are the committed `results/t3b_mbpp_validation/paired_outcomes.json`.
Writes counts, not code, to `results/t3_code_freeze/extraction_v3_validation.json`.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from t3_grade_control import save
from t3_grade_validation import digest

from guide.code_data import load_code_problems
from guide.code_pairs import evaluate_code_pairs
from guide.code_prompt import EXTRACTION_VERSION, trim_code_stop

RUN = Path("results/t3b_mbpp_validation")


def main():
    launch = json.loads((RUN / "launch.json").read_text())
    problems = sorted(load_code_problems("mbpp", "validation"), key=lambda p: p.id)
    if launch["ids"] != [p.id for p in problems]:
        raise ValueError("Validation IDs differ from the saved launch")
    drafts, edits, shards = {}, {}, {}
    for path in sorted(RUN.glob("shard_*.json")):
        raw = json.loads(path.read_text())
        shards[path.name] = digest(path)
        drafts.update({row["id"]: row["draft"] for row in raw["drafts"]})
        edits.update({row["id"]: row["edit"] for row in raw["edits"]})
    v2 = {row["id"]: row for row in json.loads((RUN / "paired_outcomes.json").read_text())}
    v3 = evaluate_code_pairs(problems, drafts, edits)
    rows = {row["id"]: row for row in v3.pop("per_problem")}

    def tally(outcomes, arm):
        return {"pass": sum(r[arm]["correct"] for r in outcomes.values()),
                "status": dict(Counter(r[arm]["status"] for r in outcomes.values()))}

    def flips(arm):
        return {"fail_to_pass": sum(not v2[i][arm]["correct"] and rows[i][arm]["correct"] for i in rows),
                "pass_to_fail": sum(v2[i][arm]["correct"] and not rows[i][arm]["correct"] for i in rows)}

    save(Path("results/t3_code_freeze/extraction_v3_validation.json"), {
        "split": "mbpp-validation", "n": len(problems), "extraction_old": "python-continuation-extract-v2",
        "extraction_new": EXTRACTION_VERSION, "shards_sha256": shards,
        "outcomes_v2_sha256": digest(RUN / "paired_outcomes.json"),
        "drafts_text_changed_by_v3_stop": sum(trim_code_stop(t)[0] != t for t in drafts.values()),
        "v2": {arm: tally(v2, arm) for arm in ("draft", "edit")},
        "v3": {arm: tally(rows, arm) for arm in ("draft", "edit")},
        "v2_to_v3": {arm: flips(arm) for arm in ("draft", "edit")},
        "note": "Edits were refined from the v2-stopped drafts, so the edit rows only show the extraction effect.",
    })
    print(Path("results/t3_code_freeze/extraction_v3_validation.json").read_text())


if __name__ == "__main__":
    main()
