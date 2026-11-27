"""Run the frozen RQ6 blind pilot using independent, tool-free Codex sessions.

The private destination retains predictions for later human review. The public
receipt records hashes and completeness without disclosing answers to readers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data/labels/rq6"
RECEIPT = ROOT / "results/rq6_judge_pilot_dev/receipt.json"
MODEL = "gpt-6.1-terra"
EFFORT = "medium"
PROMPT = INPUT / "judge_prompt.txt"
SCHEMA = INPUT / "judge_output.schema.json"
REQUESTS = INPUT / "judge_pilot_requests.jsonl"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_answer(answer, request):
    if set(answer) != set(json.loads(SCHEMA.read_text())["required"]):
        raise ValueError("unexpected judge fields")
    status, line, kind = (answer[key] for key in ("status", "first_wrong_line_id", "error_type"))
    if status == "localized":
        if line not in {row["line_id"] for row in request["lines"]}:
            raise ValueError("judge chose an absent line")
        if kind not in {"arithmetic", "wrong_operation", "misread_question", "other"}:
            raise ValueError("invalid error type")
    elif status not in {"no_error", "unlocalizable"} or line is not None or kind is not None:
        raise ValueError("inconsistent judge status")
    if not isinstance(answer["rationale"], str) or not answer["rationale"].strip():
        raise ValueError("missing rationale")


def session_commands(directory, destination):
    return [
        "codex", "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
        "-C", str(directory), "-s", "read-only", "-m", MODEL,
        "--disable", "shell_tool", "--disable", "hooks", "--disable", "multi_agent",
        "--disable", "memories", "--disable", "apps", "-c", 'web_search="disabled"',
        "-c", f'model_reasoning_effort="{EFFORT}"', "--output-schema", str(SCHEMA),
        "--json", "-o", str(destination), "-",
    ]


def predict(row, private, timeout=300):
    ident, request = row["id"], row["input"]
    if set(request) != {"question", "lines"} or any(set(x) != {"line_id", "text"} for x in request["lines"]):
        raise ValueError("unexpected judge input fields")
    out = private / f"{ident}.json"
    lineage = {"id": ident, "draft_sha256": row["draft_sha256"], "prompt_sha256": digest(PROMPT),
               "schema_sha256": digest(SCHEMA), "request_sha256": hashlib.sha256(json.dumps(request).encode()).hexdigest(),
               "model_requested": MODEL, "reasoning_effort": EFFORT}
    if out.exists():
        saved = json.loads(out.read_text())
        if any(saved.get(k) != value for k, value in lineage.items()):
            raise ValueError("cached prediction source mismatch")
        check_answer(saved["prediction"], request)
        return saved
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        destination = directory / "answer.json"
        run = subprocess.run(session_commands(directory, destination), cwd=directory,
                             input=PROMPT.read_text() + "\n" + json.dumps(request),
                             capture_output=True, text=True, timeout=timeout)
        if run.returncode:
            raise RuntimeError(f"judge CLI failed on {ident}: {run.stderr[-750:]} {run.stdout[-750:]}")
        events = [json.loads(line) for line in run.stdout.splitlines() if line.strip()]
        items = [e["item"]["type"] for e in events if "item" in e]
        if set(items) - {"agent_message", "reasoning"} or not any(e["type"] == "turn.completed" for e in events):
            raise RuntimeError(f"judge session used tools or did not finish on {ident}: {items}")
        answer = json.loads(destination.read_text())
        check_answer(answer, request)
    saved = {**lineage, "event_item_types": items, "prediction": answer}
    with out.open("x") as f:
        f.write(json.dumps(saved, ensure_ascii=False) + "\n")
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--first-only", action="store_true", help="Run the first preselected request as a transport check")
    parser.add_argument("--requests", type=Path, default=REQUESTS,
                        help="request JSONL built by t5_judge_requests.py (default: the frozen dev pilot)")
    parser.add_argument("--receipt", type=Path, default=RECEIPT)
    parser.add_argument("--cohort", default="frozen blind pilot")
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    args.private_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(args.private_dir, 0o700)
    requests = [json.loads(line) for line in args.requests.read_text().splitlines()]
    if len({r["id"] for r in requests}) != len(requests):
        raise ValueError("duplicate pilot ID")
    if args.first_only:
        predict(requests[0], args.private_dir, args.timeout)
        print("Transport and schema check passed.")
        return
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(lambda row: predict(row, args.private_dir, args.timeout), requests))
    predictions = b"".join((args.private_dir / (r["id"] + ".json")).read_bytes() for r in requests)
    receipt = {"cohort": args.cohort, "model_requested": MODEL, "reasoning_effort": EFFORT,
               "cli": subprocess.check_output(["codex", "--version"], text=True).strip(),
               "schema_sha256": digest(SCHEMA), "prompt_sha256": digest(PROMPT), "requests_sha256": digest(args.requests),
               "predictions_sha256_in_request_order": hashlib.sha256(predictions).hexdigest(),
               "validated_predictions": len(requests), "human_review": "pending", "agreement": None}
    args.receipt.parent.mkdir(exist_ok=True)
    if args.receipt.exists():
        if json.loads(args.receipt.read_text()) != receipt:
            raise ValueError("existing receipt differs")
    else:
        with args.receipt.open("x") as f:
            f.write(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
