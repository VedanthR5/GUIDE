# GUIDE: Graded Uncertainty for Iterative Diffusion Editing

CMU 10-423/623/723 Generative AI, Fall 2026 course project.

A small model (Phi-2) writes an answer, and a diffusion model (LLaDA-8B) rewrites the parts we hide. Speculative Refinement (SpecRef) hides the 60% of tokens Phi-2 was least sure about. That helps on math but breaks correct code. GUIDE studies **which tokens to hide**: masking rules (TopK, Thresh, Graded, Soft, Random) and ways to find mistakes (entropy, an arithmetic checker, a learned router, an LLM judge), all compared at the same masked share and measured by how many wrong answers get fixed and how many right answers get broken.

- Final report: [`reports/final/`](reports/final/) · Plan: [`docs/proposal/submitted.md`](docs/proposal/submitted.md)
- Rules: [`docs/protocol.md`](docs/protocol.md) · Terms: [`docs/glossary.md`](docs/glossary.md) · Decisions: [`docs/decisions.md`](docs/decisions.md)
- Research questions: [`docs/research_questions.md`](docs/research_questions.md) and [`docs/tasks/`](docs/tasks/)

## Results

All numbers are on the 1,319 GSM8K test problems. Phi-2's drafts start at 47.2% accuracy, with 623 correct and 696 wrong. A broken draft was correct before the edit and wrong after it.

| Method | Accuracy | Correct drafts broken | Share of tokens hidden |
|---|---|---|---|
| Phi-2 draft, no edit | 47.2% | n/a | 0% |
| SpecRef, our replication (paper: 54.3%) | 55.0% | 112 of 623 | 86% |
| Entropy mask, same token count as GUIDE on each draft | 51.6% | 15 of 623 | 31% |
| GUIDE with Line Routers: a learned router (logistic, GRU, or transformer) picks the line to rewrite from, with no judge | 55.3% to 55.8% | 42 to 49 of 623 | 28% to 30% |
| **GUIDE: an LLM judge finds the first wrong line, and the editor rewrites from there** | **62.3%** | **26 of 623** | **31%** |

What we took away:

- **Where the mask starts matters.** At exactly the same token count on each draft, starting the rewrite at the judge's first wrong line beat entropy by 10.7 points (95% interval 8.6 to 12.9).
- **GUIDE protects correct answers.** It broke 26 correct drafts, compared with 112 for SpecRef, while hiding about a third as many tokens.
- **A learned router helps without the judge.** Three routers that choose the starting line from Phi-2's own features gained 5.0 to 5.6 points over entropy at the same token counts, reaching 55.3% to 55.8%.
- **Choosing which drafts to edit also helps.** A learned gate sent 67% of drafts to SpecRef's editor and cut breaks from 112 to 68 at similar accuracy (55.5% versus 55.0%).
- **Hiding only the wrong line is not enough.** On development drafts, masking the human-identified first wrong line fixed 0 of 31. Also hiding the lines that depend on it fixed 11 of 31, compared with 1 for entropy at the same count.
- **Code behaves differently.** On MBPP, SpecRef lowered the pass rate from 34.8% to 28.4% by breaking 38 of 174 working programs. More conservative masks broke fewer programs, and hiding complete statements could break more programs even when the edited code still compiled.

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

**Running on Colab.** Open [`notebooks/colab_guide.ipynb`](notebooks/colab_guide.ipynb) in Colab: [open from GitHub](https://colab.research.google.com/github/VedanthR5/GUIDE/blob/main/notebooks/colab_guide.ipynb).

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
docs/                protocol, glossary, decisions, RQ map, task cards, compute log
reports/             final and midway report sources, with generated tables and figures
notebooks/           colab_guide.ipynb: run any config on Colab (outputs on Drive, resumes after disconnects)
results/             one folder per run + index.csv (see results/README.md)
scripts/             run.py (GPU stages), calibrate_budgets.py, mask_shares.py, make_index.py, make_tables.py, overleaf_sync.sh, check_configs.py
modal_app.py         run a stage on Modal
src/guide/           data, drafting, alignment, masking, LLaDA refine, checker, metrics, pipeline
tests/               CPU tests (checker, masks, metrics, alignment, protocol guards)
```

## Results, tables, and Weights & Biases

Each run writes `results/<run_name>/`. `make report-data` rebuilds `results/index.csv` (one row per run, for sorting and comparing) and the LaTeX tables in `reports/midway/tables/` (from runs marked `final: true`). Details: [`results/README.md`](results/README.md).

**Weights & Biases (optional).** W&B gives live progress charts, a shared dashboard, and a per-problem table showing each draft with its hidden tokens in `[[ ]]`, the edit, and whether it was fixed or broken. Paper numbers still come from `results/`, never from W&B. Setup, once per person:

1. Make a free account at https://wandb.ai (academic use is free) and join the team's W&B team (one person creates it and invites the others).
2. Get your API key at https://wandb.ai/authorize.
3. Locally or on Colab: `pip install wandb` (already in the `gpu` extra), then `wandb login`. On Colab you can instead put the key in Colab Secrets as `WANDB_API_KEY`. Set `WANDB_ENTITY=<team name>` so runs land in the team project.
4. On Modal: `modal secret create wandb WANDB_API_KEY=<key> WANDB_ENTITY=<team name>`.
5. Run with `--wandb`, or set `wandb: {enabled: true}` in a config. Runs go to the project `guide`, grouped by RQ and tagged with split, rule, and score source.

Keys stay in your login, environment, or Modal secrets, never in the repo. Set `WANDB_MODE=offline` to log without a network connection and `wandb sync` later.
