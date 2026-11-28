"""ProcessBench GSM8K for RQ6: prepare rows, then score finders on Phi-2 teacher-forced features.

    prepare   rows from the downloaded gsm8k.json (Qwen/ProcessBench), checked against the Phi-2 tokenizer
    evaluate  entropy, checker and routers at the frozen dev cutoffs, scored with ProcessBench's metric

The Phi-2 pass itself runs on Modal: `modal run modal_app.py::t5_processbench_features`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from guide.checker import check  # noqa: E402
from guide.finding import line_id  # noqa: E402
from guide.processbench import first_flagged_step, line_steps, processbench_scores, to_row  # noqa: E402
from guide.router import LineRouter, predict_router  # noqa: E402
from guide.router_data import line_features  # noqa: E402

PHI2_REVISION = "810d367871c1d460086d9f82db8696f2e0a0fcd0"
SOURCE_URL = "https://huggingface.co/datasets/Qwen/ProcessBench/resolve/main/gsm8k.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(args):
    from transformers import AutoTokenizer

    from guide.draft import _token_spans

    items = json.loads(args.source.read_text())
    rows = [to_row(item) for item in items]
    tok = AutoTokenizer.from_pretrained("microsoft/phi-2", revision=PHI2_REVISION, local_files_only=True)
    for row in rows:
        decoded, _ = _token_spans(tok, tok.encode(row["draft"], add_special_tokens=False))
        if decoded != row["draft"]:
            raise ValueError(f"Tokenizer round trip fails for {row['id']}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        stream.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    receipt = {"source": SOURCE_URL, "source_sha256": sha256(args.source), "license": "apache-2.0",
               "rows": len(rows), "erroneous": sum(r["label"] >= 0 for r in rows),
               "correct": sum(r["label"] < 0 for r in rows), "rows_sha256": sha256(args.out),
               "phi2_revision": PHI2_REVISION, "line_rule": "one line per step; newlines inside a step become spaces"}
    print(json.dumps(receipt, indent=2))
    if args.receipt:
        with args.receipt.open("x") as stream:
            stream.write(json.dumps(receipt, indent=2) + "\n")


def load_router(path: Path) -> LineRouter:
    with np.load(path, allow_pickle=False) as saved:
        metadata = json.loads(str(saved["metadata"]))
        if metadata["fit_split"] != "train":
            raise ValueError("Router must be fitted on train only")
        return LineRouter(tuple(metadata["feature_names"]), saved["hidden_mean"], saved["hidden_components"],
                          saved["mean"], saved["scale"], saved["weights"], float(saved["intercept"]))


def evaluate(args):
    rows = [json.loads(line) for line in args.features.read_text().splitlines()]
    calibration = json.loads(args.calibration.read_text())["thresholds"]
    routers = dict(spec.split("=", 1) for spec in args.router or [])
    predictions = {}
    with np.load(args.hidden, allow_pickle=False) as archive:
        hidden = {pid: archive[pid] for pid in archive.files}
    models = {name: load_router(Path(path)) for name, path in routers.items()}
    finders = {"checker": {}, "entropy_top1": {}, **{f"entropy@{r}": {} for r in calibration["entropy"]}}
    for name in models:
        finders[f"{name}_top1"] = {}
        for rate in calibration[name]:
            finders[f"{name}@{rate}"] = {}
    for row in rows:
        pid = row["id"]
        features = line_features(row)
        steps = line_steps(row)
        flags = [line_id(i) for i in check(row["draft"], row["question"]).flagged_lines]
        finders["checker"][pid] = first_flagged_step(flags, steps)

        def decide(scores, name, pid=pid, steps=steps):
            finders[f"{name}_top1"][pid] = steps[max(scores, key=lambda x: x[1])[0]] if scores else -1
            for rate, cut in calibration[name].items():
                finders[f"{name}@{rate}"][pid] = first_flagged_step([lid for lid, s in scores if s > cut], steps)

        decide([(f["line_id"], f["entropy_max"]) for f in features], "entropy")
        for name, model in models.items():
            scored = predict_router(model, row, hidden[pid] if model.hidden_components.size else None)
            decide([(p["line_id"], p["probability"]) for p in scored], name)
            predictions.setdefault(name, []).append({"id": pid, "line_predictions": scored})
    labels = [{"id": r["id"], "label": r["label"]} for r in rows]
    summary = {"rq": "RQ6", "benchmark": "ProcessBench GSM8K", "n": len(rows),
               "features_sha256": sha256(args.features), "hidden_sha256": sha256(args.hidden),
               "calibration_sha256": sha256(args.calibration),
               "router_model_sha256": {name: sha256(Path(path)) for name, path in routers.items()},
               "decision_rule": "first step with a line above the frozen dev cutoff; top1 always picks one step",
               "finders": {name: processbench_scores(labels, decided) for name, decided in finders.items()}}
    with args.out.open("x") as stream:
        stream.write(json.dumps(summary, indent=2) + "\n")
    if args.private_cases:
        with args.private_cases.open("x") as stream:
            for row in rows:
                stream.write(json.dumps({"id": row["id"], "label": row["label"],
                                         **{n: d[row["id"]] for n, d in finders.items()}}) + "\n")
    for name, s in summary["finders"].items():
        print(f"{name:34s} erroneous {s['erroneous']['k']}/{s['erroneous']['n']} "
              f"correct {s['correct']['k']}/{s['correct']['n']} F1 {s['f1']:.3f}")


def judge(args):
    """Score the frozen judge with ProcessBench's metric and pair it with saved finder decisions."""
    from guide.evaluate import mcnemar_exact

    rows = [json.loads(line) for line in args.features.read_text().splitlines()]
    decided, statuses = {}, {}
    for row in rows:
        record = json.loads((args.judge_dir / f"{row['id']}.json").read_text())
        if record["draft_sha256"] != hashlib.sha256(row["draft"].encode()).hexdigest():
            raise ValueError(f"Judge record does not match the solution text for {row['id']}")
        prediction = record["prediction"]
        statuses[prediction["status"]] = statuses.get(prediction["status"], 0) + 1
        line = prediction["first_wrong_line_id"] if prediction["status"] == "localized" else None
        decided[row["id"]] = first_flagged_step([line] if line else [], line_steps(row))
    labels = [{"id": r["id"], "label": r["label"]} for r in rows]
    cases = {c["id"]: c for path in args.cases for c in map(json.loads, path.read_text().splitlines())}
    wrong = [r["id"] for r in rows if r["label"] >= 0]
    hit = np.array([decided[pid] == next(r["label"] for r in rows if r["id"] == pid) for pid in wrong], dtype=int)
    paired = {}
    for name in args.compare:
        other = np.array([cases[pid][name] == cases[pid]["label"] for pid in wrong], dtype=int)
        paired[name] = {"judge_only": int((hit & ~other.astype(bool)).sum()),
                        "other_only": int((other & ~hit.astype(bool)).sum()),
                        "mcnemar": mcnemar_exact(hit, other)}
    result = {"rq": "RQ6", "benchmark": "ProcessBench GSM8K", "n": len(rows),
              "judge_receipt_sha256": sha256(args.receipt), "judge_status": statuses,
              "judge": processbench_scores(labels, decided),
              "paired_exact_step_on_erroneous": paired}
    with args.out.open("x") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    jd = commands.add_parser("judge")
    jd.add_argument("--features", type=Path, required=True)
    jd.add_argument("--judge-dir", type=Path, required=True)
    jd.add_argument("--receipt", type=Path, required=True)
    jd.add_argument("--cases", type=Path, nargs="+", required=True, help="private cases from evaluate")
    jd.add_argument("--compare", nargs="+", default=[], help="finder names in the cases to pair with the judge")
    jd.add_argument("--out", type=Path, required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("--source", type=Path, required=True)
    prep.add_argument("--out", type=Path, required=True)
    prep.add_argument("--receipt", type=Path)
    ev = commands.add_parser("evaluate")
    ev.add_argument("--features", type=Path, required=True)
    ev.add_argument("--hidden", type=Path, required=True)
    ev.add_argument("--calibration", type=Path, required=True)
    ev.add_argument("--router", action="append", help="name=path to a fitted router .npz")
    ev.add_argument("--out", type=Path, required=True)
    ev.add_argument("--private-cases", type=Path)
    args = parser.parse_args()
    {"prepare": prepare, "evaluate": evaluate, "judge": judge}[args.command](args)


if __name__ == "__main__":
    main()
