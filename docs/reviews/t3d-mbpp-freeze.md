# T3-D MBPP-first freeze for team review

**Decision requested.** Review the frozen MBPP-only comparison. Authorize a held-out launch separately after the worker and grading preflight. This follow-up was motivated by the saved T3-B and T3-C results. The new policy and budgets were checked using only the 90 MBPP validation drafts. [Proposed manifest](../../results/t3d_mbpp_test_freeze/manifest.json)

## Comparison

Use the 500 frozen MBPP extraction-v3 drafts and existing 221-task MBPP+ mapping. Keep the pinned LLaDA revision, greedy 64-step decoding, seed 0 and frozen base and Plus harnesses. At each of two target counts, decode the syntax-aware mask and an entropy mask with exactly the same actual count on each draft. The targets come from the frozen selective TopK and full SpecRef masks. The archived outputs from those original policies provide descriptive references at their natural budgets.

Keep complete statements together while protecting headers, indentation and prompt tokens. When extraction fails, use the deterministic logical-line fallback. Record its results separately. A draft with no eligible unit remains in the denominator and its original text is reused. Deduplicate only identical masks on the same draft under the same frozen refiner settings.

## Endpoints and checks

The primary endpoint is the paired difference in base break rates among initially passing drafts, for each target. Report paired bootstrap intervals and exact McNemar tests, and retain all four policies. Report fixes and pass rates, masked share, gap to target, parser and compiler outcomes, extraction failures, forward passes, runtime and cost. Breaks that yield invalid code and breaks on valid code that fails tests should be visible separately. Confirm exact-count pairing and cohort identity before inference. Use the same matching on the Plus cohort as a secondary check.

## Validation and scope

The saved validation plan records mask positions and budget gaps for every draft. The execution and grading receipts preserve the measured runtime and frozen Seatbelt results. The manifest projects aggregate held-out decode time from the observed validation decode time per draft, adds 50% headroom and five startup minutes, then rounds the reservation up to the next 15 minutes. CPU grading is separate. [Mask plan](../../results/t3d_validation/mask_plan.json) · [GPU receipt](../../results/t3d_validation/refinement.json) · [Validation grades](../../results/t3d_validation/grading.json) · [Separate compute ledger](../compute_log_t3d_modal.csv)

The proposed run uses an L40S in Shiva's Modal workspace. Confirm the allowance and manifest in review before staging held-out jobs. HumanEval remains outside this MBPP-first proposal. No new held-out masks, edits or grades were generated for T3-D.
