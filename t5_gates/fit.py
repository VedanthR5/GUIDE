"""Fit every model on the 500 train drafts, set the cutoffs and write the frozen file.

Order (docs/tasks/T5-draft-gates.md, Runs 7-15): the two logistic line routers, the GRU and transformer line
routers, the logistic regression and trees gates, the GRU and transformer gates, then `freeze`, which needs the
SpecRef S=64 train run for the break-even cutoff.
"""
from __future__ import annotations

import json
import pickle
import time
from pathlib import Path

import numpy as np

from . import models as MD
from .common import (
    GATES,
    LINE_FIRE_RATE,
    LLADA_REVISION,
    PHI2_REVISION,
    PRIMARY_GATE,
    SEED,
    dump_json,
    folds_of,
    sha256_file,
    sha256_text,
)
from .inputs import arithmetic_verified, judge_predictions

LOGISTIC_ROUTERS = {
    "router": ({"include_checker": True, "pca_components": 32}, True),
    "entropy_router": ({"include_checker": False, "pca_components": 32,
                        "token_features": ("entropy_mean", "entropy_max")}, False),
}
SEQ_LINE_ROUTERS = ("gru_line", "transformer_line")
ALL_LINE_ROUTERS = (*LOGISTIC_ROUTERS, *SEQ_LINE_ROUTERS)


def load_cache(cache: Path) -> tuple[list[dict], dict]:
    from guide.draft import load_hidden
    drafts = [json.loads(line) for line in (Path(cache) / "drafts.jsonl").read_text().splitlines() if line.strip()]
    return sorted(drafts, key=lambda r: r["id"]), load_hidden(Path(cache) / "line_hidden.npz")


def setup(train: list[dict], hidden: dict) -> dict:
    """Train drafts with features and judge predictions, labels, targets and the shared 5 folds."""
    from guide.router_data import judge_training_labels
    feats = MD.LineFeatures()
    unscored = feats.screen(train)
    by_all = {r["id"]: r for r in train}
    preds = {pid: p["prediction"] for pid, p in judge_predictions().items()
             if pid in by_all and p["draft_sha256"] == sha256_text(by_all[pid]["draft"])}
    verified = arithmetic_verified(by_all)
    memo, label_errors = {}, {}

    def labels_for(row):
        if row["id"] not in memo:
            try:
                with feats.routed():
                    memo[row["id"]] = judge_training_labels(row, preds[row["id"]], verified.get(row["id"], set()))
            except ValueError as e:
                label_errors[row["id"]] = str(e)[:200]
                memo[row["id"]] = {lid: (1, 1.0) for lid in verified.get(row["id"], set())}
        return memo[row["id"]]
    kept = [r for r in train if feats.feats[r["id"]] is not None and r["id"] in preds]
    for r in kept:
        labels_for(r)
    ids = [r["id"] for r in kept]
    fold_of = {p: k for k, f in enumerate(folds_of(ids)) for p in f}
    by = {r["id"]: r for r in kept}
    y = np.array([1 - int(by[p]["draft_correct"]) for p in ids], float)
    targets = {p: preds[p]["first_wrong_line_id"] for p in ids
               if preds[p]["status"] == "localized" and labels_for(by[p]).get(preds[p]["first_wrong_line_id"]) == (1, 1.0)}
    return dict(train=kept, hidden=hidden, feats=feats, unscored=unscored, preds=preds,
                verified={p: v for p, v in verified.items() if p in by}, labels_for=labels_for, ids=ids,
                fold_of=fold_of, fidx=np.array([fold_of[p] for p in ids]), by=by, y=y, targets=targets,
                label_errors=label_errors)


def _top1(scored):
    return max(scored, key=lambda t: t[1])[0] if scored else None


def heldout_top1(S, oof_lines) -> int:
    """How often a router's top held-out line is the judge's first wrong line (a train-side check)."""
    return sum(_top1(oof_lines[p]) == t for p, t in S["targets"].items())


def _scored(feats, probs):
    return [[f["line_id"], float(p)] for f, p in zip(feats, probs)]


