# Reports (synced with Overleaf)

Each report folder mirrors its own Overleaf project through Overleaf's Git remote. Edits made in Overleaf and edits pushed to `main` both end up in both places.

| Folder | Overleaf project |
|---|---|
| `reports/midway/` | Midway executive summary (project id in repo variable `OVERLEAF_MIDWAY_PROJECT`) |
| `reports/midway_revised/` | Revised midway summary (repo variable `OVERLEAF_MIDWAY_REVISED_PROJECT`) |
| `reports/final/` | Final executive summary (repo secret or variable `OVERLEAF_FINAL_PROJECT`) |

## Final report

The final scaffold uses the revised midway's course style and bibliography. Its section stubs show what can be reused and what needs writing. The author handoff maps each planned result to its evidence and limitations. [Final source](final/main.tex) · [Author handoff](../docs/reviews/final-report-outline.md)

`make tables figures` generates the final report's tables and shared figures alongside the midway assets. Run `python scripts/make_tables.py --report final --check` to verify them. The final report also gets the code tables `code_masking.tex`, `code_masking_paired.tex` and `code_statement.tex`, and the figure `code_breaks.pdf`. They render from the T3-C and T3-D paired summaries, which are marked `final: true`. Its `compute.tex` counts the main ledger and the separate T3-C and T3-D Modal ledgers in separate blocks. The midway `compute.tex` still covers only the main ledger. The T5 and T7 tables (`human_oracle`, `error_finders`, `router_development`, `router_processbench`, `judge_test`, `judge_test_paired`, `judge_api`) render from records marked `final: true` on 2026-11-29. `make figures` also copies three figures that evidence scripts already drew from saved outcomes: `judge_test_paired.pdf`, `judge_dev.pdf` and `human_oracle.pdf`. The final `compute_projection.tex` uses `configs/compute_projection_final.yaml`.

The `overleaf-sync-final` workflow runs after changes to the final report reach `main`, hourly, or by manual dispatch on `main`. It uses `OVERLEAF_FINAL_PROJECT` from Actions secrets, with an Actions variable as fallback, and Actions secret `OVERLEAF_TOKEN`. The first sync keeps files unique to either copy and stops if the two copies contain different versions of the same file. Later syncs use the recorded common commit in `reports/.overleaf/final.base`.

Before merging the scaffold, open the final Overleaf project. If it still has its starter `main.tex`, rename it to `overleaf-default.tex` in the file tree. This lets the first sync add GitHub's `main.tex` while preserving the starter. Once the sync succeeds, select the synced `main.tex` as the main document.

If the first sync reports a conflict, run the pull command below in a clean checkout with your own Overleaf token and the final project ID in your environment. Review the conflicts, commit the agreed source and the generated base file, then rerun with `sync` in place of `pull`.

```sh
PREFIX=reports/final OVERLEAF_FIRST_SYNC=merge bash scripts/overleaf_sync.sh pull
```

## How the sync works

- **Automatic:** `.github/workflows/overleaf-sync.yml` runs `scripts/overleaf_sync.sh` every hour, on any push to `main` that touches `reports/midway/**`, and on demand (Actions → overleaf-sync → Run workflow). Each run brings Overleaf edits into `reports/midway/` and sends repo edits to Overleaf in one step. Changes from the two sides are combined with a normal Git merge, so edits to different files, or different parts of the same file, both survive.
- **State:** `reports/.overleaf/midway.base` records the Overleaf commit the folder last matched. The merge uses it as the common starting point. Don't edit it by hand.
- **First run:** if `reports/midway/` doesn't exist, the job imports the Overleaf project into it.
- **Branch:** the job uses whatever branch the Overleaf remote has (currently `main`).
- **Needs:** repo secret `OVERLEAF_TOKEN` (Overleaf → Account Settings → Git integration → Generate token, from an account that can edit the project) and repo variable `OVERLEAF_MIDWAY_PROJECT`.

## Running it locally

Set your own Overleaf Git token first (`export OVERLEAF_TOKEN=...`), or the script asks for it. It is never written to disk or printed.

- `make overleaf-pull`: merges Overleaf edits into `reports/midway/` and commits. Overleaf is not changed.
- `make overleaf-push`: does the same merge, pushes the result to Overleaf, and commits. Run `git push` afterwards.

