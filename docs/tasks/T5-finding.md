# T5-finding  Finding mistakes: checker, human labels, LLM judge, router (RQ6)
RQ: RQ6              Status: finder comparison, protocol and judge-supervised routers, ProcessBench check and judge- and router-guided refinement done on dev and reproduced automatically. Frozen held-out refinement completed and verified. Checker audit deferred    Core (`decisions.md`, 2026-11-19)

The frozen follow-up evaluated every GSM8K test draft. Judge suffix improved accuracy and repair rates over exact-count entropy, with a small increase in breaks. On the saved SpecRef edits, the judge gate prevented more breaks than fixes it forfeited. The held-out results measure final-answer correctness. [Frozen follow-up](T5-test-confirmation.md) · [Verified test results](../../results/rq6_refine_test_judge_d9a835d5d7ab_delta/report.md)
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

## Results as of 2026-11-27

**The LLM judge is the finder that works, and it turns T7's oracle result into a practical policy.** Hiding everything from the judge's flagged line to the end of the draft fixed 19 of 48 wrong drafts on the shared dev 100 and broke 1 of 52 right ones, at a 27% masked share. Full SpecRef fixed 19 and broke 6 at 87%. Entropy at the same per-draft token count fixed 4 (17 against 1 discordant drafts, p = 0.0001). The cheap learned router did not get close to the judge: training labels, hidden states and a larger training set made no detectable difference.

