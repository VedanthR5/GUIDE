"""Modal entry points for the T5 draft-gates runs (docs/tasks/T5-draft-gates.md, Runs).

Every launch goes through `launch`, which refuses to start without an approval file (see t5_gates/launch.py):

    python -m t5_gates.launch plan <kind> --run-name <name> --args '<json>' --seconds <estimate>
    # write results/<name>/approval.json, commit the plan and approval
    modal run t5_gates/modal_app.py::launch --run-name <name>

The image pins the same libraries as the repository's modal_app.py and adds scipy and scikit-learn for the fits.
Phi-2 and LLaDA load at pinned revisions. Shared files (`modal_app.py`, `src/guide/*`) are used, never edited.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
HF_ENV = {"HF_HOME": "/vol/t5g_hf", "HF_HUB_DISABLE_XET": "1"}

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("torch==2.4.1", "transformers==4.46.3", "accelerate==1.1.1", "bitsandbytes==0.44.1",
                 "datasets==3.1.0", "pyyaml", "numpy<2.1", "pandas", "scipy", "scikit-learn")
    .env({**HF_ENV, "PYTHONPATH": "/root/guide_src:/root"})
    .add_local_dir(ROOT / "src", "/root/guide_src")
    .add_local_dir(ROOT / "configs", "/root/configs")
    .add_local_dir(ROOT / "data", "/root/data")
    .add_local_dir(ROOT / "t5_gates", "/root/t5_gates")
)
volume = modal.Volume.from_name("guide-data", create_if_missing=True)
app = modal.App("guide-t5-gates", image=image)
SECRETS = [modal.Secret.from_name("huggingface")]
GPU_KW = dict(gpu="L40S", cpu=4, memory=32 * 1024, volumes={"/vol": volume}, secrets=SECRETS, timeout=4 * 3600)
CPU_KW = dict(cpu=4, memory=16 * 1024, volumes={"/vol": volume}, secrets=SECRETS, timeout=3600)
INPUTS = Path("/vol/inputs/drafts")
CACHE = Path("/vol/cache")
OUT = Path("/vol/results")


def _cache(split: str) -> Path:
    from t5_gates.common import CACHE_TAG
    return CACHE / f"gsm8k_{split}_{CACHE_TAG}"


def _check_input(split: str, expected_sha256: str) -> Path:
    from t5_gates.common import INPUT_FILES, sha256_file
    path = INPUTS / INPUT_FILES[split]
    if sha256_file(path) != expected_sha256:
        raise ValueError(f"{path} differs from the planned input")
    return path


@app.function(**CPU_KW)
def prepare_assets(args: dict) -> dict:
    """Download Phi-2, LLaDA and GSM8K at the pinned revisions into the volume's Hugging Face cache."""
    from datasets import load_dataset
    from huggingface_hub import snapshot_download

    from t5_gates.common import LLADA_REVISION, PHI2_REVISION
    out = {}
    for model, revision in (("microsoft/phi-2", PHI2_REVISION), ("GSAI-ML/LLaDA-8B-Instruct", LLADA_REVISION)):
        snap = Path(snapshot_download(model, revision=revision, max_workers=4))
        if snap.name != revision:
            raise ValueError(f"{model} resolved to {snap.name}, not {revision}")
        out[model] = {"revision": snap.name, "bytes": sum(p.stat().st_size for p in snap.rglob("*") if p.is_file())}
    load_dataset("openai/gsm8k", "main", split="train")
    load_dataset("openai/gsm8k", "main", split="test")
    volume.commit()
    return out


@app.function(**GPU_KW)
def features(args: dict) -> dict:
    """Runs 2-4: features from the generated token IDs, written as the split's draft cache."""
    from guide.data import load_gsm8k
    from t5_gates.common import rows
    from t5_gates.features import build_cache, load_phi2
    split = args["split"]
    drafts = sorted(rows(_check_input(split, args["input_sha256"])), key=lambda r: r["id"])
    problems = {p["id"]: p for p in load_gsm8k(split) if p["id"] in {d["id"] for d in drafts}}
    if len(problems) != len(drafts):
        raise ValueError("Some drafts are not GSM8K problems of this split")
    model, tok = load_phi2()
    report = build_cache(drafts, problems, _cache(split), model, tok)
    volume.commit()
    return report


@app.function(**CPU_KW)
def mask_check(args: dict) -> dict:
    """Run 5: rebuilt SpecRef masks against saved runs. `args["saved"]` maps a split to saved per-problem rows."""
    from t5_gates.fit import load_cache
    from t5_gates.refill import load_llada_tokenizer
    from t5_gates.refill import mask_check as check
    tok = load_llada_tokenizer()
    out = {}
    for split, saved in args["saved"].items():
        drafts, _ = load_cache(_cache(split))
        out[split] = check({d["id"]: d for d in drafts}, saved, tok)
    return out


@app.function(**GPU_KW)
def specref(args: dict) -> dict:
    """Runs 6, 16, 17: `guide.pipeline.run_refine` unchanged, with LLaDA loaded at the pinned revision."""
    import guide.refine as GR
    from guide.pipeline import run_refine
    from t5_gates.refill import load_llada
    cfg = args["config"]
    cfg["paths"] = {"cache": str(CACHE), "results": str(OUT)}
    cfg["_git_sha"] = args["code_commit"]
    GR.load_llada = load_llada  # run_refine imports load_llada from guide.refine when it runs
    out = run_refine(cfg)
    volume.commit()
    return {"results": str(out), "metrics": json.loads((Path(out) / "metrics.json").read_text())}


