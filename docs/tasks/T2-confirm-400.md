# T2-confirm-400  Fixed-rule placement at an exact count (RQ3)

Status: complete on the 400-draft confirmation. Second-person review is pending for paper use. Depends on the paired development pilot in [PR #15](https://github.com/VedanthR5/GUIDE/pull/15)
and the direction in the [phase decision](https://github.com/VedanthR5/GUIDE/blob/ff62346/docs/decisions.md).
The component ablations in [PR #16](https://github.com/VedanthR5/GUIDE/pull/16) motivated treating the math window and tail as a single fixed policy for this confirmation.

## Hypothesis and scope

On initially wrong drafts, hiding the tokens selected by SpecRef's fixed rules will fix more answers than hiding the same number of tokens selected by Phi-2 entropy. The pilot fixed 15 of 48 wrong drafts under the fixed rules and 3 of 48 under entropy. This comparison tests mask placement at the fixed rules' natural count, a count that varies by draft.

Use the exact complement of the shared pilot 100 within the 500 cached GSM8K dev drafts. The IDs in both configs must equal the sorted dev IDs after excluding the IDs in both pilot outcome files. Check that the two pilot lists agree with their saved manifest and configured subset, that the 400 have no overlap with the 100 and that their union exhausts the cache. All runs are dev. No draft generation, further calibration, additional inference arms or test analysis are part of this card.

| Arm | Unique run destination in `guide-data/results/` | Placement |
|---|---|---|
| Fixed | `t2_confirm400_fixed_only_dev` | Union of the strict math window (±2 tokens) and the tail starting at zero-based index 150 |
| Entropy | `t2_confirm400_count_entropy_dev` | Highest transferred entropy among all draft positions, with the fixed rules supplying only the exact count |

Freeze the same cache, tokenization and masking implementation as the pilot. Use greedy LLaDA-8B-Instruct at S = 64, seed 0, the pilot model revision and `gsm8k-v3`. [Input hashes](../../results/t2_confirm400_preregistration.json) record the cache, ID lists, configs and source. Before launch, reproduce both masks on CPU, check equal counts on every draft, confirm no active GUIDE GPU job or existing destination, and reserve budget for both launches together. Use the existing Modal launcher on L40S and monitor wall time against the combined budget reservation.

## Analysis fixed before inference

- Primary endpoint is the paired difference in fix rate (fixed rules minus entropy) among drafts the frozen scorer marks wrong. Record each arm's numerator and denominator, the number fixed only by each arm and the two-sided exact McNemar p-value. The directional hypothesis is confirmed if the difference is positive and the exact p-value is below 0.05.
- Secondary endpoints are paired differences in final accuracy across all 400 drafts and in break rate among initially correct drafts, using the same subtraction order. Report both discordant directions, exact two-sided McNemar p-values and arm-level counts. The secondary tests are descriptive and use no multiplicity adjustment. A positive difference in break rate means more damage under the fixed rules.
- Give 95% intervals for each paired difference using the repository's paired percentile bootstrap over eligible draft pairs (2,000 draws, seed 0). Also give a conservative exact 95% interval by subtracting the joint bounds for the two discordant proportions, using 97.5% Clopper–Pearson intervals for each proportion with a Bonferroni bound.
- Report each arm's mean whole-draft masked share, actual forward passes and seconds per problem, plus launcher wall time and estimated GPU cost. For each draft compute the size of the intersection and union of the two masks. Report pooled intersection divided by pooled union, the mean per-draft intersection-over-union among nonempty unions, the number of empty unions and the number of identical masks. These measure agreement between masks. Actual error coverage requires T5 labels.
- Verify every saved draft and edit against the frozen scorer, compare saved views and counts to the CPU masks, verify identical per-draft inputs and hidden counts, confirm Eq. 1, and record the model revision read inside each live container. Ask a second person to review sampled edits before paper use.

Publish the complete confirmation result regardless of direction, including inconclusive outcomes. Keep the original 100-draft pilot as a separate analysis. The new runs have `final: false` and feed a dedicated generated summary in `results/t2_confirm400_summary.json`.

## Run record

Both arms finished on L40S from the [preregistration commit](https://github.com/VedanthR5/GUIDE/commit/54a38c512316cccbefffc4fd4468522e15bd622a).
The [generated summary](../../results/t2_confirm400_summary.json) contains the paired results and five IDs for human review.
The [per-draft mask counts](../../results/t2_confirm400_masks.csv) and [launch budget](../../results/t2_confirm400_budget.json)
are available alongside the raw outcomes, runtime revision records and CPU verifications in the two run folders.

With the frozen cache, the pinned tokenizer, and the project's development dependencies installed,
run `python scripts/t2_confirm400_checks.py --markdown` to regenerate the result table and repeat the CPU checks.
The remote drafts file was re-downloaded after both returns and matched its prelaunch copy byte for byte.

[Fixed rules on Modal](https://modal.com/apps/vedanthr5/main/ap-HfaUm2Yv7z8HPUKztKaBvH) ·
[Entropy on Modal](https://modal.com/apps/vedanthr5/main/ap-quiZRlxFW7KEVMpAlBe5kS)
