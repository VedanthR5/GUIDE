"""The 20-draft audit of frozen-judge train labels (decisions.md, 2026-11-27, step 5 as adopted).

    packet  draw 20 train drafts the judge localized, seed 10423, and write the reviewer packet and blank CSV
    check   read the completed CSV and apply the stop rule: more than 5 of 20 rejected withdraws the
            judge-supervised routers from reporting

The auditor sees the question, the numbered draft and the judge's first line, type and reason. Nothing
from dev is shown.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

SEED, SIZE, MAX_REJECTED = 10423, 20, 5
VERDICTS = {"accept", "reject", "unsure"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def packet(args):
    requests = {r["id"]: r for r in map(json.loads, args.requests.read_text().splitlines())}
    localized = []
    for pid in sorted(requests):
        record = json.loads((args.judge_dir / f"{pid}.json").read_text())
        if record["draft_sha256"] != requests[pid]["draft_sha256"]:
            raise ValueError(f"Judge record does not match the request for {pid}")
        if record["prediction"]["status"] == "localized":
            localized.append((pid, record["prediction"]))
    picked = sorted(np.random.default_rng(SEED).choice(len(localized), size=SIZE, replace=False).tolist())
    sections = ["# Judge train-label audit (T5, RQ6)", "",
                "For each draft, read the question and the numbered lines. The judge says the line shown is the "
                "first wrong line. Mark `accept` if that line is the first line that is wrong, `reject` if it is "
                "not (an earlier line is wrong, or this line is right), or `unsure`. Give a short reason. "
                "Fill in `judge_train_audit_responses.csv`. More than 5 rejections out of 20 withdraws the "
                "judge-supervised routers from the report.", ""]
    rows = []
    for i in picked:
        pid, prediction = localized[i]
        request = requests[pid]
        sections += [f"## {pid}", "", f"**Question.** {request['input']['question']}", ""]
        sections += [f"    {line['line_id']}  {line['text']}" for line in request["input"]["lines"]]
        sections += ["", f"**Judge's first wrong line:** {prediction['first_wrong_line_id']} "
                         f"({prediction['error_type']}). {prediction['rationale']}", ""]
        rows.append({"id": pid, "draft_sha256": request["draft_sha256"],
                     "judge_line_id": prediction["first_wrong_line_id"], "verdict": "", "rationale": ""})
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "judge_train_audit.md").write_text("\n".join(sections) + "\n")
    with (args.out_dir / "judge_train_audit_responses.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({"localized_train_drafts": len(localized), "audited": len(rows), "seed": SEED,
                      "requests_sha256": sha256(args.requests)}))


def check(args):
    with args.responses.open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != SIZE or any(r["verdict"] not in VERDICTS or not r["rationale"].strip() for r in rows):
        raise ValueError("Every audited draft needs a verdict (accept, reject or unsure) and a reason")
    counts = {v: sum(r["verdict"] == v for r in rows) for v in sorted(VERDICTS)}
    result = {"responses_sha256": sha256(args.responses), "reviewer": args.reviewer, "counts": counts,
              "max_rejected": MAX_REJECTED, "judge_router_reportable": counts["reject"] <= MAX_REJECTED}
    print(json.dumps(result, indent=2))
    if args.out:
        with args.out.open("x") as f:
            f.write(json.dumps(result, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("packet")
    p.add_argument("--requests", type=Path, required=True)
    p.add_argument("--judge-dir", type=Path, required=True)
    p.add_argument("--out-dir", type=Path, required=True)
    c = commands.add_parser("check")
    c.add_argument("--responses", type=Path, required=True)
    c.add_argument("--reviewer", required=True)
    c.add_argument("--out", type=Path)
    args = parser.parse_args()
    packet(args) if args.command == "packet" else check(args)


if __name__ == "__main__":
    main()
