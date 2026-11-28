"""Plan T3-C on CPU and run one frozen benchmark, policy and seed at a time."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import time
from pathlib import Path
from statistics import fmean

import numpy as np
import yaml
from t3_freeze_code import sha

from guide import compute_log
from guide.code_prompt import EXTRACTION_VERSION
from guide.pipeline import _make_mask, problem_seed
from guide.refine import infill, tokenize_draft

FREEZE = Path("configs/t3_code_freeze.yaml")
RECEIPT = Path("results/t3_code_freeze/validation_masks_v3.json")
VALIDATION = Path("results/t3b_mbpp_validation")


def encode(value):
    return json.dumps(value, indent=2, allow_nan=False) + "\n"


def fingerprint(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def checked_shards(directory, hashes):
    drafts, edits = {}, {}
    for name, expected in sorted(hashes.items()):
        path = directory / name
        if sha(path) != expected:
            raise ValueError(f"Archived shard hash mismatch: {path}")
        shard = read(path)
        for key, target in (("drafts", drafts), ("edits", edits)):
            for row in shard[key]:
                if row["id"] in target:
                    raise ValueError(f"Duplicate {key} ID: {row['id']}")
                target[row["id"]] = row
    return drafts, edits


def heldout(benchmark, settings):
    directory = Path("results") / f"t3b_{benchmark}_specref_cut_test"
    launch_path = directory / "launch.json"
    summary = read(directory / "base_summary.json")
    launch = read(launch_path)
    data = settings["data"][benchmark]
    cfg = launch["config"]
    if (summary["launch_sha256"] != sha(launch_path) or launch["benchmark"] != benchmark
            or launch["split"] != data["split"] or launch["dataset_revision"] != data["revision"]
            or cfg["draft"] != settings["draft"] or cfg["refine"] != settings["refine"]
            or cfg["mask"] != settings["policies"]["specref"]["mask"]):
        raise ValueError(f"Baseline settings differ from the freeze for {benchmark}")
    hashes = {f"shard_{item['shard']}.json": item["sha256"] for item in summary["shards"]}
    drafts, edits = checked_shards(directory, hashes)
    ids = launch["ids"]
    if len(ids) != data["n"] or sorted(ids) != sorted(drafts) or sorted(ids) != sorted(edits):
        raise ValueError(f"Invalid frozen cohort for {benchmark}")
    rows = [drafts[key] for key in ids]
    return rows, {"ids": ids, "drafts_sha256": fingerprint(rows), "baseline_shards": hashes,
                  "baseline_launch_sha256": sha(launch_path)}


def make_mask(tokenizer, row, arm):
    _, ids, spans = tokenize_draft(tokenizer, row["prompt"], row["draft"])
    spans_phi, entropy = row["token_spans"], row["entropy_norm"]
    if len(spans_phi) != len(entropy) or not np.isfinite(entropy).all():
        raise ValueError(f"Invalid cached entropy for {row['id']}")
    seed = problem_seed(arm["seed"], row["id"])
    hide, strength, counts = _make_mask(
        arm["mask"], spans_phi, entropy, spans,
        [row["draft"][a:b] for a, b in spans], np.random.default_rng(seed),
    )
    if len(hide) != len(ids) or (strength is not None and not np.array_equal(hide, strength > 0)):
        raise ValueError(f"Invalid editable mask for {row['id']}")
    return hide, strength, counts, seed


def preflight():
    from transformers import AutoTokenizer

    from guide.code_draft import cut_cached_draft

    freeze = yaml.safe_load(FREEZE.read_text())
    receipt = read(RECEIPT)
    if (receipt["extraction"] != EXTRACTION_VERSION or freeze["draft"]["extraction"] != EXTRACTION_VERSION
            or receipt["freeze_config_sha256"] != sha(FREEZE)
            or receipt["validation_launch_sha256"] != sha(VALIDATION / "launch.json")
            or receipt["split"] != "mbpp-validation" or receipt["arena"] != freeze["comparison"]["arena"]
            or receipt["target"] != freeze["comparison"]["target_share"]):
        raise ValueError("The v3 receipt differs from the frozen validation inputs")
    arms = []
    for name, policy in freeze["policies"].items():
        resolved = receipt["policies"][name]
        mask = resolved["mask"]
        if (resolved["seeds"] != policy["seeds"] or mask.keys() != policy["mask"].keys()
                or any(mask[k] != v for k, v in policy["mask"].items() if v != "auto")
                or "auto" in mask.values()):
            raise ValueError(f"Receipt changed policy {name}")
        if name == "specref":
            continue
        if name == "specref_tail_off":
            if mask != {**freeze["policies"]["specref"]["mask"], "position_cutoff": None}:
                raise ValueError("Tail diagnostic changed more than the cutoff")
        elif (mask["specref_expand"] or
              abs(resolved["validation_expected_share_nonempty"] - receipt["target"])
              > freeze["comparison"]["validation_share_tolerance"]):
            raise ValueError(f"Invalid selective calibration for {name}")
        arms.extend({"policy": name, "seed": seed, "mask": mask} for seed in resolved["seeds"])

    drafts, baseline_edits = checked_shards(VALIDATION, receipt["validation_shards_sha256"])
    ids = read(VALIDATION / "launch.json")["ids"]
    if len(ids) != receipt["n"] or sorted(ids) != sorted(drafts) or sorted(ids) != sorted(baseline_edits):
        raise ValueError("Invalid validation cohort")
    phi = AutoTokenizer.from_pretrained(freeze["draft"]["model"], revision=freeze["draft"]["revision"],
                                        local_files_only=True)
    refine = freeze["refine"]
    tokenizer = AutoTokenizer.from_pretrained(refine["model"], revision=refine["revision"],
                                              local_files_only=True, trust_remote_code=True)
    rows = [cut_cached_draft(drafts[key], phi) for key in ids]
    if sum(row["draft"] != drafts[row["id"]]["draft"] for row in rows) != receipt["cut_drafts"]:
        raise ValueError("Validation cuts differ from the receipt")
    for arm in arms:
        budgets, touches, passes = [], [], []
        for row in rows:
            hide, strength, counts, _ = make_mask(tokenizer, row, arm)
            tokens = counts["tokens"] or 1
            budgets.append((counts["hidden"] if strength is None else float(strength.sum())) / tokens)
            touches.append(counts["hidden"] / tokens)
            passes.append(min(refine["steps"], int(hide.sum())))
        arm["validation"] = {"mean_budget": fmean(budgets), "mean_touched_share": fmean(touches),
                             "mean_forward_passes": fmean(passes)}
        if (arm["policy"] != "specref_tail_off"
                and abs(arm["validation"]["mean_budget"] - receipt["target"])
                > freeze["comparison"]["validation_share_tolerance"]):
            raise ValueError(f"Realized validation budget out of tolerance: {arm['policy']} seed {arm['seed']}")
    cohorts = {name: heldout(name, freeze)[1] for name in freeze["data"]}
    seconds_per_pass = (sum(row["refine_seconds"] for row in baseline_edits.values())
                        / sum(row["forward_passes"] for row in baseline_edits.values()))
    estimate = (sum(len(cohort["ids"]) for cohort in cohorts.values()) * seconds_per_pass
                * sum(arm["validation"]["mean_forward_passes"] for arm in arms))
    implementation = ("scripts/t3c.py", "scripts/run.py", "src/guide/align.py", "src/guide/code_draft.py",
                      "src/guide/code_prompt.py", "src/guide/mask.py", "src/guide/pipeline.py", "src/guide/refine.py")
    return {"task": "T3-C", "final": False, "freeze_sha256": sha(FREEZE), "receipt_sha256": sha(RECEIPT),
            "implementation_sha256": {path: sha(Path(path)) for path in implementation},
            "settings": freeze, "cohorts": cohorts, "arms": arms,
            "estimated_l40s_decode_seconds": estimate}


def run(args, platform, gpu):
    """Run or resume one arm through scripts/run.py, with compute logging."""
    manifest = read(args.t3c_manifest)
    if manifest != preflight():
        raise ValueError("Run manifest differs from the replayed preflight")
    arm, = [arm for arm in manifest["arms"] if (arm["policy"], arm["seed"]) == (args.policy, args.seed)]
    rows, cohort = heldout(args.benchmark, manifest["settings"])
    if cohort != manifest["cohorts"][args.benchmark]:
        raise ValueError("The frozen draft cohort changed")
    run_name = f"t3c_{args.benchmark}_{args.policy}_s{args.seed}"
    directory = Path(args.results or "results") / run_name
    directory.mkdir(parents=True, exist_ok=True)
    binding = {"plan_sha256": fingerprint(manifest), "benchmark": args.benchmark,
               "policy": args.policy, "seed": args.seed, "platform": platform, "gpu": gpu}
    with (directory / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        launch = directory / "launch.json"
        if launch.exists() and read(launch) != binding:
            raise ValueError("Existing checkpoints belong to a different run")
        if not launch.exists():
            write_atomic(launch, binding)
        pending = []
        for index, row in enumerate(rows):
            path = directory / f"shard_{index:04d}.json"
            if path.exists():
                saved = read(path)
                if (saved["binding"] != binding or saved["draft_sha256"] != fingerprint(row)
                        or saved["edit"]["id"] != row["id"]):
                    raise ValueError(f"Invalid checkpoint {path}")
            else:
                pending.append((path, row))
        if not pending:
            return directory
        import torch
        from huggingface_hub import snapshot_download
        from transformers import AutoModel, AutoTokenizer

        if not torch.cuda.is_available():
            raise RuntimeError("T3-C refinement requires CUDA")
        started = time.monotonic()
        try:
            refine = manifest["settings"]["refine"]
            snapshot = Path(snapshot_download(refine["model"], revision=refine["revision"]))
            if snapshot.name != refine["revision"]:
                raise ValueError("LLaDA snapshot differs from the freeze")
            tokenizer = AutoTokenizer.from_pretrained(snapshot, trust_remote_code=True)
            model = AutoModel.from_pretrained(snapshot, trust_remote_code=True,
                                              torch_dtype=torch.bfloat16, device_map="auto").eval()
            for path, row in pending:
                tick = time.monotonic()
                hide, strength, counts, seed = make_mask(tokenizer, row, arm)
                stats = {"check_visible": True, "changed_tokens": 0}
                edited = row["draft"]
                if hide.any():
                    edited = infill(model, tokenizer, row["prompt"], edited, hide, refine["steps"], strength,
                                    temperature=refine["temperature"], seed=seed, stats=stats)
                    if stats["visible_verified"] + counts["hidden"] != counts["tokens"]:
                        raise ValueError(f"Visible-token verification failed on {row['id']}")
                edit = {"id": row["id"], "edit": edited, "counts": counts,
                        "forward_passes": stats.get("passes", 0), "changed_tokens": stats["changed_tokens"],
                        "refine_seconds": time.monotonic() - tick,
                        "mask_strength_sum": None if strength is None else float(strength.sum())}
                write_atomic(path, {"binding": binding, "draft_sha256": fingerprint(row), "edit": edit})
        finally:
            compute_log.append(platform, gpu, "refine", str(args.t3c_manifest), time.monotonic() - started,
                               run_name=run_name)
    return directory


def write_atomic(path, payload):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(encode(payload))
    temporary.replace(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    plan = preflight()
    if args.out.exists():
        if read(args.out) != plan:
            raise ValueError(f"Preflight differs from {args.out}")
    else:
        with args.out.open("x") as out:
            out.write(encode(plan))
