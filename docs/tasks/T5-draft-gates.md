# T5 draft gates, line routers, S=8 vote and Soft hints

RQ: RQ6 (draft gates, line routers), RQ5 (S=8 answer vote), RQ7 (Soft hints)          Status: done, results pending team review
Depends on: T1 (frozen dev and test drafts, saved SpecRef test runs), T5 (500-draft router cohort and judge labels)
Command: `python -m t5_gates.launch plan <kind> --run-name <name> ...`, then `modal run t5_gates/modal_app.py::launch --run-name <name>` after an approval file is written. Local steps use `python -m t5_gates.cli` (see `t5_gates/README.md`).
Outputs: `results/t5g_*/` (see Runs)
Acceptance checks: see Checks
Compute estimate: one Modal L40S, about 2.6 GPU-hours (about $5) before test. The test plan adds about $3.30 (see Test).
Feeds: Table: draft gates and line routers against full SpecRef. Figure: GRU gate accuracy against share of drafts edited.

**Pre-registered November 30, 2026, before any of the runs below.** Models, inputs, cutoff rules, setups and statistics are fixed here. Numbers that come from train (cutoffs, fix and break rates, chosen settings) are computed by the runs below and frozen in `results/t5g_fit/frozen.json` before any dev 400 scoring. Test setups are chosen after dev (see Test).

## Question

SpecRef repairs wrong drafts but also breaks correct ones, because it edits every draft. The T5 judge gate showed that editing only drafts a finder flags can keep most repairs while preventing breaks. This card asks whether a cheap model trained on Phi-2's own signals can make that decision without a judge call at inference, and whether better-placed line plus tail masks or a second refinement opinion help further.

## Results

Added December 1, 2026, after every planned run. Full tables: [test](../../results/t5g_test_eval/report.md), [dev 400 and dev 100](../../results/t5g_dev_eval/report.md).

**No draft gate improved accuracy significantly over full SpecRef. The pre-registered GRU gate matched SpecRef while editing two-thirds of the test drafts and breaking 68 correct drafts instead of 112. Line plus tail from each of the three line routers fixed 2.6 to 3.0 times as many wrong drafts as entropy at the same per-draft token count, a clear difference on test for all three.**

| Test setup (1,319 problems) | Correct | Fixes (of 696 wrong) | Breaks (of 623 right) | Share edited | Against its comparison |
|---|---|---|---|---|---|
| GRU gate at break-even (primary) | 732 (55.5%) | 177 | 68 | 0.67 | SpecRef: 44 wins, 37 losses, p = 0.51 |
| Full SpecRef S=64 | 725 (55.0%) | 214 | 112 | 1.00 | |
| Random gate, same 884 drafts | 691.5 (mean) | | | 0.67 | 0 of 10,000 draws reach 732 |
| Perfect gate (ceiling) | 837 (63.5%) | 214 | 0 | 0.53 | |
| Line plus tail, current router | 736 (55.8%) | 159 | 46 | 0.46 | Entropy, same count (662): 131 wins, 57 losses, p < 0.001 |
| Line plus tail, GRU line router | 729 (55.3%) | 148 | 42 | 0.45 | Entropy, same count (655): 130 wins, 56 losses, p < 0.001 |
| Line plus tail, transformer line router | 730 (55.3%) | 156 | 49 | 0.47 | Entropy, same count (664): 129 wins, 63 losses, p < 0.001 |
| Phi-2 draft | 623 (47.2%) | | | 0 | |

- **Primary.**
  - **Test:** the GRU gate at break-even scored 732 against 725 for full SpecRef S=64. The paired difference is +0.5 points (95% interval -0.8 to +1.9). It skipped LLaDA on a third of the drafts, kept 177 of SpecRef's 214 fixes and avoided 44 of its 112 breaks.
  - **Random control:** none of 10,000 random gates of the same size reached 732. They averaged 691.5.
  - **Dev 400:** the gate scored 258 against 251 (14 wins, 7 losses, p = 0.19).
  - **Dev 100 side table:** it scored 63 against 65 (2 wins, 4 losses).
