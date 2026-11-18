# GUIDE: Graded Uncertainty for Iterative Diffusion Editing

CMU 10-423/623/723 Generative AI, Fall 2026 course project.

A small model (Phi-2) writes an answer, and a diffusion model (LLaDA-8B) rewrites the parts we hide. Speculative Refinement (SpecRef) hides the 60% of tokens Phi-2 was least sure about. That helps on math but breaks correct code. GUIDE studies **which tokens to hide**: masking rules (TopK, Thresh, Graded, Soft, Random) and ways to find mistakes (entropy, an arithmetic checker, a learned router, an LLM judge), all compared at the same masked share and measured by how many wrong answers get fixed and how many right answers get broken.

- Plan: [`docs/proposal/submitted.md`](docs/proposal/submitted.md) · Feedback: [`docs/proposal/feedback.md`](docs/proposal/feedback.md)
- Rules: [`docs/protocol.md`](docs/protocol.md) · Terms: [`docs/glossary.md`](docs/glossary.md) · Decisions: [`docs/decisions.md`](docs/decisions.md)
- What's left: [`docs/research_questions.md`](docs/research_questions.md) and [`docs/tasks/`](docs/tasks/)
- Course: [`docs/course/project-handout.md`](docs/course/project-handout.md), [`rubrics/`](rubrics/)

## Quickstart

```bash
pip install -e ".[dev]" && make test                 # CPU tests
make report-data                                      # rebuild results/index.csv and report tables

# Colab: open notebooks/colab_guide.ipynb (see "Running on Colab" below)

# Modal
pip install modal && modal setup
modal secret create huggingface HF_TOKEN=<your token>
modal run modal_app.py --config configs/smoke_draft.yaml
```

Add `--wandb` to either command to log the run to Weights & Biases (below). Use any GPU that fits LLaDA-8B (its bf16 weights are about 16 GB). Write `--gpu` with the name Modal uses (`L4`, `L40S`, `A100-40GB`, ...) so the compute table can price it. Modal runs use an L40S by default. For a single launch, pick another GPU with `GUIDE_MODAL_GPU=H100 modal run modal_app.py --config ...`.

**Running on Colab.** Open [`notebooks/colab_guide.ipynb`](notebooks/colab_guide.ipynb) in Colab: [open from GitHub](https://colab.research.google.com/github/VedanthR5/GUIDE/blob/main/notebooks/colab_guide.ipynb). The repo is private, so the first time, Colab asks to connect your GitHub account. You can also use File → Open notebook → GitHub with "Include private repos" ticked.

The notebook mounts Drive, reads your secrets, clones the repo, installs it, and detects the GPU. It then runs any config with its cache, results, and compute log on Drive, does the CPU steps (mask shares, calibration), and can push finished results to a GitHub branch. It needs three Colab secrets: `HF_TOKEN`, `GITHUB_TOKEN` (fine-grained, this repo), and optionally `WANDB_API_KEY`.

**Colab or Modal?** Whatever works for the run. A rough guide:
- Colab is handy for runs you want to watch, like the smoke test and debugging.
- Modal is handy for many runs launched at once and left alone. It counts against the $30 cap.

A few habits keep results comparable:
- Make each split's drafts once and copy that exact file to the other platform (`modal volume put guide-data <local> <remote>` / `modal volume get guide-data cache/gsm8k_<split> cache/`). The tables check the drafts hash.
- Keep the runs of one table on one GPU type, since timing differs across GPUs.
- Colab results reach the repo through the notebook's last cell, or by downloading `MyDrive/GUIDE` and copying into `results/` before `make report-data`.

**Interrupted runs resume.** Drafts and refine results are written one problem at a time. Rerun the same command with the same paths and it picks up where it stopped. A rerun with different settings under the same `run_name` stops with an error instead of mixing results.

## Layout

```
configs/             one YAML per experiment, merged over base.yaml
data/splits/         fixed GSM8K train/dev split (committed)
docs/                protocol, glossary, decisions, RQ map, task cards, AI-use and compute logs, course notes
reports/midway/      midway report, synced two ways with Overleaf (see reports/README.md)
notebooks/           colab_guide.ipynb: run any config on Colab (outputs on Drive, resumes after disconnects)
results/             one folder per run + index.csv (see results/README.md)
rubrics/             course rubric workbook + one Markdown file per deliverable
scripts/             run.py (GPU stages), calibrate_budgets.py, mask_shares.py, make_index.py, make_tables.py, overleaf_sync.sh, check_configs.py
modal_app.py         run a stage on Modal
src/guide/           data, drafting, alignment, masking, LLaDA refine, checker, metrics, pipeline
tests/               CPU tests (checker, masks, metrics, alignment, protocol guards)
```

## Results, tables, and Weights & Biases

Each run writes `results/<run_name>/`. `make report-data` rebuilds `results/index.csv` (one row per run, for sorting and comparing) and the LaTeX tables in `reports/midway/tables/` (from runs marked `final: true`). Pushing the tables to `main` sends them to Overleaf. Details: [`results/README.md`](results/README.md).

**Weights & Biases (optional).** W&B gives live progress charts, a shared dashboard, and a per-problem table showing each draft with its hidden tokens in `[[ ]]`, the edit, and whether it was fixed or broken. Paper numbers still come from `results/`, never from W&B. Setup, once per person:

1. Make a free account at https://wandb.ai (academic use is free) and join the team's W&B team (one person creates it and invites the others).
2. Get your API key at https://wandb.ai/authorize.
3. Locally or on Colab: `pip install wandb` (already in the `gpu` extra), then `wandb login`. On Colab you can instead put the key in Colab Secrets as `WANDB_API_KEY`. Set `WANDB_ENTITY=<team name>` so runs land in the team project.
4. On Modal: `modal secret create wandb WANDB_API_KEY=<key> WANDB_ENTITY=<team name>`.
5. Run with `--wandb`, or set `wandb: {enabled: true}` in a config. Runs go to the project `guide`, grouped by RQ and tagged with split, rule, and score source.

Keys stay in your login, environment, or Modal secrets, never in the repo. Set `WANDB_MODE=offline` to log without a network connection and `wandb sync` later.

## Overleaf

`reports/midway/` mirrors the Overleaf project for the midway report. Edit in either place. See [`reports/README.md`](reports/README.md).
