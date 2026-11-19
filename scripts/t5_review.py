"""Validate blind human submissions and measure independent first-error agreement."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from t5_prepare import RESPONSE_COLUMNS, read_rows, write_json, write_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.finding import validate_line_decision  # noqa: E402


def submit(packet_path, response_path, reviewer):
    packets = {row["id"]: row for row in read_rows(packet_path)}
    with response_path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != RESPONSE_COLUMNS:
            raise ValueError("Use the response sheet shipped with the packet")
        if not reviewer.strip():
            raise ValueError("Enter the actual independent human reviewer's identity")
        responses = {}
        for row in reader:
            pid = row["id"]
            if pid in responses or pid not in packets:
                raise ValueError(f"Unexpected or duplicate response for {pid}")
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed CSV row for {pid}")
            for key in ("first_wrong_line_id", "error_type"):
                row[key] = row[key].strip() or None
            row["status"] = row["status"].strip()
            dependent = row["dependent_line_ids"].strip()
            row["dependencies_reviewed"] = None
            if row["status"] == "localized":
                if not dependent:
                    raise ValueError(f"{pid}: enter dependency IDs, NONE, or ?")
                row["dependencies_reviewed"] = dependent != "?"
            row["dependent_line_ids"] = (
                [] if row["status"] == "localized" and dependent in {"NONE", "?"} else dependent.split()
            )
            row["other_error_line_ids"] = row["other_error_line_ids"].split()
            try:
                validate_line_decision(packets[pid], row)
            except ValueError as error:
                raise ValueError(f"{pid}: {error}") from error
            responses[pid] = {**row, "reviewer": reviewer, "verification": "human_independent"}
    if responses.keys() != packets.keys():
        raise ValueError("Submit one decision for every draft in the assigned packet")
    return list(responses.values())


def agreement(expected, first, second):
    """Compare independent submissions on every preselected repeat item."""
    details = []
    for pid, draft_sha in expected.items():
        if pid not in first or pid not in second:
            raise ValueError(f"Missing a paired blind submission for {pid}")
        left, right = first[pid], second[pid]
        if any(r["verification"] != "human_independent" or r["draft_sha256"] != draft_sha
               for r in (left, right)) or left["reviewer"] == right["reviewer"]:
            raise ValueError(f"{pid} needs two distinct independent humans on the same frozen draft")
        details.append({
            "id": pid,
            "status_agreed": left["status"] == right["status"],
            "both_localized": left["status"] == right["status"] == "localized",
            "first_wrong_line_agreed": left["first_wrong_line_id"] == right["first_wrong_line_id"],
            "error_type_agreed": left["error_type"] == right["error_type"],
        })
    jointly_localized = [row for row in details if row["both_localized"]]
    return {
        "n_paired": len(details),
        "n_status_agreed": sum(row["status_agreed"] for row in details),
        "n_both_localized": len(jointly_localized),
        "n_same_line_when_both_localized": sum(row["first_wrong_line_agreed"] for row in jointly_localized),
        "n_same_line_and_type_when_both_localized": sum(
            row["first_wrong_line_agreed"] and row["error_type_agreed"] for row in jointly_localized
        ),
        "per_problem": details,
    }


def load_unique(paths):
    by_id = {}
    for path in paths:
        for row in read_rows(path):
            if row["id"] in by_id:
                raise ValueError(f"Duplicate ID {row['id']} across submissions")
            by_id[row["id"]] = row
    return by_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("submit", help="lock a filled blind response sheet")
    validate.add_argument("--packet", type=Path, required=True)
    validate.add_argument("--responses", type=Path, required=True)
    validate.add_argument("--reviewer", required=True, help="actual independent human reviewer's name")
    validate.add_argument("--out", type=Path, required=True)
    compare = commands.add_parser("agreement", help="compare the two independent human submissions")
    compare.add_argument("--packet", type=Path, required=True, help="the second-reader packet")
    compare.add_argument("--primary", type=Path, nargs="+", required=True)
    compare.add_argument("--secondary", type=Path, required=True)
    compare.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError(f"Refusing to overwrite an existing review artifact at {args.out}")
    if args.command == "submit":
        write_rows(args.out, submit(args.packet, args.responses, args.reviewer))
    else:
        expected = {row["id"]: row["draft_sha256"] for row in read_rows(args.packet)}
        write_json(args.out, agreement(expected, load_unique(args.primary), load_unique([args.secondary])))


if __name__ == "__main__":
    main()