- **Other gates (secondary, unadjusted).**
  - **At break-even:** logistic regression scored 743 (38 wins, 20 losses, p = 0.025, interval +0.2 to +2.5). The transformer scored 735 and trees 729, neither detectably different from SpecRef.
  - **Below SpecRef, none significantly:** every gate at 0.5 (705 to 716), the entropy gate at the GRU gate's count (719), and the current router as a gate (714).
  - **Multiple comparisons:** test has 14 secondary comparisons. The logistic regression result would not pass a Bonferroni cutoff across them (0.05 / 14 = 0.0036).
- **Votes (exploratory).**
  - The S=8 vote scored 755 (38 wins, 8 losses, p < 0.001, interval +1.3 to +3.3).
  - GRU gate + vote scored 746 (61 wins, 40 losses, p = 0.046).
- **Line plus tail.**
  - **Against entropy at the same count:** the three routers led by +5.6, +5.6 and +5.0 points, and all three would pass the Bonferroni cutoff. Entropy at the same per-draft count fixed 50 to 61 wrong drafts, where line plus tail fixed 148 to 159.
  - **Dev 400:** the same comparisons pointed the same way but were not significant (p = 0.15, 0.067 and 0.26).
  - **Beside full SpecRef:** line plus tail was level (p = 0.57 to 0.86). It hid 0.28 to 0.30 of tokens against SpecRef's 0.86 and broke 42 to 49 correct drafts against 112.
  - **Abstentions:** the routers flagged no line in 710, 722 and 695 drafts, which kept Phi-2's text.
- **Soft hints (dev only, per the test plan).** On dev 400, Soft hint 20% scored 243 and Soft hint 50% scored 219, against SpecRef's 251 (p = 0.32 and 0.001). The 50% hint changed 4% of draft tokens.
- **GRU curve (descriptive).** On test, GRU gate accuracy rose with the share of drafts edited to 740 at 70% and fell to 725 at 100%. The break-even cutoff edited 67%.

**What this means.**
- **Selection.** Phi-2's own signals carry real information about which drafts are wrong. A gate trained on 500 drafts, with no LLM call, is far above chance and matches SpecRef with fewer breaks and less LLaDA work. It recovers a small part of what selection can gain, though: 7 of the 112 problems a perfect gate gains over SpecRef.
- **Placement.** This is the clearer result. A cheap line router starts the mask where errors are often enough to beat entropy at the same count by about 5 points on test. The judge's line plus tail in the [T5 held-out confirmation](../../results/rq6_refine_test_judge_d9a835d5d7ab_delta/report.md) points the same way at about twice the gain (+10.7 points), on the same drafts with a different finder.

**Checks.**
- **Inputs:** all 2,319 drafts matched their frozen references, and every draft's token IDs decoded to its text (`results/t5g_inputs/verify.json`).
- **Masks:** the rebuilt SpecRef masks matched the saved masks on 1,419 of 1,419 drafts (`results/t5g_mask_check/`).
- **No unscored drafts:** every dev and test draft received gate and line scores.
- **Order:**
  - `frozen.json` (SHA-256 `bf55f63e0764`) was committed before any dev 400 scoring.
  - The test plan was committed before any test job.
- **Pinned LLaDA:** every LLaDA load named revision `08b83a6`. The pinned SpecRef S=64 check reproduced 100 of 100 saved test edits exactly (`results/t5g_specref_pin_test100/compare.json`).
- **Replay:** `python -m t5_gates.cli replay --set dev` and `--set test` agree on every reported count and McNemar result: 24 setups on dev 400, 22 on dev 100 and 22 on test.
- **Compute:** 3.74 L40S GPU-hours and $7.30 at the ledger's GPU-only rate, in `docs/compute_log_t5_gates_modal.csv`.