# ---------------------------------------------------------------- line routers
def fit_logistic_router(S, name, out: Path) -> dict:
    from guide.router import cross_validate_l2, fit_router, predict_router
    options, use_hidden = LOGISTIC_ROUTERS[name]
    t0 = time.time()
    ids, by, fold_of, ver, lf = S["ids"], S["by"], S["fold_of"], S["verified"], S["labels_for"]
    hid = S["hidden"] if use_hidden else None
    with S["feats"].routed():
        cv = cross_validate_l2(S["train"], ver, MD.L2_GRID, hidden=hid, labels_for=lf, **options)
        l2 = cv["best_l2"]
        oof = {}
        for k in range(5):
            tr = [by[p] for p in ids if fold_of[p] != k]
            m, _ = fit_router(tr, {p: v for p, v in ver.items() if fold_of[p] != k}, l2=l2, hidden=hid,
                              labels_for=lf, **options)
            for p in ids:
                if fold_of[p] == k:
                    oof[p] = [[s["line_id"], s["probability"]] for s in predict_router(m, by[p], hid[p] if hid else None)]
        full, stats = fit_router(S["train"], ver, l2=l2, hidden=hid, labels_for=lf, **options)
    with (out / f"{name}.pkl").open("wb") as f:
        pickle.dump(full, f)
    res = {"name": name, "l2": l2, "cv": {str(k): v for k, v in cv.items() if k != "best_l2"},
           "positive_lines": stats.get("positive_lines") if isinstance(stats, dict) else None,
           "heldout_top1": heldout_top1(S, oof), "targets": len(S["targets"]), "oof_lines": oof,
           "seconds": round(time.time() - t0, 1)}
    dump_json(out / f"{name}.json", res)
    return res


def fit_seq_line_router(S, arch, out: Path, device) -> dict:
    import torch
    name = f"{arch}_line"
    t0 = time.time()
    ids, by, lf, fidx, y, feats = S["ids"], S["by"], S["labels_for"], S["fidx"], S["y"], S["feats"]
    pca = MD.fit_pca(S["train"], S["hidden"], feats)
    Xs, mu, sd = MD.line_inputs(S["train"], S["hidden"], feats, pca)
    aux = [MD.line_targets(by[p], feats(by[p]), lf) for p in ids]
    results, nets_by, oof_by = {}, {}, {}
    for gi, (lr, dw) in enumerate(MD.SEQ_GRID):
        nets, losses, oof = [], [], {}
        for k in range(5):
            tr, va = np.where(fidx != k)[0], np.where(fidx == k)[0]
            net, best_loss = MD.train_line(arch, Xs, y, aux, tr, va, lr, dw, SEED + 10 * gi + k, device)
            nets.append(net)
            losses.append(best_loss)
            for j, probs in zip(va, MD.line_probs([net], Xs, va, device)):
                oof[ids[j]] = _scored(feats(by[ids[j]]), probs)
        key = json.dumps([lr, dw])
        results[key] = {"cv_weighted_line_logloss": float(np.mean(losses)), "heldout_top1": heldout_top1(S, oof)}
        nets_by[key], oof_by[key] = nets, oof
    best = min(results, key=lambda k: results[k]["cv_weighted_line_logloss"])
    torch.save({"arch": arch, "best": best, "states": [n.state_dict() for n in nets_by[best]], "mu": mu, "sd": sd,
                "pca": pca}, out / f"{name}.pt")
    res = {"name": name, "best": best, "grid": results, "heldout_top1": results[best]["heldout_top1"],
           "targets": len(S["targets"]), "oof_lines": oof_by[best], "seconds": round(time.time() - t0, 1)}
    dump_json(out / f"{name}.json", res)
    return res


# ---------------------------------------------------------------- gates
def fit_summary_gates(S, out: Path) -> dict:
    t0 = time.time()
    ids, by, y, fidx, feats = S["ids"], S["by"], S["y"], S["fidx"], S["feats"]
    methods = MD.common_methods([by[p] for p in ids])
    X = np.array([MD.summary(by[p], feats(by[p]), methods) for p in ids])
    res_all = {}
    for name, grid, fit, pred in (("logreg", MD.LOGREG_GRID, MD.fit_logreg, MD.pred_logreg),
                                  ("trees", MD.TREE_GRID, MD.fit_trees, MD.pred_trees)):
        best, losses, oof = MD.cv_select(X, y, fidx, grid, fit, pred)
        model = fit(X, y, best)
        with (out / f"{name}.pkl").open("wb") as f:
            pickle.dump({"model": model, "methods": methods, "best": best}, f)
        res = {"name": name, "best": best, "cv_logloss": losses, "oof_auroc": MD.auroc(y, oof),
               "oof_train": dict(zip(ids, oof.tolist())), "inputs": len(X[0]), "seconds": round(time.time() - t0, 1)}
        dump_json(out / f"{name}.json", res)
        res_all[name] = res
    return res_all


