# Final report: claim-to-evidence checklist and rubric assessment

This checklist backs the final report. It maps each main claim to the record that supports it and assesses the report against the course rubric. Each claim points to a table or figure generated from the listed result record.

## Claims and evidence

| Section | Claim | Generated asset | Source record |
|---|---|---|---|
| Abstract, 5.5 | Judge suffix 62.3% vs SpecRef 55.0% and unedited 47.2% on 1,319 test problems. 225 vs 214 fixes, 26 vs 112 breaks in the complete-policy comparison | `figures/heldout.pdf`, `tables/judge_test.tex` | `results/rq6_refine_test_judge_d9a835d5d7ab_delta/metrics.json` |
| 5.5 | Where to edit: +10.7 pp [8.6, 12.9] vs same-count entropy, fix rate +21.8 pp, break rate +1.8 pp [0.5, 3.0] | `tables/judge_test_detail.tex` | same, `paired.judge_tail__vs__judge_tail_entropy` |
| 5.5 | Whether to edit: judge-gated SpecRef +4.8 pp [3.3, 6.3], 190 vs 214 fixes, 25 vs 112 breaks | `tables/judge_test_detail.tex` | same, `paired.judge_gated_specref__vs__specref` |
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
| 10 | 18.03 GPU-hours, $33.74, Delta 1.75 A100 h, judge $1.71 estimated and 2.4 s per timed request | `tables/compute.tex`, `tables/judge_dispositions.tex` | compute ledgers, test metrics |
| 10 | Credit tiers at Modal and AWS rates | `tables/compute_projection.tex` | `configs/compute_projection_final.yaml`, `configs/compute_prices.yaml` (AWS from third-party listings) |

## Rubric assessment

| Criterion | Where | Assessment |
|---|---|---|
| 1. Dataset, task, model | Section 3, Appendix A | Task, datasets with sources, model revisions and the reasons for each are stated |
| 2. Related work | Section 2 | Ten relevant papers synthesized by theme, plus four benchmark papers in Section 3 |
| 3. Methods | Section 4, Appendix A | Baseline and method are specified to replication level, including the judge prompt |
| 4. Experiment choice | Sections 1 and 5 | Three research questions, with each experiment motivated by the previous result |
| 5. Execution and discussion | Section 5, appendix | Every comparison has intervals and tests, plus hardware, timing and limitations |
| 6. Code overview | Section 7 | The pipeline is described with files and line ranges, and external code is credited |
| 7. Timeline, human work, AI use | Section 8 | Team-reported totals and confirmed roles are recorded, along with all five AI disclosure items. Stage-level hours are unavailable |
| 8. Research log | Section 9, Appendix G | Plan against execution, pivots and missing work |
| 9. Compute | Section 10, Appendix G | Measured GPU use, API cost separate, and a $450 AWS credit plan with priced tiers |
| 10. Presentation | Whole paper | Overview figure marks the main method and bypass, the held-out result is the main figure, every float is referenced. |

## Editorial closeout

- The clean MacTeX build keeps the body through page 5, right column, with References on page 6 and Appendix A on page 7. The baseline from PR #39 at ab93e97 ended on page 8, left column, shared that page with the start of References and began Appendix A on page 10.
- Vedanth supplied the member totals (22, 7 and 3 hours) and confirmed the drafted roles. The table reports totals. The handout asks for hours by stage.
- Vedanth chose the final rubric's $450 AWS amount. The course handout separately names $1,000.
- The manuscript's blinded reasoning review reports aggregate results. The underlying reviewed examples are in private annotation records.
- The router feature table exposed a wording error in the prior draft. The 16/34 figure was the best top-rank score among the three hidden-state-plus-checker fits. Across all approved feature variants, the arithmetic-label token-plus-checker fit reached 17/34. The router remains well below the judge on the same pilot.
