# Results

Every refine run writes one folder, `results/<run_name>/`. These folders are the source of truth for every number in the reports.

| File | What | Committed? |
|---|---|---|
| `metrics.json` | n, A₀, A, F, B, 95% bootstrap intervals for each (`a0_ci95`, `a_ci95`, `f_ci95`, `b_ci95`), masked share, seconds per problem | yes, for any run cited in a report |
| `manifest.json` | full merged config (with `auto` parameters resolved), git commit (`-dirty` if code had uncommitted changes), UTC start date, seed count, hash of the problem IDs used, hash of the cached drafts | yes |
| `outcomes.csv` | per problem: id, before, after, masked share. Small, so paired tables can be built from committed files | yes |
| `per_problem.jsonl` | per problem: before, after, masked share, Soft's touched share, share of visible tokens hidden, per-draft counts (tokens, fixed rules, candidates, picked, hidden, count target), forward passes, seconds, edited text, and `masked_view` (the draft with hidden tokens in `[[ ]]`) | no (gitignored) |

## `index.csv`: one row per run

`make index` rebuilds `results/index.csv` from the folders above, so it's never edited or appended to by hand. Columns: run name, date, git commit, RQ, split, final, score source, rule and its settings, SpecRef expansion (fixed rules) on or off, math character set, arena (`choose_from`), steps S, seeds, temperature, target and achieved masked share (and, in the all-math-hidden arena, the share of non-math tokens hidden), n, A₀, A, F, B with their intervals, seconds per problem, GPU hours and estimated USD (joined from `docs/compute_log.csv` by run name), and the drafts hash. Two runs with the same drafts hash used the same cached drafts, and two runs with the same IDs hash used the same problems. Paired tables require both. CI fails if the committed file is out of date.

Sort or filter it in any spreadsheet, or with `pandas.read_csv("results/index.csv")`.

## Which runs reach the paper

Config keys (defaults in `configs/base.yaml`) that label a run:

- `rq`: the research question, e.g. `RQ1`.
- `score`: the score source the mask uses (`entropy` today, later `checker`, `router`, `judge`).
- `target_share`: the matched budget. Selective math: ρ (`0.15`, `0.30`, `0.45`, or `specref`). All math hidden: ρ_free (`0.25`, `0.50`, `0.75`, or `specref`).
- `final`: `true` means the run may appear in a report table. Leave it `false` for smoke tests, pilots you don't want reported, and anything superseded.

`make tables` (`scripts/make_tables.py`) builds `reports/midway/tables/*.tex` only from runs with `final: true`. It picks the split each table is for, so a dev run can never land in a test table. If two final runs fill the same cell, it stops and names them. Set `final: false` on the one you don't want. `make report-data` runs both `make index` and `make tables`.

## Multi-arm experiments

The reviewed T7 experiment in `rq9_oracle_07303cd70596af8f/` records four paired interventions within a single run. Its `metrics.json` contains arm-specific counts and paired contrasts rather than a single A/F/B row. The `reasoning_review_summary.json` and `verification.json` record the human review and CPU outcome verification. The generic index registers its cohort and compute cost; blank single-policy metric cells are expected. A dedicated generated table is needed for report inclusion, using the committed arm-specific metrics and review summary. The run remains `final: false` pending explicit approval. See the [T7 card](../docs/tasks/T7-finding-fixing.md) for the results, limits and report-safe exports.

The [completed T5 GSM8K test](./rq6_refine_test_judge_d9a835d5d7ab_delta/report.md) records six policies and their paired comparisons in one run. The generic index represents the preregistered judge-suffix arm, while the generated report and figure preserve all policy results. The execution receipt records Slurm accounting and checksums of the original Delta files and 21 checkpoint batches. The full output and judge predictions stay private. This run remains `final: false` pending manuscript review.

## Mask shares

`scripts/mask_shares.py --split <split>` writes `results/mask_shares_<split>.json`. It reports how much of each draft each part of SpecRef's mask hides (TopK 60% alone, math window, tail, the fixed rules together, and the full mask), how much the fixed rules leave visible, and ρ_free,SpecRef. It needs only the cached drafts and LLaDA's tokenizer, no GPU. `make tables` turns it into `mask_shares.tex`.

## Weights & Biases

Optional live view of runs (see the README). It is for watching and browsing. Paper numbers and figures always come from these folders through scripts, never from W&B.