def fit_seq_gate(S, arch, out: Path, device) -> dict:
    import torch
    t0 = time.time()
    ids, by, lf, fidx, y, feats = S["ids"], S["by"], S["labels_for"], S["fidx"], S["y"], S["feats"]
    pca = MD.fit_pca(S["train"], S["hidden"], feats)
    Xs, mu, sd = MD.line_inputs(S["train"], S["hidden"], feats, pca)
    aux = [MD.line_targets(by[p], feats(by[p]), lf) for p in ids]
    results, nets_by = {}, {}
    for gi, (lr, aw) in enumerate(MD.SEQ_GRID):
        oof, nets, ep = np.zeros(len(ids)), [], []
        for k in range(5):
            tr, va = np.where(fidx != k)[0], np.where(fidx == k)[0]
            net, _, e = MD.train_gate(arch, Xs, y, aux, tr, va, lr, aw, SEED + 10 * gi + k, device)
            oof[va] = MD.predict([net], Xs, va, device)
            nets.append(net)
            ep.append(e)
        key = json.dumps([lr, aw])
        results[key] = {"oof_logloss": MD.logloss(y, oof), "oof_auroc": MD.auroc(y, oof), "epochs": ep, "oof": oof}
        nets_by[key] = nets
    best = min(results, key=lambda k: results[k]["oof_logloss"])
    torch.save({"arch": arch, "best": best, "states": [n.state_dict() for n in nets_by[best]], "mu": mu, "sd": sd,
                "pca": pca}, out / f"{arch}.pt")
    res = {"name": arch, "best": best,
           "grid": {k: {kk: vv for kk, vv in v.items() if kk != "oof"} for k, v in results.items()},
           "oof_auroc": results[best]["oof_auroc"], "oof_train": dict(zip(ids, results[best]["oof"].tolist())),
           "seconds": round(time.time() - t0, 1)}
    dump_json(out / f"{arch}.json", res)
    return res


def fit_all(train: list[dict], hidden: dict, out: Path, device: str) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    S = setup(train, hidden)
    for name in LOGISTIC_ROUTERS:
        fit_logistic_router(S, name, out)
    for arch in ("gru", "transformer"):
        fit_seq_line_router(S, arch, out, device)
    fit_summary_gates(S, out)
    for arch in ("gru", "transformer"):
        fit_seq_gate(S, arch, out, device)
    au = {g: json.loads((out / f"{g}.json").read_text())["oof_auroc"] for g in GATES}
    done = {"n_train": len(S["ids"]), "train_wrong": int(S["y"].sum()), "judge_targets": len(S["targets"]),
            "unscored": S["unscored"], "label_errors": S["label_errors"], "gate_oof_auroc": au,
            "device": device, "seconds": round(time.time() - t0, 1)}
    dump_json(out / "fit.json", done)
    return done


# ---------------------------------------------------------------- cutoffs and the frozen file
def break_even(specref_train_per_problem: list[dict]) -> dict:
    before = np.array([r["before"] for r in specref_train_per_problem], float)
    after = np.array([r["after"] for r in specref_train_per_problem], float)
    fix = float(after[before == 0].mean())
    brk = float(1 - after[before == 1].mean())
    return {"n": len(before), "fix_rate": fix, "break_rate": brk, "cutoff": brk / (fix + brk)}


def line_cutoffs(fit_dir: Path, train_by_id: dict) -> dict:
    from guide.finder_metrics import calibrate_threshold
    cuts = {}
    for name in ALL_LINE_ROUTERS:
        res = json.loads((Path(fit_dir) / f"{name}.json").read_text())
        maxima = [max((s for _, s in lines), default=float("-inf")) for p, lines in res["oof_lines"].items()
                  if train_by_id[p]["draft_correct"]]
        cuts[name] = calibrate_threshold(maxima, LINE_FIRE_RATE)
    return cuts


MODEL_FILES = ("router.pkl", "entropy_router.pkl", "gru_line.pt", "transformer_line.pt", "logreg.pkl", "trees.pkl",
               "gru.pt", "transformer.pt")