| Finder | Exact first error (43 localized reference drafts) | Fires on clean drafts | Refinement on the shared 100, line plus tail: fixes / breaks |
|---|---|---|---|
| Arithmetic checker | 5 of 43 | 0 of 20 | not run (abstains on most drafts) |
| Entropy, 10% cutoff | 3 of 43 | 1 of 20 | 4 / 2 (at the judge's per-draft count) |
| Router, judge labels, 500 drafts, 10% cutoff | 11 of 43 | 2 of 20 | 9 / 2 |
| LLM judge | 33 of 34 (pilot) | 1 of 16 | **19 / 1** |
| Full SpecRef, no finder | | | 19 / 6 |

- **Finder-guided refinement** ([results](../../results/rq6_refine_dev/README.md)). The judge's line plus tail beats entropy at the same count (where to edit), beats a finder-free suffix at the same mean share by 9 points (whether to edit, p = 0.04), and beats the judge's line plus its numerically traced dependents by 12 points (how much to rewrite, p = 0.002). Against full SpecRef it is 5 points ahead, which 100 drafts cannot separate (p = 0.36). An offline gate on the saved SpecRef edits that skips every draft the judge calls clean keeps 18 of 19 fixes and cuts breaks from 6 to 1 (CPU only).
- **Router** ([results](../../results/rq6_router_dev/README.md)). Judge labels give 89 positive train lines in 78 of 200 drafts, 54 of them non-arithmetic. Verified arithmetic flags give 24 in 23 drafts. Neither label source, hidden states nor the 500-draft cohort made a detectable difference on the reference. The full router does beat an entropy-only router (for example 16 against 3 discordant drafts at top-1, p = 0.004). On held-out train folds the 500 cohort gained at most 2.5 points, below the pre-registered 5-point rule, so no drafts toward 1,000 were made.
- **External check** ([ProcessBench](../../results/rq6_processbench/README.md)). The judge holds up on independent labels: exact first step in 172 of 207 erroneous solutions and no flag on 187 of 193 correct ones (F1 0.89, against 0.79 to 0.93 for the critic models in the ProcessBench paper, with a different prompt and format). It beats the best router's top line by 93 against 10 discordant solutions. Router cutoffs set on Phi-2's own drafts do not transfer to other models' solutions. The routers flag nearly all 193 correct ProcessBench solutions, because Phi-2 finds foreign text far less likely. The ranking transfers: the best router's top line is the labeled first wrong step in 89 of 207 erroneous solutions, entropy's in 56.
- **Arithmetic flags on train.** A person rejected 15 of the checker's 39 train flags as parsing artifacts or correct rounding.

### Acceptance checks as of 2026-11-27

| Check | Status |
|---|---|
| Hand-label agreement reported | Done on 30 overlap drafts |
| Judge reviewed by a person | **Waived and replaced** on the owner's direction (`decisions.md`, 2026-11-27). The separate 20-case audit was not performed. The judge was checked against blind human labels on all 64 judged pilot drafts |
| No evaluation on synthetic mistakes | Holds. Human reference and ProcessBench are natural errors |
| Finder comparisons on the same drafts | Done for checker, entropy, judge and 15 routers on the 79-draft reference, and on ProcessBench |
| Masking runs at matched budget within one arena | Done in the selective-math arena: every finder arm has an entropy control at the identical per-draft count |
| Step 1 checker audit | **Deferred** by team decision (`decisions.md`, 2026-11-27). Not performed, so step 1's audit check stays open |
| Judge-label router audit (20 train drafts) | **Not required.** Replaced by measured first-line precision of the judge: 32 of 42 (API) and 33 of 40 (Codex) on the human reference, 172 of 206 on ProcessBench. Not performed |
| Numerical verification (protocol rule 8) | **Replaced for T5** by independent automated reproduction ([verification.json](../../results/rq6_verification.json)) and ChatGPT's reported recalculation at `3045a9f`. No human numerical review was performed |

On 2026-11-29 the team approved the finder comparison, router summaries, ProcessBench summaries and the development refinement run for the final report and marked them `final: true` (`decisions.md`). Superseded runs and diagnostic fits stay non-final.

### Compute and cost

| Job | Platform | Time | Cost |
|---|---|---|---|
| Train pilot drafts (200) | Modal L40S | 0.23 h | $0.45 |
| Train extension drafts (300) | Modal L40S | 0.35 h | $0.69 |
| ProcessBench Phi-2 features (400) | Modal L40S | 0.04 h | $0.08 |
| Judge-guided refinement (262 masks) | Modal L40S | 0.19 h | $0.37 |
| Router-guided refinement (124 masks) | Modal L40S | 0.10 h | $0.19 |
| Judge, API transport (1,068 calls: 64 check, 104 dev, 500 train, 400 ProcessBench) | OpenAI API | about 2.5 s per call | 838,996 input and 132,457 output tokens, billed to the owner's OpenAI account |
| Routers (fit and score) | laptop CPU | seconds | none |

The teacher's cost (the judge) is separate from the student's (the router). The router scores a draft in under half a millisecond on a CPU, once the Phi-2 drafting pass has produced its features.

### Train pilot, cohort and labels

The 200 train drafts ([receipt](../../results/rq6_router_train/generation_receipt.json)) and a 300-draft extension form a nested 500 cohort ([receipt](../../results/rq6_router_train/generation_receipt_500.json), `scripts/t5_train_cohort.py`). The pilot cache was never redrafted. The [fit plan](../../results/rq6_router_train/fit_plan.json) and the [judge fit plan](../../results/rq6_router_train/fit_plan_judge.json) were committed before the respective fits. The judge's train labels are in `data/labels/rq6_train/judge_predictions_train500.jsonl`. The API transport of the frozen judge agreed with the Codex transport on status in 62 of 64 pilot drafts and matched the human first line in 32 of 34 against Codex's 33 ([check](../../results/rq6_judge_pilot_dev/api_transport_reference.json)). The diagnostic fit on unreviewed flags remains a diagnostic and is not reported.

### Router data and fit

- The draft pilot config selects 200 fixed GSM8K train IDs with seed 10423 and an isolated cache. It uses the T1 prompt, generation stops, 4-bit drafting and 384-token cap. Confirm the Phi-2 revision against the [T1 record](../../results/t1_test_draft/manifest.json) before allocating compute. Record the drafts and `line_hidden.npz` hashes, feature shapes, class counts by draft and line and source of every positive. Train drafting and its receipt are tracked in [PR #33](https://github.com/VedanthR5/GUIDE/pull/33), not this branch.
- [CPU input prep](../../src/guide/router_data.py) joins token features, the optional checker flag and the hidden-state index to the same numbered lines as the review packet. The [frozen dev feature check](../../results/rq6_checker_dev/router_feature_check.json) exercises the input path without fitting. It checks 5,221 lines across 500 drafts and finds no missing token-feature rows. The saved T1 archive matches the committed merge hash and supplies 5,221 finite float16 line vectors of width 2,560 on the same original line indices.
- Use the frozen train split for fitting. The training-label function admits verified arithmetic flags and the protocol's full- or half-weight negatives from scorer-correct drafts. It leaves unverified flags, checker passes in scorer-wrong drafts, unsupported equations and dependent lines unlabeled. When qualifying positives, keep the reviewer, the input draft hash, the line ID and the numeric discrepancy in the training record. The 20-case checker review diagnoses parsing issues to watch for. Its dev labels remain outside router training.
- [Router fit and prediction](../../scripts/t5_router.py) verifies the training cohort, generation settings, cache hashes and named arithmetic reviews before fitting. It saves a train-only model and scores frozen dev lines without human labels. The path has synthetic test coverage. A protocol fit requires the separate training cache and verified arithmetic positives; consult PR #33 for the current status. Assess training-pilot class coverage before scaling. Fit PCA and feature scaling on train only and use a train-fitted L2 logistic regression. The with-hidden, without-hidden, checker-feature and entropy-only variants use the same draft IDs. Set aside dev calibration IDs outside the human evaluation packets and document the operating threshold before viewing evaluation results. Report qualified training label yield and first-line catch by error type, alongside the false alarm rate on human-reviewed clean drafts.
- The natural human evaluation and ProcessBench stay outside fitting, as do judge outputs until an approved training-label protocol says otherwise. Matched-budget score-source masking remains after router and judge evaluation.

### Finder evaluation

After locking independent human reviews, [the evaluation command](../../scripts/t5_evaluate.py) checks the same frozen draft hash and line spans for each finder. It reports exact first-error recall, false alarms on human-clean drafts, flags on scorer-correct drafts, extraction-only cases and judge agreement. The paired denominators and the checker-miss and error-type strata are explicit. Use adjudicated labels for the final natural-error comparison. First-reader-only results are preliminary. Freeze any entropy cutoff on separate dev calibration data before applying it to the evaluation packets.