Both only use committed content and refuse to run if `reports/midway/` has uncommitted changes. The folder is rewritten to the synced state, so stray LaTeX build files in it are removed.

## Writing

`main.tex` is the course template until the team starts a report. When it does, the team decides the structure, and can split the text into `sections/<name>.tex` (one file per section, stitched together by `main.tex`) so a person or an agent can work on one section at a time. How agents draft text is in `docs/report_drafting.md` (`/draft-section` in Claude Code).

## Generated figures

`make figures` writes these into `reports/midway/figures/` from runs marked `final: true` in `results/`. A figure with no runs yet still draws its axes, planned budgets, and legend, so it works as a skeleton plot. Include them with `\includegraphics{figures/<name>}`. Never edit the PDFs.

| File | Contents |
|---|---|
| `fix_break_test.pdf` | RQ1: wrong drafts fixed and correct drafts broken by SpecRef on GSM8K test, at S = 64 and S = 8, with the net change |
| `fb_vs_budget_dev.pdf` | RQ2: fix rate and break rate against the realized masked share, one line per rule, one column per arena, with 95% intervals and full SpecRef as a star. Gray lines mark the planned budgets |
| `pipeline.tex` | The overview diagram (TikZ, no numbers). The only hand-edited file in `figures/` |

## Generated tables

`make tables` writes these into `reports/midway/tables/` from runs marked `final: true` in `results/`. Cells show `--` until a run exists, so they double as skeleton tables. Commit them and push to `main`, and the sync copies them into Overleaf.

| File | Contents |
|---|---|
| `replication.tex` | RQ1: Phi-2 draft and SpecRef (S = 64, S = 8) on GSM8K test, ours vs the paper (A with 95% interval, F, B, ρ, seconds per problem) |
| `masking_test.tex`, `masking_dev.tex` | RQ2, RQ3, RQ7, selective-math arena: F / B per masking rule at ρ = 0.15, 0.30, 0.45, and ρ_SpecRef (entropy scores, SpecRef's fixed rules off) |
| `masking_nonmath_test.tex`, `masking_nonmath_dev.tex` | RQ2, RQ3, RQ7, all-math-hidden arena: F / B per masking rule at ρ_free = 0.25, 0.50, 0.75, and SpecRef's share of the non-math tokens |
| `compute.tex` | GPU jobs, GPU hours, and estimated USD by platform and GPU, from `docs/compute_log.csv` |
| `specref_decomposition_dev.tex`, `_test.tex` | RQ3: SpecRef's mask split into its parts (entropy, fixed rules, same count at random), with ρ, A, F, B |
| `rq2_paired_dev.tex`, `_test.tex` | RQ2 and RQ3: each rule minus TopK at the same budget and arena, and the exact-count runs minus full SpecRef, as paired differences in A, F, and B with 95% intervals |
| `mask_shares.tex` | Share of GSM8K dev and test drafts hidden by each part of SpecRef's mask, how much the fixed rules leave visible, and ρ_free,SpecRef (`scripts/mask_shares.py`) |

Each file holds only the `tabular`, so the caption and label stay with the text that includes it:

```latex
\begin{table}[t]
  \centering\small
  \input{tables/replication}
  \caption{...}
  \label{tab:replication}
\end{table}
```

Never edit these files, in the repo or in Overleaf. The next `make tables` overwrites them, and CI fails if they don't match `results/`.

## Rules to avoid conflicts

- Don't edit the same lines in Overleaf and in the repo between two syncs.
- Text goes in `main.tex` or `sections/*.tex`, written in Overleaf or drafted by an agent when asked. Scripts write only `tables/*.tex` and `figures/*.pdf`, which the text includes.
- Keep the course template and its margins unchanged.

## If the sync job fails

The job's error message says which case it is.

- **Authentication failed:** the token is wrong or revoked. Generate a new one in Overleaf and replace the `OVERLEAF_TOKEN` secret.
- **Cannot open project:** the token's Overleaf account isn't a collaborator on the project, or the project id is wrong.
- **Merge conflict:** the same lines changed on both sides. Nothing was pushed. Locally, run `make overleaf-pull`. It writes the conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`) into the file. Fix them, commit `reports/`, run `make overleaf-push`, then `git push`.
- **Base commit not in Overleaf history:** the Overleaf project was reset or replaced. Delete `reports/midway/` and `reports/.overleaf/midway.base` in one commit, push, and rerun the job to re-import.
