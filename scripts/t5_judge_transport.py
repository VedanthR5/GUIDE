"""Score the Codex and API transports of the frozen judge against the adjudicated pilot reference.

Uses the private per-draft evaluation rows from t5_compare.py (gold labels) and both private prediction
directories. Writes only aggregate counts.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def first_line(path: Path):
    prediction = json.loads(path.read_text())["prediction"]
    return prediction["first_wrong_line_id"] if prediction["status"] == "localized" else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--codex-dir", type=Path, required=True)
    parser.add_argument("--api-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    cases = [c for c in map(json.loads, args.cases.read_text().splitlines()) if c["cohort"] == "pilot"]
    result = {}
    for name, directory in (("codex", args.codex_dir), ("api", args.api_dir)):
        localized = [c for c in cases if c["gold"]["status"] == "localized"]
        clean = [c for c in cases if c["gold"]["status"] == "no_error"]
        exact = sum(first_line(directory / f"{c['id']}.json") == c["gold"]["first_wrong_line_id"] for c in localized)
        fire = sum(first_line(directory / f"{c['id']}.json") is not None for c in clean)
        result[name] = {"exact_first": {"k": exact, "n": len(localized)}, "clean_draft_fire": {"k": fire, "n": len(clean)}}
    with args.out.open("x") as f:
        f.write(json.dumps({"rq": "RQ6", "reference": "frozen adjudicated pilot", **result}, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
