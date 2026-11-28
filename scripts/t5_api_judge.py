"""The frozen RQ6 judge through the OpenAI Responses API instead of the Codex CLI.

Same model, reasoning effort, prompt text and output schema as scripts/t5_blind_judge.py, sent as one
user message with a strict JSON-schema response format and no tools. Records use the same lineage
fields plus `transport`, so the two transports can be compared on the 64 frozen pilot drafts
(`--compare-to`) before the API judge is used anywhere else. The key is read from an env file and
never printed or written.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from t5_blind_judge import EFFORT, MODEL, PROMPT, SCHEMA, check_answer, digest

TRANSPORT = "openai_responses_api"


def api_key(env_file: Path) -> str:
    for line in env_file.read_text().splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == "OPENAI_API_KEY" and value.strip():
            return value.strip().strip("'\"")
    raise SystemExit(f"No OPENAI_API_KEY line in {env_file}")


def request_lineage(row):
    ident, request = row["id"], row["input"]
    if set(request) != {"question", "lines"} or any(set(x) != {"line_id", "text"} for x in request["lines"]):
        raise ValueError("unexpected judge input fields")
    return {"id": ident, "draft_sha256": row["draft_sha256"], "prompt_sha256": digest(PROMPT),
            "schema_sha256": digest(SCHEMA), "request_sha256": hashlib.sha256(json.dumps(request).encode()).hexdigest(),
            "model_requested": MODEL, "reasoning_effort": EFFORT, "transport": TRANSPORT}


def request_prediction(client, request, schema):
    return client.responses.create(
        model=MODEL, reasoning={"effort": EFFORT}, tools=[], store=False,
        input=[{"role": "user", "content": PROMPT.read_text() + "\n" + json.dumps(request)}],
        text={"format": {"type": "json_schema", "name": "first_error", "schema": schema, "strict": True}},
    )


def predict(client, row, private, schema):
    ident, request = row["id"], row["input"]
    out = private / f"{ident}.json"
    lineage = request_lineage(row)
    if out.exists():
        saved = json.loads(out.read_text())
        if any(saved.get(k) != value for k, value in lineage.items()):
            raise ValueError(f"cached prediction source mismatch for {ident}")
        check_answer(saved["prediction"], request)
        return saved
    started = time.monotonic()
    response = request_prediction(client, request, schema)
    seconds = time.monotonic() - started
    if response.status != "completed":
        raise RuntimeError(f"judge response {response.status} on {ident}")
    items = [item.type for item in response.output]
    if set(items) - {"reasoning", "message"}:
        raise RuntimeError(f"judge response used tools on {ident}: {items}")
    answer = json.loads(response.output_text)
    check_answer(answer, request)
    usage = response.usage
    saved = {**lineage, "model_returned": response.model, "event_item_types": items, "seconds": round(seconds, 2),
             "usage": {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
                       "reasoning_tokens": usage.output_tokens_details.reasoning_tokens},
             "prediction": answer}
    with out.open("x") as f:
        f.write(json.dumps(saved, ensure_ascii=False) + "\n")
    return saved


def compare(private, frozen, requests):
    same = {"status": 0, "first_wrong_line_id": 0, "error_type": 0}
    for row in requests:
        a = json.loads((private / f"{row['id']}.json").read_text())["prediction"]
        b = json.loads((frozen / f"{row['id']}.json").read_text())["prediction"]
        for key in same:
            same[key] += a[key] == b[key]
    localized = [r for r in requests
                 if json.loads((frozen / f"{r['id']}.json").read_text())["prediction"]["status"] == "localized"]
    line_on_localized = sum(
        json.loads((private / f"{r['id']}.json").read_text())["prediction"]["first_wrong_line_id"]
        == json.loads((frozen / f"{r['id']}.json").read_text())["prediction"]["first_wrong_line_id"] for r in localized)
    return {"n": len(requests), "agree": same, "codex_localized": len(localized),
            "same_first_line_on_codex_localized": line_on_localized}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=Path, required=True)
    parser.add_argument("--private-dir", type=Path, required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, help="first N requests only (transport check)")
    parser.add_argument("--compare-to", type=Path, help="frozen Codex prediction directory for the same requests")
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--cohort")
    args = parser.parse_args()
    requests = [json.loads(line) for line in args.requests.read_text().splitlines()]
    if any(row["id"].startswith("gsm8k-test-") for row in requests):
        parser.error("Use the approved test workflow in scripts/t5_test_confirmation.py")
    requests = requests[:args.limit]
    from openai import OpenAI

    client = OpenAI(api_key=api_key(args.env_file), max_retries=4, timeout=600)
    args.private_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(args.private_dir, 0o700)
    schema = json.loads(SCHEMA.read_text())
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        saved = list(pool.map(lambda row: predict(client, row, args.private_dir, schema), requests))
    usage = {k: sum(s.get("usage", {}).get(k, 0) for s in saved) for k in ("input_tokens", "output_tokens", "reasoning_tokens")}
    summary = {"cohort": args.cohort, "transport": TRANSPORT, "model_requested": MODEL,
               "models_returned": sorted({s.get("model_returned") for s in saved}), "reasoning_effort": EFFORT,
               "prompt_sha256": digest(PROMPT), "schema_sha256": digest(SCHEMA), "requests_sha256": digest(args.requests),
               "validated_predictions": len(saved), "usage": usage,
               "seconds_mean": round(sum(s.get("seconds", 0) for s in saved) / len(saved), 2),
               "predictions_sha256_in_request_order": hashlib.sha256(
                   b"".join((args.private_dir / f"{r['id']}.json").read_bytes() for r in requests)).hexdigest()}
    if args.compare_to:
        summary["agreement_with_codex"] = compare(args.private_dir, args.compare_to, requests)
    print(json.dumps(summary, indent=2))
    if args.receipt and args.limit is None:
        with args.receipt.open("x") as f:
            f.write(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
