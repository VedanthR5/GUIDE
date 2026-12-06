# Final report: claim-to-evidence checklist and rubric assessment

This checklist maps the final report's claims to their evidence and records the checks against the course rubric and grader feedback.

## Claims and evidence

| Section | Claim | Generated asset | Source record |
|---|---|---|---|
| Abstract, 5.5 | Judge suffix 62.3% vs SpecRef 55.0% and unedited 47.2% on 1,319 test problems. 225 vs 214 fixes, 26 vs 112 breaks in the complete-policy comparison | `figures/heldout_followup.pdf`, `tables/judge_test.tex` | `results/rq6_refine_test_judge_d9a835d5d7ab_delta/metrics.json` |
| 5.5 | Where to edit: +10.7 pp [8.6, 12.9] vs same-count entropy, fix rate +21.8 pp, break rate +1.8 pp [0.5, 3.0] | `tables/judge_test_detail.tex` | same, `paired.judge_tail__vs__judge_tail_entropy` |
| 5.5 | Whether to edit: judge-gated SpecRef +4.8 pp [3.3, 6.3], 190 vs 214 fixes, 25 vs 112 breaks | `tables/judge_test_detail.tex` | same, `paired.judge_gated_specref__vs__specref` |
| 4, 5.5, E | Learned line routers gain 5.0–5.6 points over their own exact-count controls. Absolute accuracy is 55.3–55.8% at 28.4–30.1% mean masking | `figures/heldout_followup.pdf`, `tables/followup_placement.tex` | `results/t5g_test_eval/summary.json` |
| 4, 5.5, E | GRU edits above the train-only break-even threshold. On test the rule selects 67% of drafts, answers 55.5% correctly and breaks 68 vs 112 for SpecRef | `tables/followup_gates.tex`, `figures/gru_gate_sweep.pdf` | `results/t5g_fit/frozen.json`, `results/t5g_test_eval/summary.json` |
| 5.1, Figure 2 | Before-and-after examples on GSM8K test problems 376 (SpecRef and GUIDE repair) and 19 (SpecRef breaks, judge leaves the draft unchanged) | Body example box | Frozen draft cache and `results/specref_topk_s64_test/per_problem.jsonl` (checksum in `verification.json`). GUIDE and judge-gated outcomes from `results/rq6_refine_test_judge_d9a835d5d7ab_delta/outcomes.csv` (judge-gated SpecRef is correct on 19 only if the edit was withheld, and on 376 only if it was applied) |
| 1, 5.5 | Both decisions together: judge gate +4.8 over SpecRef, GUIDE +2.6 [0.6, 4.5] over judge-gated SpecRef (p = 0.014), +7.4 over SpecRef. Judge gate prevented 87 of 112 breaks | `figures/heldout_followup.pdf`, `tables/judge_test_detail.tex` | test metrics, `paired.judge_tail__vs__judge_gated_specref` |
| 5.5 | Against SpecRef the break difference is clear and the fix difference is not (p = 0.46) | `tables/judge_test_detail.tex` | same, `paired.judge_tail__vs__specref` |
| 5.5 | Finder-free suffix 55.2% vs 55.0% SpecRef, 28 vs 112 breaks, lower on development | `tables/judge_test.tex`, `figures/judge_dev.pdf` | test metrics, `docs/reviews/closeout/judge_refinement.tsv` |
| 5.1 | Replication within one point of the paper, F 30.7%, B 18.0% | `tables/replication.tex` | `results/specref_topk_s64_test/` |
| 5.2 | No uncertainty rule reduced breaks on the pilot. Fixed rules on: about a third repaired | `figures/fb_vs_budget_dev.pdf`, appendix B tables | dev pilot runs in `results/index.csv` |
| 5.2 | Exact-count placement: 52 vs 26 fixes, 15 vs 5 breaks, +4.0 pp with interval reaching zero | `tables/placement_confirmation.tex` | `results/t2_confirm400_summary.json` |
| 5.3 | First line 0/31, dependents 11/31 vs 1/31, +32.3 pp [16.1, 48.4], p = 0.002 | `tables/human_oracle.tex`, `tables/oracle_paired.tex` | `results/rq9_oracle_07303cd70596af8f/closeout.json` |
| 5.3 | Blinded review: 3/8 correct answers, 3/8 first error repaired, 2/8 full repairs, 3/8 new errors | `tables/reasoning_review.tex` | `reasoning_review_summary.json` |
| 5.3 | 19 of 20 hard masks fixed drafts without full coverage. Break parameter not identified. No predictive validation | `tables/saved_mask_coverage.tex` | `closeout.json` `model_assessment` |
| C | 5 no-error and 12 unlocalizable exclusions | prose | `closeout.json` `cohort` |
| C | Judge suffix proxy 18/31 vs 11/31, judge start matched the human line on 30/31 | `tables/oracle_proxy.tex` | `results/rq6_refine_dev/oracle_tail_proxy.json` |
| 5.4 | Judge 33/34 (Codex) and 32/34 (API), 1/16 clean flagged | `tables/error_finders.tex`, `tables/judge_transport.tex` | `results/rq6_finders_dev/summary.json`, `results/rq6_judge_pilot_dev/api_transport_reference.json` |
| 5.4 | Router supervision 24/89/211 lines, best 9/34 at cutoff and 17/34 at top rank across the feature variants | `tables/router_labels.tex`, `tables/router_development.tex`, `tables/router_features.tex` | `results/rq6_router_train/label_yield.json`, `results/rq6_router_dev/` |
| 5.4 | ProcessBench judge 172/207 and 187/193. Router cutoff 9/193 unflagged, top rank 89/207 | `tables/router_processbench.tex` | `results/rq6_processbench/` |
| 5.6 | SpecRef on code, selective masks, Soft, statement masks with requested vs realized share, empty masks, compiled breaks | `figures/code_breaks.pdf`, appendix F tables | `results/t3c_comparison/`, `results/t3d_mbpp_test/` |
| 5.6 | Extraction fix after held-out results, no validation change | prose | `docs/decisions.md` 2026-11-19 |
| 10 | 21.77 GPU-hours, $41.04 estimated platform charges, Delta 1.75 A100 h, judge $1.71 estimated and 2.4 s per timed request | `tables/compute.tex`, `tables/judge_dispositions.tex` | compute ledgers, test metrics |
| 10 | Credit tiers at Modal and AWS rates | `tables/compute_projection.tex` | `configs/compute_projection_final.yaml`, `configs/compute_prices.yaml` (AWS from third-party listings) |

