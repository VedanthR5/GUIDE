"""Local CPU steps of the T5 draft-gates runs. Modal launches are in t5_gates/modal_app.py.

    python -m t5_gates.cli verify-inputs --dir <folder with the three draft files>
    python -m t5_gates.cli write-configs
    python -m t5_gates.cli freeze
    python -m t5_gates.cli score --set dev
    python -m t5_gates.cli replay --set dev
    python -m t5_gates.cli pin-check
    python -m t5_gates.cli score --set test
    python -m t5_gates.cli replay --set test
    python -m t5_gates.cli report --set dev|test

Remote outputs are copied into results/ first, for example
    modal volume get guide-data results/t5g_fit results/
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .common import DEV100_RUN, INPUT_FILES, RESULTS, ROOT, dump_json, rows, sha256_file

SPECREF_TRAIN = "t5g_specref_train500"
SPECREF_DEV400 = "t5g_specref_dev400"
SPECREF_S8_DEV = "t5g_specref_s8_dev500"
LINETAIL_DEV = "t5g_linetail_dev500"
SOFT_DEV = {"20": "t5g_soft_hint20_dev400", "50": "t5g_soft_hint50_dev400"}
SPECREF_PIN_TEST = "t5g_specref_pin_test100"
LINETAIL_TEST = "t5g_linetail_test1319"
EVAL = {"dev": "t5g_dev_eval", "test": "t5g_test_eval"}
FIT = RESULTS / "t5g_fit"


def per_problem(run: str) -> dict:
    return {r["id"]: r for r in rows(RESULTS / run / "per_problem.jsonl")}


def cmd_verify_inputs(folder: Path) -> dict:
    from .inputs import load_inputs
    out = {}
    for split, name in INPUT_FILES.items():
        path = Path(folder) / name
        drafts = load_inputs(path, split)
        out[split] = {"file": name, "sha256": sha256_file(path), "drafts": len(drafts),
                      "empty_drafts": sum(d["draft"] == "" for d in drafts)}
    dump_json(RESULTS / "t5g_inputs" / "verify.json", out)
    return out


def cmd_write_configs() -> list[str]:
    """SpecRef S=64 on train 500 and dev 400, SpecRef S=8 on all 500 dev drafts, and the pinned SpecRef S=64 check
    on 100 test drafts, as explicit ID lists."""
    import yaml

    from .common import CACHE_TAG
    from .inputs import dev400_ids, judge_requests, pin_check_ids
    from .refill import SPECREF_MASK
    specs = {SPECREF_TRAIN: ("train", sorted(judge_requests()), 64),
             SPECREF_DEV400: ("dev", dev400_ids(), 64),
             SPECREF_S8_DEV: ("dev", None, 8),
             SPECREF_PIN_TEST: ("test", pin_check_ids(), 64)}
    written = []
    for name, (split, ids, steps) in specs.items():
        data = {"split": split, "cache_tag": CACHE_TAG, **({"ids": ids} if ids else {})}
        cfg = {"stage": "refine", "run_name": name, "rq": "RQ6", "score": "entropy", "final": False,
               "data": data, "mask": dict(SPECREF_MASK), "refine": {"steps": steps}}
        path = ROOT / "configs" / f"{name}.yaml"
        header = "# T5 draft gates (docs/tasks/T5-draft-gates.md). Written by `python -m t5_gates.cli write-configs`.\n"
        path.write_text(header + yaml.safe_dump(cfg, sort_keys=False, width=120))
        written.append(str(path.relative_to(ROOT)))
    return written


def cmd_freeze() -> dict:
    from .fit import freeze
    from .launch import code_commit
    spec = per_problem(SPECREF_TRAIN)
    train_by_id = {pid: {"draft_correct": r["before"]} for pid, r in spec.items()}
    inputs = {split: v["sha256"] for split, v in json.loads((RESULTS / "t5g_inputs/verify.json").read_text()).items()}
    return freeze(FIT, RESULTS / SPECREF_TRAIN, train_by_id, inputs, code_commit())


def sources(which: str):
    """(sets, model scores, SpecRef S=64 rows, S=8 rows, line plus tail rows, Soft rows or None) for dev or test.
    Test follows the committed test plan: the saved SpecRef test runs, line plus tail, and no Soft hints."""
    if which == "dev":
        from .inputs import dev100_ids, dev400_ids
        preds = json.loads((FIT / "predictions_dev.json").read_text())
        s64 = {**per_problem(DEV100_RUN), **per_problem(SPECREF_DEV400)}
        s8 = per_problem(SPECREF_S8_DEV)
        linetail = {r["id"]: r for r in json.loads((RESULTS / LINETAIL_DEV / "rows.json").read_text())}
        soft = {level: per_problem(run) for level, run in SOFT_DEV.items()}
        return {"dev400": dev400_ids(), "dev100": dev100_ids()}, preds, s64, s8, linetail, soft
    if which == "test":
        from .common import TEST_RUNS
        from .inputs import saved_test_ids
        preds = json.loads((FIT / "predictions_test.json").read_text())
        s64, s8 = (per_problem(run) for run in TEST_RUNS)
        linetail = {r["id"]: r for r in json.loads((RESULTS / LINETAIL_TEST / "rows.json").read_text())}
        return {"test": saved_test_ids()}, preds, s64, s8, linetail, None
    raise ValueError(f"unknown set {which}")


def cmd_score(which: str) -> dict:
    from .score import score_set
    frozen = json.loads((FIT / "frozen.json").read_text())
    sets, preds, s64, s8, linetail, soft = sources(which)
    out = {"frozen_sha256": sha256_file(FIT / "frozen.json"), "sets": {}}
    for name, ids in sets.items():
        out["sets"][name] = score_set(ids, preds["gold"], s64, s8, preds, frozen, linetail,
                                      soft if name == "dev400" else None)
    summary_path = RESULTS / EVAL[which] / "summary.json"
    if summary_path.exists():
        previous = json.loads(summary_path.read_text())
        if previous.pop("final", False) is True and previous == out:
            out = {"final": True, **out}
    dump_json(summary_path, out)
    return out


def cmd_replay(which: str) -> dict:
    from .replay import replay
    return replay(RESULTS / EVAL[which] / "summary.json")


def cmd_report(which: str) -> dict:
    from .report import write_report
    return {"written": str(write_report(RESULTS / EVAL[which] / "summary.json", which).relative_to(ROOT))}


def cmd_pin_check() -> dict:
    """The pinned SpecRef S=64 check against the saved test run, draft by draft (see the card's Test plan)."""
    from .common import TEST_RUNS
    from .inputs import pin_check_ids
    from .score import compare_edits
    pinned = per_problem(SPECREF_PIN_TEST)
    ids = pin_check_ids()
    if sorted(pinned) != ids:
        raise ValueError("The pinned run does not cover exactly the check drafts")
    out = compare_edits(pinned, per_problem(TEST_RUNS[0]), ids)
    dump_json(RESULTS / SPECREF_PIN_TEST / "compare.json", out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify-inputs")
    v.add_argument("--dir", type=Path, required=True)
    sub.add_parser("write-configs")
    sub.add_parser("freeze")
    sub.add_parser("pin-check")
    for name in ("score", "replay", "report"):
        p = sub.add_parser(name)
        p.add_argument("--set", choices=["dev", "test"], required=True)
    a = ap.parse_args()
    if a.cmd == "verify-inputs":
        result = cmd_verify_inputs(a.dir)
    elif a.cmd == "write-configs":
        result = cmd_write_configs()
    elif a.cmd == "freeze":
        result = cmd_freeze()
    elif a.cmd == "pin-check":
        result = cmd_pin_check()
    elif a.cmd == "report":
        result = cmd_report(a.set)
    elif a.cmd == "score":
        result = {k: v for k, v in cmd_score(a.set).items() if k != "sets"} | {"written": True}
    else:
        result = cmd_replay(a.set)
    print(json.dumps(result, indent=2, default=str)[:4000])


if __name__ == "__main__":
    main()