@app.function(**GPU_KW)
def fit(args: dict) -> dict:
    """Runs 7-14: fit every model on train, then score the dev drafts (no outcomes are read)."""
    from t5_gates.common import dump_json
    from t5_gates.fit import fit_all, load_cache, predict_split
    train, hidden = load_cache(_cache("train"))
    out = OUT / "t5g_fit"
    done = fit_all(train, hidden, out, "cuda")
    dev, dev_hidden = load_cache(_cache("dev"))
    dump_json(out / "predictions_dev.json", predict_split(out, dev, dev_hidden, "cuda"))
    volume.commit()
    return done


@app.function(**GPU_KW)
def predict(args: dict) -> dict:
    """Model scores on one split from the frozen fit (test only after the test plan is committed)."""
    from t5_gates.common import dump_json
    from t5_gates.fit import check_frozen, load_cache, predict_split
    fit_dir = OUT / "t5g_fit"
    check_frozen(fit_dir, args["frozen_sha256"])
    drafts, hidden = load_cache(_cache(args["split"]))
    preds = predict_split(fit_dir, drafts, hidden, "cuda")
    dump_json(fit_dir / f"predictions_{args['split']}.json", preds)
    volume.commit()
    return {"split": args["split"], "unscored": preds["unscored"]}


@app.function(**CPU_KW)
def plan_linetail(args: dict) -> dict:
    """Line plus tail and exact-count entropy masks for one split, from the frozen cutoffs."""
    from t5_gates.fit import check_frozen, load_cache
    from t5_gates.refill import load_llada_tokenizer
    from t5_gates.refill import plan_linetail as make_plan
    fit_dir = OUT / "t5g_fit"
    frozen = check_frozen(fit_dir, args["frozen_sha256"])
    drafts, _ = load_cache(_cache(args["split"]))
    ids = set(args.get("ids") or [d["id"] for d in drafts])
    preds = json.loads((fit_dir / f"predictions_{args['split']}.json").read_text())
    return make_plan([d for d in drafts if d["id"] in ids], preds["lines"], frozen["line_cutoffs_0.25"],
                     load_llada_tokenizer())


@app.function(**GPU_KW)
def linetail(args: dict) -> dict:
    """Runs 20-25: refine every distinct planned mask once, in checkpointed batches."""
    from t5_gates.common import dump_json
    from t5_gates.fit import load_cache
    from t5_gates.refill import load_llada, run_linetail
    drafts, _ = load_cache(_cache(args["split"]))
    model, tok = load_llada()
    out = OUT / args["run_name"]
    rows_, reused = run_linetail(args["plan"], args["plan_sha256"], {d["id"]: d for d in drafts}, out, model, tok,
                                 persist=volume.commit)
    dump_json(out / "rows.json", rows_)
    volume.commit()
    return {"rows": len(rows_), "reused": reused}


@app.function(**GPU_KW)
def soft_hint(args: dict) -> dict:
    """Runs 18-19: SpecRef S=64's mask with a constant hint on every hidden position."""
    from t5_gates.fit import load_cache
    from t5_gates.refill import SOFT_LEVELS, load_llada, run_soft_hint
    drafts, _ = load_cache(_cache(args["split"]))
    ids = set(args["ids"])
    model, tok = load_llada()
    metrics = run_soft_hint([d for d in drafts if d["id"] in ids], SOFT_LEVELS[args["level"]], OUT / args["run_name"],
                            model, tok, args["run_name"], persist=volume.commit, split=args["split"])
    volume.commit()
    return metrics


REMOTE = {"prepare_assets": prepare_assets, "features": features, "mask_check": mask_check, "specref": specref,
          "fit": fit, "predict": predict, "plan_linetail": plan_linetail, "linetail": linetail,
          "soft_hint": soft_hint}


def _expand(kind: str, args: dict, run_name: str) -> dict:
    """Load the local files a plan names, checking each against the SHA-256 the plan bound."""
    from guide.config import load_config
    from t5_gates.common import RESULTS, rows, sha256_file
    bound = args.get("_bound", {})

    def checked(rel: str) -> Path:
        path = ROOT / rel
        if bound.get(rel) != sha256_file(path):
            raise ValueError(f"{rel} differs from the planned file")
        return path
    if kind == "specref":
        cfg = load_config(checked(args["config"]))
        if cfg["run_name"] != run_name:
            raise ValueError("The config's run_name must equal the launch run name")
        args = {**args, "config": cfg}
    if kind == "mask_check":
        args = {**args, "saved": {split: rows(checked(f"results/{run}/per_problem.jsonl"))
                                  for split, run in args["saved_runs"].items()}}
    if kind == "linetail":
        path = checked(args["plan_file"])
        args = {**args, "plan": json.loads(path.read_text()), "plan_sha256": sha256_file(path)}
    return {k: v for k, v in args.items() if k != "_bound"} | {"results_dir": str(RESULTS / run_name)}


@app.local_entrypoint()
def launch(run_name: str):
    """Check the approval, run the planned function, save its return value and log the compute."""
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT))
    from t5_gates.common import RESULTS, dump_json
    from t5_gates.launch import check_launch, log_compute
    checked = check_launch(run_name)
    plan = checked["plan"]
    args = _expand(plan["kind"], {**plan["args"], "_bound": plan["inputs_sha256"]}, run_name)
    args |= {"run_name": run_name, "code_commit": plan["code_commit"]}
    t0 = time.time()
    try:
        result = REMOTE[plan["kind"]].remote(args)
    finally:
        row = log_compute(run_name, plan["kind"], time.time() - t0)
        print(f"logged {row['seconds']} s, ~${row['usd_estimate']} in the T5 draft-gates ledger")
    dump_json(RESULTS / run_name / "remote_result.json", result)
    print(json.dumps(result, indent=2, default=str)[:4000])
