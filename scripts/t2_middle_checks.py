"""CPU verification for the T2 middle-budget Thresh and Soft experiments.

Run with --preflight before launching. The tokenizer uses the baseline revision.
"""
from __future__ import annotations

import argparse
import csv
import json
import random

import numpy as np
from t1_replication_checks import RESULTS, ROOT, digest, jsonl, paired, verify_run
from t2_component_checks import FULL, read_result, save_new_or_check
from transformers import AutoTokenizer

from guide import budgets
from guide.config import load_config
from guide.evaluate import mcnemar_exact
from guide.pipeline import _free_tokens, _make_mask, cache_dir, ids_sha256, masked_view, run_ids
from guide.refine import MODEL_ID, tokenize_draft
from guide.results_index import load_runs

ARENAS = {"Selective math": "m_sel_{}_30_dev", "All math hidden": "m_nm_{}_50_dev"}
NEW = [pattern.format(rule) for pattern in ARENAS.values() for rule in ("thresh", "soft")]


def replay(name, tok):
    cfg = load_config(ROOT / "configs" / f"{name}.yaml")
    assert cfg["data"]["split"] == "dev"
    ids = run_ids(cfg)
    ref = read_result(FULL, "verification.json")
    path = cache_dir(cfg) / "drafts.jsonl"
    assert ids_sha256(ids) == ref["ids_sha256"] and digest(path) == ref["drafts_sha256"]
    rule = budgets.resolve(cfg)
    drafts = {r["id"]: r for r in jsonl(path)}
    rows = {}
    for pid in ids:
        d = drafts[pid]
        _, _, spans = tokenize_draft(tok, d["question"], d["draft"])
        texts = [d["draft"][a:b] for a, b in spans]
        hide, strength, counts = _make_mask(rule, d["token_spans"], d["entropy_norm"], spans, texts, None)
        weights = hide if strength is None else strength
        free = _free_tokens(rule, texts, len(hide))
        rows[pid] = {
            "counts": counts, "masked_view": masked_view(d["draft"], spans, hide),
            "masked_share": float(weights.mean()) if spans else 0.0,
            "touched_share": float(hide.mean()) if spans else 0.0,
            "free_masked_share": float(weights[free].mean()) if free is not None and free.any() else None,
        }
    field = "free_masked_share" if budgets.arena(rule) == "non_math" else "masked_share"
    predicted = float(np.mean([r[field] for r in rows.values() if r[field] is not None]))
    assert abs(predicted - cfg["target_share"]) <= 0.01, name
    return {"predicted": predicted, "measure": field, "target": cfg["target_share"],
            "parameters": {k: rule[k] for k, v in cfg["mask"].items() if v == "auto"}}, rows


def changed_draft_tokens(source, edit):
    """Minimum-edit alignment. On ties retain as many original draft tokens as possible.

    A replacement or deletion changes a draft token. Insertions have no draft token.
    Each cell stores (total unit-cost Levenshtein edits, changed original tokens).
    """
    if source == edit:
        return 0
    prev = [(j, 0) for j in range(len(edit) + 1)]
    for i, token in enumerate(source, start=1):
        row = [(i, i)]
        for j, other in enumerate(edit, start=1):
            if token == other:
                row.append(prev[j - 1])
            else:
                diagonal, above, left = prev[j - 1], prev[j], row[-1]
                row.append(min((diagonal[0] + 1, diagonal[1] + 1),
                               (above[0] + 1, above[1] + 1), (left[0] + 1, left[1])))
        prev = row
    return prev[-1][1]


def audit_run(tok, verification, loaded):
    shares, changed_total, tokens_total = [], 0, 0
    for p in loaded["pp"]:
        text = loaded["drafts"][p["id"]]["draft"]
        source, edit = tok([text, p["edited"]], add_special_tokens=False).input_ids
        assert len(source) == p["counts"]["tokens"] and len(p["seed_edits"]) == 1
        changed = changed_draft_tokens(source, edit)
        shares.append(changed / len(source) if source else 0.0)
        changed_total += changed
        tokens_total += len(source)
    return {"mean_strength": verification["masked_share"],
            "touched_share": float(np.mean([p["touched_share"] for p in loaded["pp"]])),
            "forward_passes_mean": verification["forward_passes_mean"],
            "mean_changed_share": float(np.mean(shares)),
            "changed_draft_tokens": changed_total, "draft_tokens": tokens_total}