## Rubric assessment

| Criterion | Where | Assessment |
|---|---|---|
| 1. Dataset, task, model | Section 3, Appendix A | Task, datasets with sources, model revisions and the reasons for each are stated |
| 2. Related work | Section 2 | Explains masked prediction, uncertainty, step supervision and error localization through the existing citations |
| 3. Methods | Section 4, Appendices A and E | Baseline, judge prompt, matched controls and the train-only break-even rule |
| 4. Experiment choice | Sections 1 and 5 | Three research questions, with each experiment motivated by the previous result |
| 5. Execution and discussion | Section 5, appendix | Headline comparisons have paired intervals and tests. The appendix records hardware, timing and limitations |
| 6. Code overview | Section 7 | The pipeline is described with files and line ranges, and external code is credited |
| 7. Timeline, human work, AI use | Section 8, Appendix G | Team-confirmed estimates by person and stage, roles, tools used, tests, saved-output replay and blinded human review of edited reasoning |
| 8. Research log | Section 9, Appendix G | Plan against execution, pivots and missing work |
| 9. Compute | Section 10, Appendix G | Measured GPU use, API cost separate, and a $450 AWS credit plan with priced tiers |
| 10. Presentation | Whole paper | Overview figure marks the main method and bypass, the held-out result is the main figure, every float is referenced. |

## Grader feedback and editorial closeout

- [Midway feedback](../midway/feedback.md): Section 2 explains how the prior methods work. Sections 4 and 5.5 explain what the learned gate does and show when abstaining improves the balance of fixes and breaks. Appendix E shows a verified repair and break. Discussion and Conclusion identify the error-type and initial-uncertainty breakdown of refinement outcomes as future work. The existing error-type strata measure localization.
- [Proposal feedback](../proposal/feedback.md): Sections 3 and 5.4 describe natural human-labeled errors and compare judge predictions with human labels. Appendix D explains the limits of arithmetic supervision. Section 5.3 and Appendix C trace downstream errors and human review of revised reasoning. Sections 8–10 and Appendix G document the research scope, effort by person and stage, verification and measured compute.
- [Course rubric](../../rubrics/final-report.md): Vedanth chose the final rubric's $450 AWS amount. The course handout separately names $1,000. The report uses the official template and ends its six-page body before References.