def freeze(fit_dir: Path, specref_train_dir: Path, train_by_id: dict, inputs_sha256: dict, code_commit: str) -> dict:
    fit_dir = Path(fit_dir)
    spec = [json.loads(line) for line in (Path(specref_train_dir) / "per_problem.jsonl").read_text().splitlines() if line]
    if {r["id"] for r in spec} != set(train_by_id):
        raise ValueError("The SpecRef train run does not cover exactly the 500 train drafts")
    be = break_even(spec)
    done = json.loads((fit_dir / "fit.json").read_text())
    frozen = {
        "card": "docs/tasks/T5-draft-gates.md", "code_commit": code_commit,
        "phi2_revision": PHI2_REVISION, "llada_revision": LLADA_REVISION, "inputs_sha256": inputs_sha256,
        "specref_train": be, "gate_cutoffs": {"break_even": be["cutoff"], "0.5": 0.5},
        "primary_gate": PRIMARY_GATE, "line_cutoffs_0.25": line_cutoffs(fit_dir, train_by_id),
        "gate_oof_auroc": done["gate_oof_auroc"], "unscored_train": done["unscored"],
        "vote_rule": ("majority of the extracted answers of the draft, SpecRef S=64 and SpecRef S=8, ignoring missing "
                      "answers. Without a majority, SpecRef S=64's answer, or the draft's if that is missing"),
        "model_sha256": {name: sha256_file(fit_dir / name) for name in MODEL_FILES},
        "fit_json_sha256": sha256_file(fit_dir / "fit.json"),
        "specref_train_per_problem_sha256": sha256_file(Path(specref_train_dir) / "per_problem.jsonl"),
    }
    dump_json(fit_dir / "frozen.json", frozen)
    return frozen


def check_frozen(fit_dir: Path, expected_sha256: str) -> dict:
    path = Path(fit_dir) / "frozen.json"
    if sha256_file(path) != expected_sha256:
        raise ValueError("frozen.json differs from the committed file")
    frozen = json.loads(path.read_text())
    for name, digest in frozen["model_sha256"].items():
        if sha256_file(Path(fit_dir) / name) != digest:
            raise ValueError(f"{name} differs from the frozen model")
    return frozen


# ---------------------------------------------------------------- scores on dev or test
def predict_split(fit_dir: Path, drafts: list[dict], hidden: dict, device: str) -> dict:
    """Gate scores (P(wrong)) and line scores for every draft. Unscored drafts get None, which every gate treats
    as above its cutoff, so they are always edited."""
    import torch

    from guide.router import predict_router
    fit_dir = Path(fit_dir)
    feats = MD.LineFeatures()
    unscored = feats.screen(drafts)
    ok = [r for r in drafts if feats.feats[r["id"]] is not None]
    out = {"unscored": unscored, "gold": {r["id"]: r["gold"] for r in drafts}, "gates": {}, "lines": {}}
    with feats.routed():
        for name, (_, use_hidden) in LOGISTIC_ROUTERS.items():
            with (fit_dir / f"{name}.pkl").open("rb") as f:
                router = pickle.load(f)
            out["lines"][name] = {r["id"]: [[s["line_id"], s["probability"]] for s in
                                            predict_router(router, r, hidden[r["id"]] if use_hidden else None)]
                                  for r in ok}

    def load_nets(name):
        ck = torch.load(fit_dir / f"{name}.pt", map_location=device, weights_only=False)
        nets = []
        for st in ck["states"]:
            net = MD.nets()[ck["arch"]]().to(device)
            net.load_state_dict(st)
            net.eval()
            nets.append(net)
        Xs = MD.scaled_inputs(ok, hidden, feats, ck["pca"], ck["mu"], ck["sd"])
        return nets, Xs
    for arch in ("gru", "transformer"):
        nets, Xs = load_nets(f"{arch}_line")
        probs = MD.line_probs(nets, Xs, np.arange(len(Xs)), device)
        out["lines"][f"{arch}_line"] = {r["id"]: _scored(feats(r), p) for r, p in zip(ok, probs)}
        nets, Xs = load_nets(arch)
        out["gates"][arch] = dict(zip([r["id"] for r in ok], MD.predict(nets, Xs, np.arange(len(Xs)), device).tolist()))
    for name, pred in (("logreg", MD.pred_logreg), ("trees", MD.pred_trees)):
        with (fit_dir / f"{name}.pkl").open("rb") as f:
            m = pickle.load(f)
        X = np.array([MD.summary(r, feats(r), m["methods"]) for r in ok])
        out["gates"][name] = dict(zip([r["id"] for r in ok], pred(m["model"], X).tolist()))
    for g in GATES:
        for pid in unscored:
            out["gates"][g][pid] = None
    return out
