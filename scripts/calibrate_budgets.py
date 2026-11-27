"""Calibrate every `auto` rule parameter in configs/*.yaml on cached dev drafts (CPU only).

    python scripts/calibrate_budgets.py            # writes configs/budgets_dev.yaml
    python scripts/calibrate_budgets.py --check    # list what would be calibrated, change nothing
    python scripts/calibrate_budgets.py --cache-tag t1_frozen_v2_cap384

Finds every config whose mask block has an `auto` parameter, groups them by arena, rule,
fixed-rule options, and target_share, and bisects the parameter so the mean masked share on
the dev subset hits the target (guide.budgets). Needs cached GSM8K dev drafts and LLaDA's
tokenizer. Calibrated dev configs must share their subset and cache tag. When omitted,
--cache-tag defaults to the one in those configs.
Calibration always uses dev, never test, so test runs reuse these frozen values.
If the drafts were made on Modal, first run: modal volume get guide-data cache/gsm8k_dev cache/
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide import budgets  # noqa: E402
from guide.align import transfer_scores  # noqa: E402
from guide.config import load_config  # noqa: E402
from guide.data import problem_ids  # noqa: E402
from guide.pipeline import cache_dir, ids_sha256  # noqa: E402

SKIP = {"base.yaml", "compute_prices.yaml", "compute_projection.yaml", "budgets_dev.yaml"}


def specs() -> tuple[dict[str, dict], set[tuple]]:
    out, subsets = {}, set()
    for path in sorted((ROOT / "configs").glob("*.yaml")):
        if path.name in SKIP:
            continue
        cfg = load_config(path)
        if not budgets.needs_calibration(cfg):
            continue
        d = cfg["data"]
        if d["split"] == "dev":
            subsets.add((d.get("limit"), d.get("subset_seed", 0), d.get("cache_tag")))
        key = budgets.budget_key(cfg["mask"], cfg["target_share"])
        spec = out.setdefault(key, {"rule": cfg["mask"], "target": cfg["target_share"], "configs": []})
        for opt in ("w", "math_chars", "window", "position_cutoff", "math_expand"):
            if spec["rule"].get(opt) != cfg["mask"].get(opt):
                raise SystemExit(f"error: {path.name} and {spec['configs'][0]} share budget {key} but differ in "
                                 f"mask.{opt}. Give them different targets or the same options.")
        spec["configs"].append(path.name)
    return out, subsets


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--cache", default="cache")
    ap.add_argument("--cache-tag", help="dev draft cache tag, inferred from the dev configs by default")
    args = ap.parse_args()
    todo, subsets = specs()
    if len(subsets) > 1:
        print(f"error: calibrated dev configs use different subsets or cache tags: {sorted(subsets, key=str)}")
        return 1
    limit, subset_seed, config_tag = next(iter(subsets)) if subsets else (None, 0, None)
    if subsets and args.cache_tag is not None and args.cache_tag != config_tag:
        print(f"error: cache tag {args.cache_tag!r} differs from the calibrated dev configs ({config_tag!r}).")
        return 1
    cache_tag = args.cache_tag or config_tag
    print(f"{len(todo)} budgets to calibrate on dev (limit={limit}, subset_seed={subset_seed}, cache_tag={cache_tag}):")
    for key, spec in todo.items():
        print(f"  {key}  <- {', '.join(spec['configs'])}")
    if args.check:
        return 0

    drafts_file = cache_dir({"data": {"dataset": "gsm8k", "split": "dev", "cache_tag": cache_tag},
                             "paths": {"cache": ROOT / args.cache}}) / "drafts.jsonl"
    if not drafts_file.exists():
        print(f"error: {drafts_file} not found. Draft the dev split first (configs/draft_gsm8k_dev.yaml).")
        return 1
    from transformers import AutoTokenizer

    from guide.refine import MODEL_ID, tokenize_draft

    ids = problem_ids("dev", limit, subset_seed)
    draft_bytes = drafts_file.read_bytes()
    by_id = {r["id"]: r for r in map(json.loads, draft_bytes.splitlines()) if r}
    missing = [i for i in ids if i not in by_id]
    if missing:
        print(f"error: {len(missing)} dev problems have no cached draft (first: {missing[0]}).")
        return 1
    tok = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True)
    prepared = []
    for i in ids:
        r = by_id[i]
        _, _, spans = tokenize_draft(tok, r["question"], r["draft"])
        prepared.append(budgets.Draft(transfer_scores(r["token_spans"], r["entropy_norm"], spans),
                                      [r["draft"][a:b] for a, b in spans]))
    table = {"meta": {"split": "dev", "n": len(ids), "limit": limit, "subset_seed": subset_seed,
                      "cache_tag": cache_tag, "drafts_sha256": hashlib.sha256(draft_bytes).hexdigest()[:12],
                      "ids_sha256": ids_sha256(ids), "date": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                      "note": "Generated by scripts/calibrate_budgets.py. Do not edit by hand."}}
    for key, spec in todo.items():
        table[key] = budgets.calibrate(prepared, spec["rule"], spec["target"])
        print(f"{key}: {table[key]}")
    budgets.DEFAULT_FILE.write_text(yaml.safe_dump(table, sort_keys=True))
    print(f"Wrote {budgets.DEFAULT_FILE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
