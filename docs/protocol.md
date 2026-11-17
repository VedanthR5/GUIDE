# Experimental protocol

These rules keep the results trustworthy. Changing anything here needs a dated entry in `decisions.md` agreed by the team.

## Data and splits

| Dataset | Source | Split use |
|---|---|---|
| GSM8K | `openai/gsm8k` (main) | **train** 6,973 problems (router, latent editor, practice mistakes), **dev** 500 held-out train problems (all tuning), **test** 1,319 (final numbers only) |
| HumanEval(+) | `openai/openai_humaneval`, EvalPlus | test only, 164 tasks |
| MBPP(+) | `google-research-datasets/mbpp`, EvalPlus | test only, 500 tasks |
| MATH-500 | `HuggingFaceH4/MATH-500` | test only, optional |
| ProcessBench (GSM8K part) | Zheng et al. 2025 | evaluation of finding mistakes only |

The dev/train split is fixed in `data/splits/gsm8k_splits.json` (seed 10423). Never regenerate it.

## Hard rules

1. **Never tune on test.** Cutoffs, budgets, router penalties, filter thresholds, and go/no-go decisions use dev only. Configs are rejected if `tune_on: test`.
2. **Matched budgets.** Every comparison between masking rules or score sources is at the same mean masked share ρ ∈ {0.15, 0.30, 0.45, ρ_SpecRef}, counting any extra masking (such as dependents). These comparisons run with SpecRef's fixed rules **off** (`specref_expand: false`). The fixed rules are the ±2-token window around math characters and every token past position 150, and on GSM8K they hide most of a draft by themselves. ρ_SpecRef is the mean share of the full SpecRef mask on that split (`scripts/mask_shares.py`). The fixed rules are studied separately, in the RQ1 replication and the RQ3 decomposition (`decisions.md`, 2026-11-17 evening). Report the natural amount for the checker, then fill the rest of the budget by entropy ("checker plus entropy").
3. **Same drafts.** All refine runs read the cached Phi-2 drafts for that split. Never redraft for a comparison.
4. **Seeds.** Random rules (Graded, Random, sampling) use seeds [0, 1, 2] for final runs. Outcomes are averaged per problem before computing F and B.
5. **K > 1 with deterministic rules.** TopK and greedy LLaDA give identical edits. Use LLaDA sampling (temperature > 0) for every K = 4 run, or don't compare TopK at K = 4.
6. **Every number comes from a file.** Tables and figures are generated from `results/` by scripts. Nobody types a result into the paper.
7. **Log compute.** Every GPU job appends to `docs/compute_log.csv` (automatic in `scripts/run.py` and `modal_app.py`).
8. **Human verification.** Before a number goes into a report, a second person reruns or spot-checks it and notes it in the PR.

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
- Paired exact McNemar tests between methods on the same problems.
- Masked share ρ, LLaDA passes (K × S), seconds per problem, GPU type.
- Step-level: checker errors removed and introduced by editing.
