"""Replay the two RQ3 confirmation masks on the frozen dev cache without inference."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from t1_replication_checks import RESULTS, ROOT, digest, jsonl
from transformers import AutoTokenizer

from guide import budgets
from guide.answers import SCORER_VERSION
from guide.config import load_config
from guide.data import problem_ids
from guide.pipeline import _check_draft_cache, _make_mask, cache_dir, ids_sha256, masked_view, run_ids
from guide.refine import MODEL_ID, tokenize_draft

PILOT = ("decomp_fixed_only_dev", "decomp_count_entropy_dev")
ARMS = ("t2_confirm400_fixed_only_dev", "t2_confirm400_count_entropy_dev")
RECORD = RESULTS / "t2_confirm400_preregistration.json"
SOURCE_FILES = (
    "configs/base.yaml", "configs/compute_prices.yaml", "data/splits/gsm8k_splits.json", "modal_app.py",
    "src/guide/align.py", "src/guide/answers.py", "src/guide/budgets.py", "src/guide/compute_log.py",
    "src/guide/config.py", "src/guide/data.py", "src/guide/draft.py", "src/guide/evaluate.py",
    "src/guide/mask.py", "src/guide/pipeline.py", "src/guide/refine.py", "scripts/t2_confirm400_preflight.py",
)


def read_result(name: str, filename: str) -> dict:
    return json.loads((RESULTS / name / filename).read_text())


def config(name: str) -> dict:
    cfg = load_config(ROOT / f"configs/{name}.yaml")
    cfg["paths"]["cache"] = str(ROOT / "cache")
    return cfg


def full_ids_sha256(ids: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()


def frozen_inputs():
    dev_ids = problem_ids("dev")
    assert len(dev_ids) == len(set(dev_ids)) == 500
    pilot_ids = run_ids(config(PILOT[0]))
    assert len(pilot_ids) == len(set(pilot_ids)) == 100
    ids = [pid for pid in dev_ids if pid not in set(pilot_ids)]
    assert len(ids) == len(set(ids)) == 400
    assert set(ids).isdisjoint(pilot_ids) and set(ids) | set(pilot_ids) == set(dev_ids)

    configs = [config(name) for name in ARMS]
    assert configs[0]["data"] == configs[1]["data"]
    drafts_path = cache_dir(configs[0]) / "drafts.jsonl"
    settings_path, _ = _check_draft_cache(configs[0])
    drafts_hash = digest(drafts_path)
    revisions = set()
    for name, pilot, cfg in zip(ARMS, PILOT, configs, strict=True):
        old = config(pilot)
        with (RESULTS / pilot / "outcomes.csv").open() as f:
            saved_pilot_ids = [row["id"] for row in csv.DictReader(f)]
        manifest = read_result(pilot, "manifest.json")
        assert pilot_ids == saved_pilot_ids == run_ids(old)
        assert manifest["ids_sha256"] == ids_sha256(pilot_ids)
        assert drafts_hash.startswith(manifest["drafts_sha256"])
        assert drafts_hash == read_result(pilot, "verification.json")["drafts_sha256"]
        assert SCORER_VERSION == manifest["scorer_version"] == "gsm8k-v3"
        revisions.add(read_result(pilot, "runtime.json")["llada_revision"])

        assert run_ids(cfg) == ids and cfg["run_name"] == name
        assert cfg["stage"] == "refine" and cfg["rq"] == "RQ3" and cfg["data"]["split"] == "dev"
        assert cfg["final"] is False and cfg["target_share"] is None
        assert cfg["mask"] == old["mask"] and cfg["draft"] == old["draft"]
        assert cfg["refine"] == old["refine"] == {"steps": 64, "seeds": [0], "temperature": 0.0}
        assert cache_dir(cfg) == drafts_path.parent
    assert revisions == {read_result("decomp_specref_dev", "runtime.json")["llada_revision"]}
    revision = revisions.pop()
    all_drafts = jsonl(drafts_path)
    assert len(all_drafts) == len(dev_ids) and {row["id"] for row in all_drafts} == set(dev_ids)
    drafts = {row["id"]: row for row in all_drafts}

    paths = [
        *SOURCE_FILES,
        *(f"configs/{name}.yaml" for name in (*ARMS, *PILOT)),
        *(f"results/{name}/{filename}" for name in PILOT
          for filename in ("outcomes.csv", "manifest.json", "runtime.json", "verification.json")),
    ]
    record = {
        "run_names": list(ARMS),
        "split": "dev",
        "pilot_n": len(pilot_ids),
        "confirmation_n": len(ids),
        "cache_n": len(dev_ids),
        "overlap_n": len(set(ids) & set(pilot_ids)),
        "cache_tag": configs[0]["data"]["cache_tag"],
        "whole_cache_drafts_sha256": drafts_hash,
        "draft_settings_sha256": digest(settings_path),
        "pilot_ids_sha256": full_ids_sha256(pilot_ids),
        "confirmation_ids_sha256": full_ids_sha256(ids),
        "confirmation_ids_manifest_sha256": ids_sha256(ids),
        "full_dev_ids_sha256": full_ids_sha256(dev_ids),
        "model": MODEL_ID,
        "llada_revision": revision,
        "scorer_version": SCORER_VERSION,
        "source_sha256": {path: digest(ROOT / path) for path in paths},
    }
    return record, ids, drafts, [budgets.resolve(cfg) for cfg in configs]


def replay_masks(ids, drafts, rules, revision):
    tok = AutoTokenizer.from_pretrained(MODEL_ID, revision=revision, trust_remote_code=True)
    views = {name: {} for name in ARMS}
    overlaps = {}
    for pid in ids:
        row = drafts[pid]
        draft = row["draft"]
        _, _, spans = tokenize_draft(tok, row["question"], draft)
        texts = [draft[start:end] for start, end in spans]
        centers = (i for i, token in enumerate(texts) if set(token) & set("0123456789+-*/=×÷"))
        math = {j for i in centers for j in range(max(0, i - 2), min(len(spans), i + 3))}
        expected_fixed = math | set(range(150, len(spans)))
        positions = []
        for name, rule in zip(ARMS, rules, strict=True):
            mask, strength, counts = _make_mask(
                rule, row["token_spans"], row["entropy_norm"], spans, texts, None
            )
            assert strength is None and counts["fixed_rules"] == counts["hidden"] == len(expected_fixed), (name, pid)
            views[name][pid] = {"counts": counts, "masked_view": masked_view(draft, spans, mask)}
            positions.append(set(np.flatnonzero(mask)))
        fixed, entropy = positions
        assert fixed == expected_fixed and len(fixed) == len(entropy), pid
        overlaps[pid] = (len(fixed & entropy), len(fixed | entropy))
    return views, overlaps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remote-drafts", type=Path, help="Read-only download of the Modal drafts file")
    args = parser.parse_args()
    record, ids, drafts, rules = frozen_inputs()
    if args.remote_drafts:
        assert digest(args.remote_drafts) == record["whole_cache_drafts_sha256"]
    views, _ = replay_masks(ids, drafts, rules, record["llada_revision"])
    record["per_draft_equal_mask_counts_verified"] = len(ids)
    assert all(len(arm) == len(ids) for arm in views.values())
    if RECORD.exists():
        assert json.loads(RECORD.read_text()) == record
    else:
        assert args.remote_drafts, "Compare Modal's frozen cache before writing the preregistration"
        with RECORD.open("x") as out:
            out.write(json.dumps(record, indent=2) + "\n")
    print(f"{len(ids)} paired dev masks have equal counts and exclude all {record['pilot_n']} pilot IDs.")
    print(f"Frozen cache SHA-256 {record['whole_cache_drafts_sha256']}")
    print(f"LLaDA revision {record['llada_revision']}")


if __name__ == "__main__":
    main()
