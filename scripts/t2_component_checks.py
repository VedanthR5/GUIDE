"""Check the RQ3 component masks on CPU before launch, then verify the downloaded dev runs.

Run from the project root with the frozen dev cache and LLaDA tokenizer available:
    python scripts/t2_component_checks.py --masks-only
    python scripts/t2_component_checks.py
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from t1_replication_checks import RESULTS, ROOT, digest, jsonl, verify_run
from transformers import AutoTokenizer

from guide import budgets
from guide.config import load_config
from guide.evaluate import mcnemar_exact
from guide.pipeline import _make_mask, cache_dir, ids_sha256, masked_view, run_ids
from guide.refine import MODEL_ID, tokenize_draft
from guide.results_index import load_outcomes

MATH, TAIL, FIXED = (f"decomp_{part}_only_dev" for part in ("math", "tail", "fixed"))
FULL = "decomp_specref_dev"


def read_result(name, filename):
    return json.loads((RESULTS / name / filename).read_text())


def check_masks(masks_only):
    names = (MATH, TAIL, FIXED)
    configs = {name: load_config(ROOT / "configs" / f"{name}.yaml") for name in names}
    cfg = configs[FIXED]
    rules = {name: budgets.resolve(config) for name, config in configs.items()}
    ids = run_ids(cfg)
    assert all(config["data"] == cfg["data"] and config["refine"] == cfg["refine"] for config in configs.values())
    assert cfg["data"]["split"] == "dev"
    ref = read_result(FULL, "verification.json")
    path = cache_dir(cfg) / "drafts.jsonl"
    assert digest(path) == ref["drafts_sha256"] and ids_sha256(ids) == ref["ids_sha256"]
    drafts = {r["id"]: r for r in jsonl(path)}
    runtime = read_result(FULL, "runtime.json")
    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=runtime["llada_revision"], trust_remote_code=True)
    saved = {name: {p["id"]: p for p in jsonl(RESULTS / name / "per_problem.jsonl")}
             for name in ((FIXED,) if masks_only else names)}
    shares = {name: [] for name in names}
    for pid in ids:
        d = drafts[pid]
        draft = d["draft"]
        _, _, spans = tokenize_draft(tok, d["question"], draft)
        texts = [draft[a:b] for a, b in spans]
        # Independent token-position definitions, including empty drafts and overlapping windows.
        centers = {i for i, text in enumerate(texts) if set(text).intersection("0123456789+-*/=×÷")}
        math = {j for i in centers for j in range(max(0, i - 2), min(len(spans), i + 3))}
        tail = set(range(150, len(spans)))
        for name, expected in zip(names, (math, tail, math | tail), strict=True):
            hide, _, counts = _make_mask(rules[name], d["token_spans"], d["entropy_norm"], spans, texts, None)
            assert set(np.flatnonzero(hide)) == expected, (name, pid)
            shares[name].append(len(expected) / len(spans) if spans else 0.0)
            if name in saved:
                row = saved[name][pid]
                assert row["counts"] == counts and row["masked_view"] == masked_view(draft, spans, hide), (name, pid)
    measurement = RESULTS / f"mask_shares_dev_n{len(ids)}_{cfg['data']['cache_tag']}.json"
    baseline = json.loads(measurement.read_text())
    means = {name: float(np.mean(values)) for name, values in shares.items()}
    for name, key in zip(names, ("math_window", "tail", "fixed_rules"), strict=True):
        assert abs(means[name] - baseline["shares"][key]["mean"]) < 1e-12, name
    return {"drafts": len(ids), "ids_sha256": ref["ids_sha256"], "drafts_sha256": ref["drafts_sha256"],
            "exact_component_positions_and_union": True, "saved_views_and_counts_checked": list(saved),
            "mean_shares": means}


def paired_outcomes():
    outcomes = {name: load_outcomes({"dir": RESULTS / name}) for name in (MATH, TAIL, FIXED, FULL)}
    reference = outcomes[FULL]
    ids = sorted(reference)
    before = np.array([reference[i][0] for i in ids])
    assert set(before) == {0, 1}
    after = {}
    for name, rows in outcomes.items():
        assert rows.keys() == reference.keys() and all(rows[i][0] == reference[i][0] for i in ids), name
        after[name] = np.array([rows[i][1] for i in ids])
        assert set(after[name]) <= {0, 1}
    comparisons = []
    for first, second in ((MATH, FIXED), (TAIL, FIXED), (MATH, TAIL)):
        a, b = after[first], after[second]
        comparisons.append({"first": first, "second": second,
                            "fixes": mcnemar_exact(a[before == 0], b[before == 0]),
                            "breaks": mcnemar_exact(1 - a[before == 1], 1 - b[before == 1])})
    return comparisons


def save_new_or_check(path, data):
    if path.exists():
        assert json.loads(path.read_text()) == data, f"Existing verification differs: {path}"
    else:
        with path.open("x") as f:
            f.write(json.dumps(data, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--masks-only", action="store_true")
    args = parser.parse_args()
    checks = check_masks(args.masks_only)
    if not args.masks_only:
        for name in (MATH, TAIL):
            verification, _ = verify_run(name, write=False)
            for key in ("ids_sha256", "drafts_sha256"):
                assert verification[key] == checks[key], name
            save_new_or_check(RESULTS / name / "verification.json", verification)
        checks["mcnemar"] = paired_outcomes()
        save_new_or_check(RESULTS / "t2_component_checks.json", checks)
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