## Frozen inputs

- **Train.** The 500 GSM8K train drafts of the 500-draft judge router (`data/labels/rq6_train/judge_requests_pilot200.jsonl` and `judge_requests_ext300.jsonl`). Each draft is verified against its recorded `draft_sha256`. Line labels are the GPT judge predictions in `judge_predictions_train500.jsonl`, turned into training labels by `guide.router_data.judge_training_labels`, as for the 500-draft judge router. Draft correctness uses scorer `gsm8k-v3`.
- **Dev.** The 500 frozen T1 dev drafts. Dev 100 is the shared development set of `results/decomp_specref_dev`. Dev 400 is the set of the two `results/t2_confirm400_*_dev` runs. Every text is verified against the `masked_view` of those saved runs.
- **Test.** The 1,319 frozen T1 test drafts, verified against the `masked_view` of `results/specref_topk_s64_test` and `results/specref_topk_s8_test`.
- **Token IDs.** Each draft's Phi-2 token IDs were regenerated under the frozen T1 drafting settings (Phi-2 revision `810d367871c1d460086d9f82db8696f2e0a0fcd0`, prompt `current`, 4-bit, 384-token cap, six stop strings). Features are computed from these IDs, not from re-tokenized text, by calling upstream's `guide.draft.generate_features` with a stand-in model whose `generate` returns the saved IDs. The reread, feature arithmetic and alignment checks are therefore upstream's own code. A CPU test checks that the result equals the features from generation. The feature run stops if any IDs fail to decode to the frozen text.
- **LLaDA.** `GSAI-ML/LLaDA-8B-Instruct` at revision `08b83a6feb34df1a6011b80c3c00c7563e963b07`. Every LLaDA run loads this revision by name, including SpecRef runs, which call `guide.pipeline.run_refine` unchanged with the pinned loader.
- **Reused saved runs.** SpecRef S=64 on dev 100 (`results/decomp_specref_dev`), and SpecRef S=64 and S=8 on test (`results/specref_topk_s64_test`, `results/specref_topk_s8_test`). They are reused as saved, not rerun.

## Models

All models train on the 500 train drafts only. One fixed split of the 500 drafts into 5 folds (seed 10423) is shared by every model. Out-of-fold scores come from the copy that did not train on that fold.

