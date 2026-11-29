# Experimental protocol

These rules keep the results trustworthy. Changing anything here needs a dated entry in `decisions.md` agreed by the team.

## Data and splits

| Dataset | Source | Split use |
|---|---|---|
| GSM8K | `openai/gsm8k` (main) | **train** 6,973 problems (router, latent editor, practice mistakes), **dev** 500 held-out train problems (all tuning), **test** 1,319 (final numbers only) |
| HumanEval(+) | `openai/openai_humaneval`, EvalPlus | test only, 164 tasks. Untouched until code settings are frozen (rule 9) |
| MBPP(+) | `google-research-datasets/mbpp` (`full`), EvalPlus | **validation** 90 tasks (code calibration and prompt checks only), **test** 500 tasks (final numbers only). Amended 2026-11-19 (`decisions.md`) |
| MATH-500 | `HuggingFaceH4/MATH-500` | test only, optional |
| ProcessBench (GSM8K part) | Zheng et al. 2025 | evaluation of finding mistakes only |

The dev/train split is fixed in `data/splits/gsm8k_splits.json` (seed 10423). Never regenerate it.

## Hard rules

1. **Never tune on test.** Cutoffs, budgets, router penalties, filter thresholds, and go/no-go decisions use dev only. Configs are rejected if `tune_on: test`.
2. **Matched budgets, within an arena.** Masking rules and error finders are compared at the same mean masked share, counting any extra masking (such as dependents), in one of two arenas (`decisions.md`, 2026-11-17 evening):
   - **Selective math** (`specref_expand: false`): every token is a candidate, numbers included. ρ ∈ {0.15, 0.30, 0.45, ρ_SpecRef}, where ρ_SpecRef is the full SpecRef mask's mean share on that split (`scripts/mask_shares.py`).
   - **All math hidden** (`specref_expand: true`, `choose_from: non_math`): SpecRef's fixed rules (±2 tokens around math characters, every token past position 150) always apply, and the rule chooses only among the tokens they leave visible. The budget ρ_free ∈ {0.25, 0.50, 0.75, ρ_free,SpecRef} is the share of those visible tokens hidden, where ρ_free,SpecRef is the share SpecRef's TopK 60% hides. Report the overall ρ too.

   Selective math is the primary arena for RQ2 (`decisions.md`, 2026-11-17 night). Never compare runs from different arenas as if their budgets matched. Exact-count comparisons match SpecRef's count on each draft instead of on average (`fixed_count`). Report the natural amount for the checker, then fill the rest of the budget by entropy ("checker plus entropy").
3. **Same drafts, same problems.** All refine runs read the cached Phi-2 drafts for that split. Never redraft for a comparison. Runs that are compared use the same problem IDs (`data.limit` and `data.subset_seed` select a fixed subset, recorded as `ids_sha256`). Smoke tests use their own cache (`data.cache_tag`).
4. **Seeds.** Random rules (Graded, Random, sampling) use seeds [0, 1, 2] for final runs. Each problem's seed is derived from the run seed and the problem ID, so draws are independent across problems and reproducible. Outcomes are averaged per problem before computing F and B.
5. **K > 1 with deterministic rules.** TopK and greedy LLaDA give identical edits. Use LLaDA sampling (temperature > 0) for every K = 4 run, or don't compare TopK at K = 4.
6. **Every number comes from a file.** Tables and figures are generated from `results/` by scripts. Nobody types a result into the paper.
7. **Log compute.** Every GPU job appends to `docs/compute_log.csv` (automatic in `scripts/run.py` and `modal_app.py`).
8. **Verification.** Before a number goes into a report, an independent automated replay reproduces it from the saved outcomes, or a second person reruns or spot-checks it. The PR names the replay command or the reviewer (`decisions.md`, 2026-11-29).
9. **Code test sets.** For code, the prompt, completion format, token cap, test harness, masking budgets, and the configs to compare are fixed using MBPP validation only, and recorded in `decisions.md` before any HumanEval or MBPP test outcome is read. After test outcomes are read, no method or threshold is chosen from them. A later change means a new decisions entry, and the earlier test numbers stay reported.
10. **Generated code runs only in a sandbox,** with a time limit per test and no network access.

## Labels for finding mistakes

- Answer correctness (draft right or wrong) and step correctness are separate labels.
- A line is **positive** if the checker finds a wrong equation in it, or it holds an injected practice mistake.
- A line is **negative** only if all its equations check out *and* the draft's final answer is correct, or it comes before an injected practice mistake. Lines without equations in correct drafts are negatives at half weight. (An equation can be arithmetically right but the wrong reasoning step, so checker-passing lines in wrong drafts are **unlabeled**.)
- Dependent lines and anything unverified are unlabeled and left out of the loss.
- The main test set for finding mistakes is ~100 hand-labeled natural wrong drafts that the checker misses, with a shared subset labeled by two people to measure agreement. Practice (synthetic) mistakes are never used for evaluation.
- LLM-judge labels are reviewed by a person on a random sample before use, and agreement with the hand labels is reported.

## Metrics

- A₀, A, F, B (Eq. 1: A = A₀ + (1 − A₀)F − A₀B), with 95% bootstrap intervals.
- Share of each split's drafts hidden by each part of SpecRef's mask (`results/mask_shares_<split>.json`).
- Paired comparisons between methods on the same problems: differences in A, F, and B with paired 95% bootstrap intervals, and exact McNemar tests where outcomes are 0 or 1.
- Per draft: tokens hidden by the fixed rules, candidates, tokens the rule picked, total hidden, and LLaDA forward passes actually run.
- Masked share ρ, LLaDA passes (K × S), seconds per problem, GPU type.
- Step-level: checker errors removed and introduced by editing.
