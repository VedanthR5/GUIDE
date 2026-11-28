"""Prepare, seal and analyze the frozen GSM8K test extension of T5."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
from t5_api_judge import api_key, request_lineage, request_prediction
from t5_blind_judge import EFFORT, MODEL, PROMPT, SCHEMA, check_answer
from t5_judge_requests import line, request_row
from t5_refine import (
    ROOT,
    SECONDS_PER_PASS,
    cost_for,
    digest,
    write_json,
)

from guide.align import line_token_ids, transfer_scores
from guide.answers import SCORER_VERSION
from guide.config import load_config
from guide.evaluate import bootstrap_ci, mcnemar_exact
from guide.finding import blind_draft
from guide.pipeline import ids_sha256, run_ids
from guide.t5_refine import checked, finder_arms, fixed_suffix, summarize

CONFIG = ROOT / "configs/t5_refine_test.yaml"
FREEZE = ROOT / "docs/tasks/T5-test-confirmation.md"
FREEZE_COMMIT = "3f71e5a7695c5571950a4128675d7b8bad2cae94"
FREEZE_SHA = {
    CONFIG: "8ea1c174882be2baca0e34d954f261a0fda268bc1fdf2b73e7f9ea1f4be3bad4",
    FREEZE: "a9d26099f33aed866be807570cd9bbe59be665b759cacd1986e0eeca77438add",
}
BASELINE = ROOT / "results/specref_topk_s64_test"
DRAFT_RECEIPT = ROOT / "results/t1_test_draft/manifest.json"
LLADA_REVISION = "08b83a6feb34df1a6011b80c3c00c7563e963b07"
PHI_REVISION = "810d367871c1d460086d9f82db8696f2e0a0fcd0"
DRAFT_SHA = "8cb44147eb365e00ccb98898a6b7f9036ecfeb0311b719cee7484aa798706e78"
ID_SHA = "5b042a7b0b23"
SPECREF_SHA = "e8b16503fe7c71f380c1cfc5b1c7129f389599dd4123f80f292163865a5cbb7f"
PAIRS = [("judge_tail", "judge_tail_entropy"), ("judge_gated_specref", "specref"),
         ("judge_tail", "judge_gated_specref"), ("judge_tail", "fixed_suffix"),
         ("judge_tail", "specref"), ("judge_tail", "no_edit")]
ARMS = ("judge_tail", "judge_tail_entropy", "fixed_suffix")
# Standard short-context API prices, USD per million tokens, verified November 27.
API_RATES = {"input_tokens": 1.0, "output_tokens": 5.0}
MODAL_USD_PER_SECOND = 0.000542 + 2 * 0.0000131 + 8 * 0.00000222


def read(path):
    return json.loads(path.read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def freeze_sha():
    for path, expected in FREEZE_SHA.items():
        committed = subprocess.check_output(["git", "show", f"HEAD:{path.relative_to(ROOT)}"], cwd=ROOT)
        if sha(committed) != expected or path.read_bytes() != committed:
            raise ValueError(f"{path.name} differs from the committed test freeze")
    reference = read(ROOT / "results/rq6_judge_pilot_dev/api_transport_check.json")
    if (digest(PROMPT), digest(SCHEMA), MODEL, EFFORT) != (reference["prompt_sha256"], reference["schema_sha256"],
                  reference["model_requested"], reference["reasoning_effort"]):
        raise ValueError("Judge prompt or schema differs from the frozen API judge")
    return FREEZE_COMMIT


def indexed(rows, expected_ids):
    by_id = {row["id"]: row for row in rows}
    if len(by_id) != len(rows) or by_id.keys() != set(expected_ids):
        raise ValueError("Duplicate, missing or unexpected cohort IDs")
    return by_id


def frozen_drafts(path):
    cfg = load_config(CONFIG)
    ids = run_ids(cfg)
    raw = path.read_bytes()
    versions = read(DRAFT_RECEIPT)
    settings = path.with_name("draft_settings.json")
    manifest, verification = read(BASELINE / "manifest.json"), read(BASELINE / "verification.json")
    if (
        len(ids) != 1319 or ids_sha256(ids) != ID_SHA
        or sha(raw) != DRAFT_SHA or versions["file_sha256"]["drafts.jsonl"] != DRAFT_SHA
        or digest(settings) != versions["file_sha256"]["draft_settings.json"]
        or read(settings) != versions["settings"] or versions["model_revision"] != PHI_REVISION
        or manifest["n"] != len(ids) or manifest["ids_sha256"] != ID_SHA
        or DRAFT_SHA[:12] != manifest["drafts_sha256"] or DRAFT_SHA != verification["drafts_sha256"]
        or manifest["config"]["data"] != cfg["data"] or manifest["config"]["refine"] != cfg["refine"]
        or manifest["config"]["mask"] != {
            "name": "topk", "k": 0.6, "specref_expand": True, "choose_from": "all",
            "math_expand": True, "math_chars": "strict", "window": 2, "position_cutoff": 150,
        }
        or SCORER_VERSION != manifest["scorer_version"] or SCORER_VERSION != verification["scorer_version"]
    ):
        raise ValueError("Test cohort, drafts, historical policy or scorer differs from the freeze")
    return ids, indexed(list(map(json.loads, raw.splitlines())), ids)


def request_bytes(requests):
    return "".join(map(line, requests)).encode("utf-8")


def api_usd(usage):
    return sum(usage.get(key, 0) * rate for key, rate in API_RATES.items()) / 1_000_000


def estimate(api_requests, n):
    dev_transport = read(ROOT / "results/rq6_judge_pilot_dev/api_transport_check.json")
    external = read(ROOT / "results/rq6_processbench/judge_receipt.json")
    dev = read(ROOT / "results/rq6_refine_dev/plan_judge.json")
    mask_count = passes = 0
    for record in dev["records"]:
        masks = {tuple(record["arms"][name]) for name in ARMS if record["arms"][name]}
        mask_count += len(masks)
        passes += sum(min(len(mask), 64) for mask in masks)
    projected_passes = round(passes * n / len(dev["records"]))
    projected_seconds = projected_passes * SECONDS_PER_PASS
    scenarios = [api_usd(r["usage"]) * api_requests / r["validated_predictions"] for r in (dev_transport, external)]
    return {
        "api_requests": api_requests,
        "api_standard_usd": round(scenarios[0], 2),
        "api_processbench_proxy_usd": round(scenarios[1], 2),
        "api_approval_reserve_usd": round(max(scenarios) * 1.5 + 0.005, 2),
        "modal_dev_distinct_masks": mask_count,
        "modal_projected_forward_passes": projected_passes,
        "modal_projected_seconds": round(projected_seconds),
        "modal_usd_per_second": MODAL_USD_PER_SECOND,
        "modal_estimated_usd": round(projected_seconds * MODAL_USD_PER_SECOND, 2),
        "modal_projected_reserve_usd": cost_for(projected_passes, 1.5)["budget_check_usd"],
        "draft_count": n,
    }


def check_approval(approval, expected_hashes, key, reserve):
    limit = approval.get(key)
    date.fromisoformat(approval.get("approved_at", ""))
    if (not str(approval.get("approver") or "").strip()
            or any(approval.get(k) != value for k, value in expected_hashes.items())
            or type(limit) not in (int, float) or not np.isfinite(limit) or limit < reserve):
        raise ValueError(f"Team approval must bind the frozen inputs and cover the {key} reserve")


def preflight(path, work):
    commit = freeze_sha()
    ids, drafts = frozen_drafts(path)
    requests = [request_row(drafts[pid]) for pid in ids]
    payload = request_bytes(requests)
    work.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(work, 0o700)
    files = {"requests.jsonl": payload}
    if digest(BASELINE / "per_problem.jsonl") != SPECREF_SHA:
        raise ValueError("Saved S64 SpecRef file differs from the frozen test baseline")
    metadata = {"freeze_commit": commit, "drafts_sha256": DRAFT_SHA, "ids_sha256": ID_SHA,
                "historical_specref_sha256": SPECREF_SHA,
                "requests_sha256": sha(payload), "phi_revision": PHI_REVISION,
                "llada_revision": LLADA_REVISION, "scorer": SCORER_VERSION,
                **estimate(sum(bool(row["input"]["lines"]) for row in requests), len(ids))}
    files["preflight.json"] = (json.dumps(metadata, indent=2) + "\n").encode()
    for name, content in files.items():
        destination = work / name
        if not destination.exists():
            with destination.open("xb") as stream:
                stream.write(content)
        elif destination.read_bytes() != content:
            raise ValueError(f"Existing {name} differs")
    return requests, metadata


def judge_record(client, row, private, schema):
    ident = row["id"]
    lineage = request_lineage(row)
    out = private / f"{ident}.json"
    if out.exists():
        saved = read(out)
        if any(saved.get(key) != value for key, value in lineage.items()):
            raise ValueError(f"Prediction lineage differs on {ident}")
        return saved
    request = row["input"]
    saved = {**lineage, "disposition": "empty", "prediction": None, "seconds": 0.0}
    if request["lines"]:
        try:
            (private / f"{ident}.attempt").touch(exist_ok=False)
        except FileExistsError:
            saved["disposition"] = "interrupted"
        else:
            started = time.monotonic()
            response = None
            try:
                response = request_prediction(client, request, schema)
            except Exception as exc:
                saved.update(disposition="request_failed", error_type=type(exc).__name__)
            saved["seconds"] = time.monotonic() - started
            if response is not None:
                saved["model_returned"] = response.model
                usage = response.usage
                if usage is not None:
                    saved["usage"] = {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
                                      "reasoning_tokens": getattr(usage.output_tokens_details, "reasoning_tokens", 0) or 0}
                saved["disposition"] = "malformed"
                if response.status == "completed" and all(item.type in {"reasoning", "message"} for item in response.output):
                    try:
                        answer = json.loads(response.output_text)
                        if not isinstance(answer, dict):
                            raise ValueError("Prediction is not an object")
                        check_answer(answer, request)
                    except (ValueError, TypeError, KeyError):
                        pass
                    else:
                        saved.update(disposition="valid", prediction=answer)
    # Publish a complete record atomically without replacing an existing prediction.
    with tempfile.NamedTemporaryFile(mode="w", dir=private, delete=False) as stream:
        json.dump(saved, stream, ensure_ascii=False, allow_nan=False)
    try:
        os.link(stream.name, out)
    finally:
        Path(stream.name).unlink()
    return saved


def sealed_records(requests, private):
    raw, records = [], []
    for row in requests:
        content = (private / f"{row['id']}.json").read_bytes()
        raw.append(content)
        record = json.loads(content)
        if any(record.get(key) != value for key, value in request_lineage(row).items()):
            raise ValueError("Prediction lineage differs from the request")
        if record.get("model_returned", MODEL) != MODEL:
            raise ValueError("Returned judge model differs from the frozen model")
        if record["disposition"] == "valid":
            check_answer(record["prediction"], row["input"])
        elif record["prediction"] is not None:
            raise ValueError("A failed or empty request contains a prediction")
        records.append(record)
    timed_requests = [r["seconds"] for r in records if r["seconds"] > 0]
    usage = {key: sum(r.get("usage", {}).get(key, 0) for r in records)
             for key in (*API_RATES, "reasoning_tokens")}
    summary = {
        "n": len(records), "requests_sha256": sha(request_bytes(requests)),
        "predictions_sha256": sha(b"".join(raw)),
        "status_counts": dict(Counter(r["prediction"]["status"] if r["prediction"] else r["disposition"] for r in records)),
        "usage": usage, "estimated_api_usd_from_reported_tokens": api_usd(usage),
        "request_seconds_total": sum(timed_requests),
        "timed_requests": len(timed_requests),
        "request_seconds_mean": sum(timed_requests) / len(timed_requests) if timed_requests else None,
        "attempts_without_reported_usage": sum(
            r["disposition"] != "empty" and "usage" not in r for r in records),
    }
    return summary, records


def receipt(requests, private):
    summary, _ = sealed_records(requests, private)
    return summary


def read_seal(requests, private, sealed):
    summary, records = sealed_records(requests, private)
    if summary != sealed:
        raise ValueError("Prediction seal does not match this cohort")
    return records


def judge(args):
    from openai import OpenAI

    requests, meta = preflight(args.drafts, args.work)
    check_approval(read(args.approval), {key: meta[key] for key in ("freeze_commit", "requests_sha256")},
                   "max_api_usd", meta["api_approval_reserve_usd"])
    private = args.work / "predictions"
    private.mkdir(mode=0o700, exist_ok=True)
    seal_path = args.work / "judge_seal.json"
    if seal_path.exists():
        read_seal(requests, private, read(seal_path))
        return
    client = OpenAI(api_key=api_key(args.env_file), max_retries=0, timeout=600)
    schema = read(SCHEMA)
    # Lock the whole invocation so a second launcher cannot mark active attempts as interrupted.
    with (args.work / "judge.lock").open("a") as lock:
        import fcntl

        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if seal_path.exists():
            read_seal(requests, private, read(seal_path))
            return
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda row: judge_record(client, row, private, schema), requests))
        write_json(seal_path, receipt(requests, private))


def mask_record(request, prediction, ranges, scores, suffix_fraction):
    response = prediction["prediction"]
    start = response["first_wrong_line_id"] if response and response["status"] == "localized" else None
    disposition = response["status"] if response else prediction["disposition"]
    if start is not None and not ranges.get(start):
        start, disposition = None, "unaligned"
    n = len(scores)
    finder = finder_arms("judge", start, [], ranges, scores)
    arms = {"judge_tail": finder["judge_tail"], "judge_tail_entropy": finder["judge_tail_entropy"],
            "fixed_suffix": fixed_suffix(n, suffix_fraction)}
    checked(arms, n)
    return {"id": request["id"], "draft_sha256": request["draft_sha256"], "draft_tokens": n,
            "judge_disposition": disposition, "arms": arms}


def build_records(drafts, requests, predictions, fraction):
    from transformers import AutoTokenizer

    from guide.refine import MODEL_ID, tokenize_draft

    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=LLADA_REVISION, local_files_only=True,
                                        trust_remote_code=True)
    records = []
    for req, pred in zip(requests, predictions, strict=True):
        pid = req["id"]
        draft = drafts[pid]
        packet = blind_draft(draft)
        _, tokens, spans = tokenize_draft(tok, draft["question"], draft["draft"])
        numbered = packet["lines"]
        groups = line_token_ids([(row["start"], row["end"]) for row in numbered], spans)
        ranges = {}
        for row, group in zip(numbered, groups, strict=True):
            if group and group != list(range(group[0], group[-1] + 1)):
                raise ValueError(f"Noncontiguous token alignment for {pid}")
            ranges[row["line_id"]] = [group[0], group[-1] + 1] if group else None
        scores = transfer_scores(draft["token_spans"], draft["entropy_norm"], spans)
        if len(scores) != len(tokens):
            raise ValueError(f"Token alignment mismatch for {pid}")
        records.append(mask_record(req, pred, ranges, scores, fraction))
    return records


def plan(args):
    if args.out.resolve().parent != args.work.resolve():
        raise ValueError("Store the mask plan beside its sealed judge records")
    requests, meta = preflight(args.drafts, args.work)
    _, drafts = frozen_drafts(args.drafts)
    seal_path = args.work / "judge_seal.json"
    sealed = read(seal_path)
    predictions = read_seal(requests, args.work / "predictions", sealed)
    fraction = load_config(CONFIG)["mask"]["fixed_suffix_fraction"]
    records = build_records(drafts, requests, predictions, fraction)
    masks = [mask for record in records for mask in {tuple(v) for v in record["arms"].values() if v}]
    passes = sum(min(len(mask), 64) for mask in masks)
    cost = {"distinct_masks": len(masks), **cost_for(passes, 1.5)}
    record = {
        "rq": "RQ6", "finder": "judge", "config": str(CONFIG.relative_to(ROOT)), "freeze_commit": meta["freeze_commit"],
        "requests_sha256": meta["requests_sha256"], "judge_seal_sha256": digest(seal_path),
        "judge_receipt": sealed, "source_sha256": {"drafts": DRAFT_SHA}, "llada_revision": LLADA_REVISION,
        "scorer": SCORER_VERSION, "steps": 64, "suffix_fraction": fraction, "pairs": PAIRS, "primary": PAIRS[0],
        "abstentions": sum(not r["arms"]["judge_tail"] for r in records), "records": records,
    }
    write_json(args.out, record)
    write_json(args.out.with_name(args.out.stem + "_cost.json"), cost)
    print(json.dumps(cost, indent=2))


def replay_plan(path, record, drafts_path):
    if (record["freeze_commit"] != freeze_sha() or record["source_sha256"]["drafts"] != DRAFT_SHA
            or record["llada_revision"] != LLADA_REVISION or record["scorer"] != SCORER_VERSION
            or record["finder"] != "judge" or record["steps"] != 64
            or record["suffix_fraction"] != load_config(CONFIG)["mask"]["fixed_suffix_fraction"]
            or record["pairs"] != list(map(list, PAIRS)) or record["primary"] != list(PAIRS[0])):
        raise ValueError("Mask plan differs from the frozen test policy")
    if drafts_path is None:
        raise ValueError("Supply --drafts to independently reproduce the test masks before launch")
    ids, drafts = frozen_drafts(drafts_path)
    records = indexed(record["records"], ids)
    work = path.parent
    seal_path = work / "judge_seal.json"
    request_file = work / "requests.jsonl"
    seal_bytes = seal_path.read_bytes()
    sealed = json.loads(seal_bytes)
    requests = [request_row(drafts[pid]) for pid in ids]
    expected_requests = request_bytes(requests)
    if (sha(seal_bytes) != record["judge_seal_sha256"] or sealed != record["judge_receipt"]
            or request_file.read_bytes() != expected_requests or sha(expected_requests) != record["requests_sha256"]):
        raise ValueError("The test plan must match the original draft inputs and sealed judge predictions")
    predictions = read_seal(requests, work / "predictions", sealed)
    rebuilt = build_records(drafts, requests, predictions, record["suffix_fraction"])
    if rebuilt != record["records"]:
        raise ValueError("The approved plan masks differ from the frozen policy replay")
    return sum(min(len(mask), 64) for row in records.values()
               for mask in {tuple(v) for v in row["arms"].values() if v})


def validate_plan(path, record, cost, approval, drafts_path):
    check_approval(approval, {"freeze_commit": record["freeze_commit"], "plan_sha256": digest(path),
                             "cost_sha256": digest(path.with_name(path.stem + "_cost.json")),
                             "judge_seal_sha256": record["judge_seal_sha256"]},
                   "max_usd", cost["budget_check_usd"])
    passes = replay_plan(path, record, drafts_path)
    if any(cost.get(k) != value for k, value in cost_for(passes, 1.5).items()):
        raise ValueError("Modal reserve does not match the frozen masks")


def historical(ids):
    manifest = read(BASELINE / "verification.json")
    raw = (BASELINE / "per_problem.jsonl").read_bytes()
    if (sha(raw) != SPECREF_SHA or SPECREF_SHA != manifest["per_problem_sha256"] or len(ids) != manifest["n"]
            or ids_sha256(ids) != ID_SHA or manifest["ids_sha256"] != ID_SHA
            or manifest["steps"] != 64 or manifest["seeds"] != [0]
            or manifest["scorer_version"] != SCORER_VERSION or manifest["drafts_sha256"] != DRAFT_SHA):
        raise ValueError("Historical SpecRef rows differ from the verified baseline")
    return indexed(list(map(json.loads, raw.splitlines())), ids)


def summarize_test(rows, records, old, pairs):
    ids = list(old)
    planned = indexed(records, ids)
    indexed(rows, ids)
    unique = Counter(forward_passes=0, seconds=0.0)
    for row in rows:
        pid = row["id"]
        masks = planned[pid]["arms"]
        if row["before"] != old[pid]["before"] or set(row["arms"]) != set(ARMS):
            raise ValueError(f"New result differs from verified baseline or policy on {pid}")
        distinct = {}
        for name in ARMS:
            mask, cell = tuple(masks[name]), row["arms"][name]
            share = len(mask) / planned[pid]["draft_tokens"] if mask else 0.0
            if (bool(mask) != cell["edited_draft"] or cell["masked_share"] != share
                    or cell["forward_passes"] != min(len(mask), 64) or cell["correct"] not in (0, 1)
                    or (not mask and cell["correct"] != row["before"])):
                raise ValueError(f"Unexpected edit, score or work count on {pid}")
            if mask:
                if distinct.setdefault(mask, cell) != cell:
                    raise ValueError(f"Identical masks returned different results on {pid}")
        if row["distinct_masks"] != len(distinct):
            raise ValueError(f"Unexpected number of distinct masks on {pid}")
        unique.update(forward_passes=sum(c["forward_passes"] for c in distinct.values()),
                      seconds=sum(c["seconds"] for c in distinct.values()))
        source = old[pid]
        saved_spec = {"correct": source["after"], "masked_share": source["masked_share"],
                      "edited_draft": bool(source["masked_share"]), "forward_passes": source["forward_passes"],
                      "seconds": source["seconds"]}
        unchanged = {"correct": row["before"], "masked_share": 0.0, "edited_draft": False,
                     "forward_passes": 0, "seconds": 0.0}
        row["arms"].update(specref=saved_spec, no_edit=unchanged,
                           judge_gated_specref=saved_spec.copy() if masks["judge_tail"] else unchanged.copy())
    metrics = summarize(rows, {}, pairs)
    # The bootstrap resamples paired problems within each link in the fix/break decomposition.
    before = np.array([row["before"] for row in rows])
    for a, b in pairs:
        delta = np.array([row["arms"][a]["correct"] - row["arms"][b]["correct"] for row in rows])
        contrast = metrics["paired"][f"{a}__vs__{b}"]
        contrast["paired_fix_ci95"] = bootstrap_ci(delta[before == 0]) if (before == 0).any() else None
        contrast["paired_break_ci95"] = bootstrap_ci(-delta[before == 1]) if (before == 1).any() else None
        after_a, after_b = (np.array([row["arms"][arm]["correct"] for row in rows]) for arm in (a, b))
        wrong, right = before == 0, before == 1
        contrast["fix_mcnemar"] = mcnemar_exact(after_a[wrong], after_b[wrong]) if wrong.any() else None
        contrast["break_mcnemar"] = mcnemar_exact(1 - after_a[right], 1 - after_b[right]) if right.any() else None
    n = len(rows)
    for arm in metrics["arms"].values():
        arm["seconds_per_problem"] = arm["seconds"] / n
        arm["forward_passes_per_problem"] = arm["forward_passes"] / n
    metrics["unique_new_inference"] = dict(unique)
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("preflight", "judge", "plan"):
        sub = commands.add_parser(name)
        sub.add_argument("--drafts", type=Path, required=True)
        sub.add_argument("--work", type=Path, required=True)
        if name == "judge":
            sub.add_argument("--approval", type=Path, required=True)
            sub.add_argument("--env-file", type=Path, required=True)
        if name == "plan":
            sub.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "preflight":
        _, meta = preflight(args.drafts, args.work)
        print(json.dumps(meta, indent=2))
    elif args.command == "judge":
        judge(args)
    else:
        plan(args)


if __name__ == "__main__":
    main()