**Line routers** (score each line's chance of being the first wrong line):
- **Current router.** `guide.router.fit_router` with judge labels, token features, the checker flag and 32 PCA components of Phi-2 hidden states. The L2 penalty is chosen from {0.01, 0.1, 1, 10} by 5-fold cross-validation (`cross_validate_l2`), then the router is refit on all 500.
- **Entropy router.** The same procedure with only line entropy (mean and maximum).
- **GRU and transformer line routers.** Per-line inputs are the router's token features, the checker flag, the 32 PCA components, an is-last-line flag and the line index. The GRU is bidirectional with width 32. The transformer has width 32, 2 heads, feed-forward width 64 and 2 layers. Both use dropout 0.2 and AdamW (weight decay 0.01). The main target is the judge line labels, with an optional extra draft-wrong target. Four settings are tried: learning rate {0.001, 0.003} by extra-target weight {0, 0.5}. Each fold trains for at most 80 epochs and stops early after 10 epochs without improvement in the held-out fold's loss. The setting with the lowest mean held-out loss is kept, and dev and test scores average its 5 fold copies.

**Draft gates** (score each draft's chance of being wrong). The target is draft wrong under `gsm8k-v3`. Every gate is a standalone model:
- **Logistic regression and gradient-boosted trees** use 16 draft-level inputs:
  - maximum and mean entropy
  - last-line maximum entropy
  - minimum log-probability
  - minimum top-2 gap
  - whether the checker flags any line, the number of flagged lines and their share
  - line and token counts
  - whether the draft reached the 384-token cap
  - whether an answer was extracted, and which of the three most common extraction methods found it
  - the share of numeric tokens

  The logistic regression penalty is chosen from {0.0001, 0.001, 0.01, 0.1, 1}. The trees (`HistGradientBoostingClassifier`) try 100, 200 or 400 iterations with 7, 15 or 31 leaves. Both choose by out-of-fold log loss, then refit on all 500.
- **GRU and transformer gates** use the line routers' per-line inputs and architectures with a draft-level output. Four settings are tried: learning rate {0.001, 0.003} by auxiliary judge-line-label weight {0, 0.5}. Early stopping is the same as for the line routers. Dev and test scores average the 5 fold copies.
- **Unscorable drafts.** A draft whose line features fail or take more than 60 seconds (the arithmetic checker can hang on a degenerate draft) is always edited. Empty drafts have features and are scored.
- **Fits** run on one L40S. `results/t5g_fit/frozen.json` records the SHA-256 of every fitted model file.

## Cutoffs

- **Break-even.** Run full SpecRef S=64 on the 500 train drafts. F is its fix rate among wrong drafts, B is its break rate among correct drafts, and p is a gate's score, its estimated chance that the draft is wrong. Editing a draft gains in expectation when p × F > (1 − p) × B. So a gate edits a draft when p exceeds B / (F + B).
- **0.5.** A gate edits a draft when its score exceeds 0.5.
- **25% line cutoff.** For each line router, take the highest out-of-fold line score of each correct train draft. The cutoff is set with `guide.finder_metrics.calibrate_threshold` so that at most 25% of those drafts have a line above it. The flagged line is the first line in the draft above the cutoff.
- **Primary gate.** The GRU gate at break-even, named in advance.

## Setups on dev 400

| Setup | What it does | Compared with |
|---|---|---|
| Gates at break-even: GRU (primary), logistic regression, trees, transformer | Use the SpecRef S=64 edit (run 16 on dev 400, the saved run on dev 100) when the gate flags the draft, otherwise keep Phi-2 | Full SpecRef S=64 |
| The same four gates at 0.5 | As above | Full SpecRef S=64 |
| Entropy gate | Flags the drafts with the highest entropy-router score, as many as the GRU gate flags | Full SpecRef S=64 |
| Current router as a gate | Flags a draft when any line is above the router's 25% cutoff | Full SpecRef S=64 |
| Random gate | Flags a random set of drafts the size of the GRU gate's, over 10,000 draws (seed 10423) | Matched control for the GRU gate |
| Perfect gate | Flags exactly the wrong drafts (uses the gold answer) | Ceiling only |
| S=8 vote | Majority of the extracted answers of the draft, SpecRef S=64 and SpecRef S=8, ignoring missing answers. Without a majority, SpecRef S=64's answer, or the draft's if that is missing | Full SpecRef S=64 |
| GRU gate + vote | Drafts the GRU gate flags take the vote's answer. Others keep Phi-2 | Full SpecRef S=64 |
| Soft hint 20% and 50% | SpecRef S=64's mask, but each hidden position is fed 80% or 50% [M] blended with the draft token through `infill`'s `strength` input | Full SpecRef S=64 |
| Line plus tail: current router, GRU line, transformer line | Hide from the flagged line to the end of the draft and refill with greedy S=64. Drafts without a flagged line are kept | Exact-count entropy |
| Exact-count entropy (one per line router) | On the same flagged drafts, hide as many tokens as the line plus tail arm, choosing the highest transferred Phi-2 entropy with the existing tie order | Its line plus tail arm |
| Phi-2 draft, SpecRef S=64, SpecRef S=8 | Baselines | |

**Arenas (protocol rule 2).**
- Gates, the vote and Soft hints build on SpecRef's own mask and edits. They are compared with full SpecRef as complete policies at their own budgets, as in T3-C. The random gate is the matched-count control.
- Each line plus tail arm is compared with exact-count entropy on the same drafts and per-draft counts, as in the T5 development and test comparisons. SpecRef appears beside them only as a reference.

All LLaDA runs use greedy S=64 (S=8 for SpecRef S=8), seed `problem_seed(0, id)` and scorer `gsm8k-v3`.

**Dev 100 side table (descriptive).** The same setups on dev 100, except the Soft hints, beside the T5 development judge runs.

## Statistics

- **Primary.** GRU gate at break-even against full SpecRef S=64 on dev 400, with a two-sided exact McNemar test. Also the GRU gate against the random gate: the share of the 10,000 draws that score at or above the GRU gate.
- **Every setup** reports accuracy, fix rate among initially wrong drafts and break rate among initially correct drafts, with counts. It also reports the paired difference from its comparison with a paired problem bootstrap 95% interval (2,000 resamples, seed 10423) and an exact two-sided McNemar test. Secondary p-values are unadjusted and labeled secondary.
- **Also reported:**
  - share of drafts edited and realized masked share, with zeros for unedited drafts
  - abstentions
  - LLaDA forward passes and seconds per problem
  - GPU cost
- **Soft hints** also report mean strength, touched share, forward passes and the share of draft tokens changed (`decisions.md`, 2026-11-19).
- **GRU curve.** GRU gate accuracy when editing the top 10%, 20%, and so on up to 100% of drafts by score. It is descriptive.

## Runs

| # | Run | Data | Output | Estimated cost |
|---|---|---|---|---|
| 1 | Download Phi-2, LLaDA and GSM8K at the pinned revisions into the volume | – | volume | cents |
| 2–4 | Features and draft caches from the token IDs, with the decode check | train 500, dev 500, test 1,319 | volume cache | ~$0.30 |
| 5 | Mask check: rebuilt SpecRef masks must equal the saved masks | dev 100, test | `results/t5g_mask_check/` | cents |
| 6 | SpecRef S=64 | train 500 | `results/t5g_specref_train500/` | ~$0.70 |
| 7–14 | Fit the 8 models | train 500 | `results/t5g_fit/` | cents |
| 15 | Set the cutoffs and write `frozen.json` | train 500 | `results/t5g_fit/` | cents |
| 16 | SpecRef S=64 | dev 400 | `results/t5g_specref_dev400/` | ~$0.60 |
| 17 | SpecRef S=8 | dev 500 | `results/t5g_specref_s8_dev500/` | ~$0.10 |
| 18–19 | Soft hint 20% and 50% | dev 400 | `results/t5g_soft_hint20_dev400/`, `results/t5g_soft_hint50_dev400/` | ~$1.20 |
| 20–25 | Line plus tail and exact-count entropy for 3 routers | dev 500 | `results/t5g_linetail_dev500/` | ~$2.10 |
| 26 | Score every dev setup and replay | dev 400, dev 100 | `results/t5g_dev_eval/` | cents |
| 27 | Commit the test plan | – | this card | $0 |
| 28 | Test runs for the chosen setups (see Test) | test 1,319 | see Test | ~$3.30 |

Estimates scale the team's Modal timings (`decomp_specref_dev`, `t2_confirm400_fixed_only_dev`). Every run starts with `final: false`.

## Test

Test setups are chosen after dev 400 is scored, from train and dev results only, and recorded here in a test plan committed before any test job runs. No test outcome informs the choice. Gate, vote and gate + vote arms reuse the saved SpecRef S=64 and S=8 test edits, so they need no new GPU work. Line plus tail and Soft arms need new LLaDA runs on test.

**Test plan (committed November 30, 2026, after dev 400 scoring and before any test job).**

- **Rule.** Every setup that needs no new LLaDA run goes to test. A setup that needs a new LLaDA run goes to test only if its dev 400 accuracy is at or above its comparison: full SpecRef S=64 for the Soft hints, and its exact-count entropy arm for line plus tail. Setups that do not go are reported with their dev results and marked dev only.
- **Applied to dev 400** (`results/t5g_dev_eval/summary.json`):
  - These need no new LLaDA run, so they go to test:
    - the four gates at break-even and at 0.5
    - the entropy gate and the current router as a gate
    - the random and perfect gates
    - the S=8 vote and GRU gate + vote
    - the Phi-2 draft, SpecRef S=64 and SpecRef S=8 baselines
  - Line plus tail goes to test for all three routers, each with its exact-count entropy arm. On dev 400 the current router scored 237 against 224, GRU line 232 against 217, and transformer line 234 against 224.
  - Soft hint 20% (243) and Soft hint 50% (219) are below SpecRef S=64 (251), so both are dev only.
- **Statistics.**
  - The primary is unchanged: the GRU gate at break-even against full SpecRef S=64 on all 1,319 test drafts, with a two-sided exact McNemar test. It is reported with the share of random gates, at the same edit count, that score at or above it.
  - Every other test comparison is secondary and unadjusted, as on dev. The S=8 vote and GRU gate + vote are also labeled exploratory.
  - Every test setup is reported, including those below SpecRef.
- **Pinned LLaDA check.** The saved test SpecRef runs record no LLaDA revision. SpecRef S=64 is rerun with the pinned revision on 100 test drafts, drawn with seed 10423 from the sorted test IDs. Each edit is compared with the saved run's, and the result is reported as the number of identical edits. The gate and vote arms use the saved test runs, as pre-registered, whatever the count.

| # | Test run | Data | Output | Estimated cost |
|---|---|---|---|---|
| 28a | Gate and line router scores from the frozen fit | test 1,319 | `results/t5g_fit/predictions_test.json` (launch record in `results/t5g_predict_test/`) | ~$0.10 |
| 28b | Pinned SpecRef S=64 check | test 100 | `results/t5g_specref_pin_test100/` | ~$0.20 |
| 28c | Line plus tail mask plan | test 1,319 | `results/t5g_linetail_plan_test1319/` | cents |
| 28d | Line plus tail and exact-count entropy for 3 routers | test 1,319 | `results/t5g_linetail_test1319/` | ~$3 |
| 28e | Score every test setup and replay | test 1,319 | `results/t5g_test_eval/` | $0 |

## Launch, compute and code

- **Workspace and ledger.** Runs use a separate Modal workspace and the separate ledger `docs/compute_log_t5_gates_modal.csv`, which has its own budget check, as for T3-C and T3-D (`decisions.md`, 2026-11-28). The final compute table lists it as its own block.
- **Approval.** Every launch, GPU or CPU, writes a plan and a cost file and needs an approval file that names the approver, binds the plan's and cost's SHA-256 and states a dollar cap, copying the `t5_refine` launch flow (`t5_gates/launch.py`). A launch also refuses uncommitted code, config or data changes, or changes since the plan was written.
- **Code.** It lives in the top-level `t5_gates/` folder, with its own Modal app (`t5_gates/modal_app.py`), and tests live in `tests/`. Shared core files (`mask.py`, `pipeline.py`, `refine.py`, `modal_app.py`) are not edited, because frozen runs on both the math and code sides record their hashes. The `Makefile` and CI lint `t5_gates/`, and pytest's path includes the repository root.

## Checks

- All 500, 500 and 1,319 IDs are present exactly once, and every text matches its frozen reference.
- Every draft's token IDs decode to its frozen text.
- Rebuilt SpecRef masks equal the saved masks on dev 100 and test. If any differ, no LLaDA run starts.
- Every LLaDA load names revision `08b83a6`.
- `frozen.json` is committed, with model hashes, before any dev 400 scoring.
- No partial evaluation: a failed GPU job yields no reported numbers.
- An automated replay reproduces every reported number from the saved outcomes (protocol rule 8), and the PR names the command.
- Compute rows are in the separate ledger, and `make report-data` is rerun.
