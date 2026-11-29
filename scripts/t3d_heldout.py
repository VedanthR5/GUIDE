"""Materialize and execute the approved MBPP-only statement mask plan."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from t3_freeze_code import sha
from t3c import checked_shards, fingerprint, heldout, make_mask, read, write_atomic
from t3d_validation import refine_one

from guide.align import transfer_scores
from guide.code_data import load_code_problems
from guide.code_prompt import code_prompt
from guide.code_statement_mask import select_statements, statement_units
from guide.mask import fixed_count
from guide.refine import tokenize_draft

FREEZE = Path("results/t3d_mbpp_test_freeze/manifest.json")
APPROVAL = FREEZE.with_name("approval.json")
BASELINE = Path("results/t3b_mbpp_specref_cut_test")
TOPK = Path("results/t3c_mbpp_topk_s0")


def materialize():
    import json

    from transformers import AutoTokenizer

    freeze, approval = read(FREEZE), read(APPROVAL)
    if approval["manifest_sha256"] != sha(FREEZE) or approval["gpu_seconds"] != freeze["proposed_heldout_gpu_seconds"]:
        raise ValueError("Held-out approval differs from the proposed freeze")
    for source, expected in freeze["sources_sha256"].items():
        if sha(Path(source)) != expected:
            raise ValueError(f"Frozen T3-D source changed: {source}")
    settings = freeze["settings"]
    rows, cohort = heldout("mbpp", settings)
    if cohort != freeze["cohort"]:
        raise ValueError("MBPP cohort differs from the approved freeze")
    _, specref_edits = checked_shards(BASELINE, cohort["baseline_shards"])
    receipt = read(Path("results/t3_code_freeze/validation_masks_v3.json"))
    topk_launch = read(TOPK / "launch.json")
    if topk_launch["plan_sha256"] != fingerprint(read(Path(freeze["config"]["source_manifest"]))):
        raise ValueError("Saved TopK run differs from the frozen T3-C source")
    with (TOPK / "per_problem.jsonl").open() as source:
        topk = {item["edit"]["id"]: item for item in map(json.loads, source)}
    problems = {p.id: p for p in load_code_problems("mbpp", "test", settings_frozen=True)}
    if problems.keys() != set(cohort["ids"]):
        raise ValueError("Pinned MBPP test problems differ from the frozen cohort")
    refine = settings["refine"]
    tok = AutoTokenizer.from_pretrained(refine["model"], revision=refine["revision"],
                                        local_files_only=True, trust_remote_code=True)
    plans = []
    for row in rows:
        ident = row["id"]
        if row["prompt"] != code_prompt(problems[ident]):
            raise ValueError(f"MBPP prompt differs for {ident}")
        _, _, spans = tokenize_draft(tok, row["prompt"], row["draft"])
        scores = transfer_scores(row["token_spans"], row["entropy_norm"], spans)
        if not np.isfinite(scores).all() or len(row["entropy_norm"]) != len(row["token_spans"]):
            raise ValueError(f"Invalid cached entropy for {ident}")
        units, route = statement_units(problems[ident], row["draft"], spans)
        saved_topk = topk[ident]
        if saved_topk["binding"] != topk_launch or saved_topk["draft_sha256"] != fingerprint(row):
            raise ValueError(f"T3-C TopK checkpoint differs for {ident}")
        targets, reusable = {}, {}
        for target, old in (("specref", specref_edits[ident]), ("topk", saved_topk["edit"])):
            arm = {"seed": freeze["config"]["seed"], "mask": receipt["policies"][target]["mask"]}
            natural, _, counts, seed = make_mask(tok, row, arm)
            if old["counts"] != counts or old["forward_passes"] != min(refine["steps"], counts["hidden"]):
                raise ValueError(f"Existing {target} mask does not replay on {ident}")
            wanted = counts["hidden"]
            selected = np.flatnonzero(select_statements(units, scores, wanted)).tolist()
            control = np.flatnonzero(fixed_count(scores, len(selected), "topk", np.random.default_rng(seed))).tolist()
            if len(control) != len(selected) or len(selected) > wanted:
                raise ValueError(f"Invalid exact-count pair for {ident}")
            targets[target] = {"target": wanted, "actual": len(selected), "gap": wanted - len(selected),
                               "statement": selected, "entropy": control}
            if wanted:
                positions = tuple(np.flatnonzero(natural).tolist())
                reusable[positions] = {"mask": list(positions), "edit": old["edit"], "passes": old["forward_passes"],
                                       "reused_from": target}
        needed = {tuple(target[method]) for target in targets.values() for method in ("statement", "entropy")}
        plans.append({"id": ident, "tokens": len(spans), "eligible": sum(map(len, units)), "route": route,
                      "targets": targets, "reuse": [value for key, value in reusable.items() if key in needed]})
    return {"manifest_sha256": sha(FREEZE), "drafts_sha256": cohort["drafts_sha256"], "refine": refine,
            "seed": freeze["config"]["seed"], "drafts": rows, "per_problem": plans}


def execute_row(row, planned, staged, tokenizer, model):
    cache = {tuple(item["mask"]): item for item in planned["reuse"]}
    needs = {}
    for target in planned["targets"].values():
        for method in ("statement", "entropy"):
            positions = tuple(target[method])
            if positions not in cache and positions not in needs:
                needs[positions] = str(len(needs))
    pending = {name: {"statement": list(mask), "entropy": list(mask), "actual": len(mask)}
               for mask, name in needs.items()}
    result = refine_one(row, {**planned, "targets": pending}, staged["refine"], staged["seed"], tokenizer, model)
    cache.update({mask: result["arms"][f"{name}_statement"] for mask, name in needs.items()})
    outputs = {f"{target}_{method}": {**cache[tuple(pair[method])], "hidden": pair["actual"]}
               for target, pair in planned["targets"].items() for method in ("statement", "entropy")}
    return {**result, "source_sha256": fingerprint([row, planned]), "arms": outputs}


def execute(staged, directory, tokenizer, model, persist):
    if fingerprint(staged["drafts"]) != staged["drafts_sha256"]:
        raise ValueError("Held-out staging draft hash mismatch")
    directory.mkdir(parents=True, exist_ok=True)
    records = []
    for i, (row, planned) in enumerate(zip(staged["drafts"], staged["per_problem"], strict=True)):
        if row["id"] != planned["id"]:
            raise ValueError("Held-out row and mask IDs differ")
        path = directory / f"{i:03d}.json"
        if path.exists():
            result = read(path)
            if result["id"] != row["id"] or result["source_sha256"] != fingerprint([row, planned]):
                raise ValueError(f"Held-out checkpoint mismatch: {path}")
        else:
            result = execute_row(row, planned, staged, tokenizer, model)
            write_atomic(path, result)
            if (i + 1) % 8 == 0:
                persist()
        records.append(result)
    persist()
    return records
