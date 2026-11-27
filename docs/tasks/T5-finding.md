# T5-finding  Finding mistakes: checker, human labels, LLM judge, router (RQ6)
RQ: RQ6              Status: human reference frozen, checker, entropy and judge compared on it, train pilot drafted, router and masking runs waiting on human reviews and approvals    Core (`decisions.md`, 2026-11-19)
Depends on: T1 dev drafts (frozen cache `t1_frozen_v2_cap384`). Train drafts are needed for the router only ([pilot config](../../configs/draft_gsm8k_train.yaml)).
Why it matters now: on the shared dev 100, entropy at the fixed rules' count fixed 3 of 48 wrong drafts, and the fixed rules fixed 15 (PR #15). Finding the mistake looks like the bottleneck. This card measures how well each finder locates real errors, and whether masking by it improves F and B.

TA requirements (`docs/proposal/feedback.md`), all mandatory:
- An equation can be arithmetically right but the wrong reasoning step. The checker catches arithmetic slips only, so report those and reasoning errors separately.
- Evaluate on human-labeled natural errors, not on synthetic or checker labels.
- A person reviews the LLM judge's labels. The judge's labels are predictions, not ground truth.

Steps:
  1. **Checker coverage** (CPU, can land before the midway). Run `src/guide/checker.py` on the 500 frozen dev drafts. Report:
     - the share of wrong drafts with at least one flagged line
     - false alarms: the share of correct drafts where it fires
     - the flags read by hand on 20 drafts
  2. **Hand labels.** About 100 natural wrong dev drafts, including drafts the checker misses. Mark the first wrong line, and give the error type: arithmetic, wrong operation, misread question, or other. A person labels a shared subset of at least 25 a second time. Report agreement. Labels follow `docs/protocol.md` "Labels for finding mistakes".
  3. **LLM judge** from a different model family than Phi-2 and LLaDA. It marks the first wrong line and explains why, without seeing the gold answer. Compare it with the hand labels, report false alarms on correct drafts, and have a person review a random sample of at least 20.
  4. **Router.** L2 logistic regression on line features: Phi-2 line hidden states, entropy statistics, token log-probabilities, and structure. Train on train drafts, labeled per the protocol. Variants: without hidden states, with the checker flag, and entropy only as the baseline.
  5. **Evaluate every finder** (entropy, checker, judge, router, and combinations) on the hand-labeled set and on ProcessBench (GSM8K part). The headline is the catch rate on real errors at a low false-alarm rate on correct drafts, not accuracy alone.
  6. **Masking by finder** (the core part of RQ10). Mask the lines each finder flags, matched in budget to an entropy run in the same arena. Report ΔF and ΔB against entropy and against SpecRef on the shared dev subset.

Acceptance checks:
  - hand-label agreement reported
  - judge reviewed by a person
  - no evaluation on synthetic mistakes
  - finder comparisons on the same drafts
  - masking runs at matched budget within one arena

Outputs: `data/labels/*.jsonl`, `results/rq6_*/`
Feeds: Table: finding mistakes (catch rate and false alarms). T7 (finding vs fixing) needs step 2's labels.

## Checker census and annotation handoff

On the frozen 500 dev drafts, the checker flagged 62 of 247 v3-wrong drafts (25.1%) and 14 of 253 v3-correct drafts (5.5%). These describe answer-score cohorts. These census rates do not measure exact first-error detection; the frozen human reference supports the separate finder comparison. The [audit](../../results/rq6_checker_dev/README.md) records the breakdown, source hashes, parser examples and a 20-case checker review packet. Step 1's human review is pending.

Start the [blind annotation](../../data/labels/rq6/README.md) with all 48 scorer-wrong drafts in the shared pilot, mixed with 16 scorer-correct controls. The expansion brings the scorer-wrong count to 100. The supplement brings the count of unflagged scorer-wrong candidates to 100, for 111 scorer-wrong candidates and 36 controls overall. The second reader has 30 preselected overlapping cases. Selection used the answer scores and checker flags, and the packets carry only the question and numbered draft. Compare score strata separately from confirmed error types. The expansion emphasizes checker misses and has different selection than the shared pilot. Keep that sampling distinction in summaries.

The GPT-family judge prompt, pilot input, response schema and 20-case review assignment are frozen with the packets. The independent run saved 64 sealed predictions from GPT-6.1 Terra at medium reasoning. That model was available in the CLI. The [execution receipt](../../results/rq6_judge_pilot_dev/receipt.json) records the input and prediction hashes. The reference and overlap agreement were subsequently frozen and the predictions opened for the pilot comparison, as described below.

### Blind annotation intake and finder comparison

