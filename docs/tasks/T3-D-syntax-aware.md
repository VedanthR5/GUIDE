# T3-D: Syntax-aware masking on code

RQ: RQ4, RQ2 (code). Status: todo. Focused follow-up, subject to team review.
Depends on: T3-B extraction v3 controls and frozen drafts. Reuse T3-C controls when their masks match. Do not delay T3-C, T5 or T7.

## Question

Does cutting across Python statements contribute to SpecRef's high break rate?

SpecRef hides about 80% of MBPP code. It fixes 6 of 326 failing drafts and breaks 38 of 174 passing drafts ([T3 control](T3-code.md)). Its math window can split expressions and its position-150 rule can cut through a statement or block. The midway reviewer asked whether code structure explains some of the damage.

We expect masking complete code units to break fewer working programs at the same token count. It may also improve logic repairs. At an 80% budget, too little code may remain visible for either policy to work well.

## Comparisons

Use the same cached Phi-2 drafts, extraction v3, pinned LLaDA revision, greedy S = 64 and base/Plus harnesses as T3-B. Do not redraft or change the prompt, cap or scorer.

| Target count per draft | Existing reference | New mask |
|---|---|---|
| Full SpecRef count | Full SpecRef | Syntax-aware |
| T3-C selective TopK count (30% target) | TopK | Syntax-aware |

For each syntax-aware mask, compare against token-level TopK at its **actual** hidden count, even at the high budget. This controls for edit size and avoids attributing differences from SpecRef's extra math and tail rules to syntax alone. Reuse an existing edit only when the draft, mask, refiner settings and seed match exactly. Full SpecRef keeps its natural mask. If the counts differ, describe that comparison as descriptive rather than exact-count.

## Mask construction

1. Parse the executable draft with Python's AST. Include the frozen prompt prefix when parsing a continuation and translate spans back to the editable draft. Never mask prompt tokens.
2. Use non-overlapping complete statements inside function bodies. Recurse into compound statements while keeping their headers, function signatures and leading indentation visible. Keep multiline statements together. Map spans onto LLaDA tokens using the frozen tokenizer. Exclude tokens crossing protected boundaries and handle UTF-8 byte versus character offsets correctly.
3. Score each unit by mean transferred Phi-2 entropy. Choose complete units to get as close as possible to the target without exceeding it. Maximize the covered token count, then summed entropy, with stable source-order ties. Do not fill gaps with isolated tokens. Record the target, actual count, gap and eligible token count. The high budget may be unreachable with protected structure.
4. If parsing fails, use a fixed line-level fallback on the retained draft. Keep indentation visible and group multiline spans when tokenization permits. Use an empty mask if there is no safe unit. Keep these cases in the overall denominator and report them separately. Fallback results are not evidence for AST masking.

Check the policy on all 90 MBPP validation tasks. Measure budget gaps and fallback frequency. If the full SpecRef count is impractical, use the exact-actual-count entropy control for the placement question and retain full SpecRef as a descriptive reference. Freeze choices before new held-out comparisons.

## Measurements

- Primary: paired break-rate difference against exact-count entropy among initially passing drafts.
- Secondary: fix rate among failing drafts, pass@1, actual masked share, forward passes, runtime and cost. Report counts, paired 95% bootstrap intervals and exact McNemar tests.
- Record parse and compile success before and after editing, extraction failures separately and test failures on code that still parses. Count breaks that introduce invalid syntax and breaks that leave valid but incorrect code.
- Report initially parseable and unparseable cohorts, fallback frequency, empty masks and budget gaps. Do not drop failures.

Fewer breaks at equal counts would support syntax-aware placement as a policy. This comparison does not isolate statement grouping from the protection of indentation and headers. If both policies struggle at high budgets but improve at 30%, edit size may matter more. If code still parses but fails tests, syntax preservation alone is insufficient.

## Execution and checks

Start with CPU mask construction and MBPP validation. Before new inference, commit the policy, fallback, validation budget findings, configs, primary endpoint and compute estimate. Use the normal YAML and logged launcher once implemented. No new command exists yet.

This study was motivated by code test results already seen. Record it as a post-hoc follow-up, retain all earlier results and make no choices using new held-out outcomes. Team review is required before the held-out comparison.

Acceptance:
- Test spans and protected tokens on nested blocks, multiline statements, Unicode, malformed drafts and empty masks.
- Verify frozen draft hashes, IDs, refiner settings and harness across arms. Assert equal actual counts for each exact-count entropy pair.
- Save reproducible per-problem results, paired comparisons and failure categories. Have a second person spot-check results before paper use (protocol rule 8).
- Log compute and keep T3-C, T5 and T7 moving.

Compute estimate: T3-B v3 refinement took 0.29 L40S GPU-hours for both test benchmarks. Measure validation runtime first and estimate the new cost from distinct masks and observed passes. Check the remaining monthly budget. Start with MBPP and extend to HumanEval under the frozen plan only if time and compute permit.

Outputs: dedicated `results/t3d_*/` directories with manifests, masks, budget gaps, outcomes and paired summaries.
Feeds: a short code placement table for RQ4 with fix/break rates and newly invalid code. No new research question is needed.