def counts_and_tests(records, baseline):
    assert [p["id"] for p in records] == [p["id"] for p in baseline]
    before = np.array([p["before"] for p in records])
    ref = np.array([p["after"] for p in baseline])
    assert np.array_equal(before, [p["before"] for p in baseline]) and set(ref) <= {0, 1}
    totals = {"correct": 0, "fixed": 0, "broken": 0}
    tests = {}
    seeds = [e["seed"] for e in records[0]["seed_edits"]]
    for index, seed in enumerate(seeds):
        after = np.array([p["seed_edits"][index]["correct"] for p in records])
        totals["correct"] += int(after.sum())
        totals["fixed"] += int(after[before == 0].sum())
        totals["broken"] += int((1 - after[before == 1]).sum())
        tests[str(seed)] = {"fix": mcnemar_exact(ref[before == 0], after[before == 0]),
                            "break": mcnemar_exact(1 - ref[before == 1], 1 - after[before == 1])}
    totals.update(n=len(records) * len(seeds), wrong=int((before == 0).sum()) * len(seeds),
                  right=int(before.sum()) * len(seeds))
    return totals, tests


def spot_check(loaded):
    rng = random.Random(10423)
    path = RESULTS / "t2_middle_spot_check.csv"
    sample, used = [], set()
    # One changed text per run plus a fifth from one of the Soft runs, with unique IDs.
    for name in [*NEW, rng.choice([n for n in NEW if "_soft_" in n])]:
        data = loaded[name]
        candidates = [p for p in data["pp"] if p["id"] not in used
                      and data["drafts"][p["id"]]["draft"] != p["edited"]]
        p = rng.choice(candidates)
        used.add(p["id"])
        d = data["drafts"][p["id"]]
        sample.append({"run_name": name, "id": p["id"], "question": d["question"], "gold": d["gold"],
                       "draft": d["draft"], "masked_view": p["masked_view"], "edited": p["edited"],
                       "before": p["before"], "after": p["seed_edits"][0]["correct"], "human_check": ""})
    if path.exists():
        with path.open(newline="") as f:
            existing = list(csv.DictReader(f))
        assert [{**r, "human_check": ""} for r in existing] == [
            {k: str(v) for k, v in r.items()} for r in sample]
        return
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(sample[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(sample)


def check_middle(preflight=False):
    revision = read_result(FULL, "runtime.json")["llada_revision"]
    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=revision, trust_remote_code=True)
    prediction, masks = {}, {}
    for name in NEW:
        prediction[name], masks[name] = replay(name, tok)
    if preflight:
        print(json.dumps(prediction, indent=2))
        return
    rows = {r["run_name"]: r for r in load_runs(RESULTS, ROOT / "docs/compute_log.csv")}
    ref = read_result(FULL, "verification.json")
    scorer = read_result(FULL, "manifest.json")["scorer_version"]
    loaded, report = {}, {}
    for arena, pattern in ARENAS.items():
        topk = pattern.format("topk")
        report[arena] = {}
        for rule in ("topk", "thresh", "graded", "soft", "random"):
            name = pattern.format(rule)
            if rule == "random" and name not in rows:
                continue
            v, data = verify_run(name, write=False, mask_replay=masks.get(name))
            loaded[name] = data
            assert all(v[k] == ref[k] for k in ("ids_sha256", "drafts_sha256"))
            assert v["scorer_version"] == scorer == "gsm8k-v3"
            assert v["eq1_verified"] and v["share_within_tolerance"]
            realized = v.get("free_masked_share", v["masked_share"])
            if name in NEW:
                runtime = read_result(name, "runtime.json")
                assert runtime["llada_snapshots_in_container_cache"] == [revision] == [runtime["llada_revision"]]
                assert runtime["run_git_sha"] == v["git_sha"]
                assert abs(realized - prediction[name]["predicted"]) < 1e-12
                save_new_or_check(RESULTS / name / "verification.json", v)
            counts, tests = counts_and_tests(data["pp"], loaded[topk]["pp"])
            entry = {"run": name, "counts": counts, "budget_share": realized,
                     "overall_strength": v["masked_share"], "seeds": v["seeds"]}
            if rule in ("topk", "thresh", "soft"):
                entry["audit"] = audit_run(tok, v, data)
            if name != topk:
                entry["difference"] = paired(name, topk, loaded, rows)
                entry["mcnemar_vs_topk"] = tests
            report[arena][rule] = entry
    spot_check(loaded)
    save_new_or_check(RESULTS / "t2_middle_checks.json",
                      {"prediction": prediction, "llada_revision": revision, "arenas": report})
    print("Verified both arenas, paired outcomes, Soft audits, and spot-check sample.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true")
    check_middle(preflight=parser.parse_args().preflight)