The five independent returns were locked and adjudicated before any model output was opened ([PR 25](https://github.com/VedanthR5/GUIDE/pull/25)). The frozen reference and its hashes stay in the team's private intake directory. Two readers agreed on status in 27 of 30 overlap drafts and on the first wrong line in 13 of the 16 both localized.

On the 79 adjudicated drafts, the judge found the first wrong line in 33 of 34 pilot errors, the checker in 5 of 43 and entropy's calibrated cutoff in 3 of 43. The checker found no wrong-operation or misread-question error, and those are 30 of the 43. See the [finder comparison](../../results/rq6_finders_dev/README.md).

Acceptance checks as of 2026-11-27:

| Check | Status |
|---|---|
| Hand-label agreement reported | Done on 30 overlap drafts |
| Judge reviewed by a person | **Not performed as a separate audit.** The owner asked not to schedule it. The judge was checked against blind human labels on all 64 judged drafts. Whether that meets the requirement needs team approval (`decisions.md`, 2026-11-27) |
| No evaluation on synthetic mistakes | Holds. All evaluation uses natural drafts |
| Finder comparisons on the same drafts | Done for checker, entropy and judge. Router pending verified labels |
| Masking runs at matched budget within one arena | Not run. Design proposed in `decisions.md` and needs approval |

Still open: the train arithmetic flag check, step 1's checker audit, the 100-draft label target (79 adjudicated so far), ProcessBench, the protocol router and step 6. The [open reviews](../reviews/t5-audits.md) list what each person needs to do.

### Train pilot and router status

The 200 train drafts are generated ([receipt](../../results/rq6_router_train/generation_receipt.json)): Phi-2 revision `810d367`, T1 settings, 2,024 lines, 0.23 L40S hours. 107 drafts have a correct final answer and 93 a wrong one. The [label audit](../../results/rq6_router_train/label_audit.json) finds at most 39 arithmetic positives in 36 drafts, and 62 of the 93 wrong drafts have none. A person must verify those 39 flags before the protocol router is fitted ([packet](../../data/labels/rq6_train/arithmetic_review.md)). The [fit plan](../../results/rq6_router_train/fit_plan.json) fixes the variants, PCA rank, penalty grid and operating points in advance.

A diagnostic fit on the unreviewed flags ran the whole path. It is not a result for the report. Its routers found mostly arithmetic errors and at most 4 of the 33 first errors in drafts the checker misses, at the 10% operating point. That supports the proposal in `decisions.md` to add judge labels on train drafts.

### Router data and fit

- The draft pilot config selects 200 fixed GSM8K train IDs with seed 10423 and an isolated cache. It uses the T1 prompt, generation stops, 4-bit drafting and 384-token cap. Confirm the Phi-2 revision against the [T1 record](../../results/t1_test_draft/manifest.json) before allocating compute. Record the drafts and `line_hidden.npz` hashes, feature shapes, class counts by draft and line and source of every positive. Train drafting and its receipt are tracked in [PR #33](https://github.com/VedanthR5/GUIDE/pull/33), not this branch.
- [CPU input prep](../../src/guide/router_data.py) joins token features, the optional checker flag and the hidden-state index to the same numbered lines as the review packet. The [frozen dev feature check](../../results/rq6_checker_dev/router_feature_check.json) exercises the input path without fitting. It checks 5,221 lines across 500 drafts and finds no missing token-feature rows. The saved T1 archive matches the committed merge hash and supplies 5,221 finite float16 line vectors of width 2,560 on the same original line indices.
- Use the frozen train split for fitting. The training-label function admits verified arithmetic flags and the protocol's full- or half-weight negatives from scorer-correct drafts. It leaves unverified flags, checker passes in scorer-wrong drafts, unsupported equations and dependent lines unlabeled. When qualifying positives, keep the reviewer, the input draft hash, the line ID and the numeric discrepancy in the training record. The 20-case checker review diagnoses parsing issues to watch for. Its dev labels remain outside router training.
- [Router fit and prediction](../../scripts/t5_router.py) verifies the training cohort, generation settings, cache hashes and named arithmetic reviews before fitting. It saves a train-only model and scores frozen dev lines without human labels. The path has synthetic test coverage. A protocol fit requires the separate training cache and verified arithmetic positives; consult PR #33 for the current status. Assess training-pilot class coverage before scaling. Fit PCA and feature scaling on train only and use a train-fitted L2 logistic regression. The with-hidden, without-hidden, checker-feature and entropy-only variants use the same draft IDs. Set aside dev calibration IDs outside the human evaluation packets and document the operating threshold before viewing evaluation results. Report qualified training label yield and first-line catch by error type, alongside the false alarm rate on human-reviewed clean drafts.
- The natural human evaluation and ProcessBench stay outside fitting, as do judge outputs until an approved training-label protocol says otherwise. Matched-budget score-source masking remains after router and judge evaluation.

### Finder evaluation

After locking independent human reviews, [the evaluation command](../../scripts/t5_evaluate.py) checks the same frozen draft hash and line spans for each finder. It reports exact first-error recall, false alarms on human-clean drafts, flags on scorer-correct drafts, extraction-only cases and judge agreement. The paired denominators and the checker-miss and error-type strata are explicit. Use adjudicated labels for the final natural-error comparison. First-reader-only results are preliminary. Freeze any entropy cutoff on separate dev calibration data before applying it to the evaluation packets.
