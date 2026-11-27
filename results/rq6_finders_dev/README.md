# RQ6 finder comparison on the frozen human reference (dev)

The LLM judge found the first wrong line in 33 of 34 drafts with a human-localized error. The arithmetic checker and token entropy each found it in about one draft in eight. Pilot only for the judge, and its human audit is still open.

A finder reads a Phi-2 draft and flags lines. Its decision is the first line it flags. "Exact" means that line is the first wrong line the human reference marks. "Clean fire" counts drafts the readers found free of errors where the finder still flagged something.

| Finder | Exact first error | Flags at or before the error | Clean fire |
|---|---|---|---|
| Arithmetic checker | 5 of 43 | 5 of 43 | 0 of 20 |
| Entropy, cutoff at 10% fire rate | 3 of 43 | 9 of 43 | 1 of 20 |
| Entropy, highest line (always fires) | 6 of 43 | 41 of 43 | 20 of 20 |
| LLM judge (64 pilot drafts) | 33 of 34 | 34 of 34 | 1 of 16 |

Numbers come from [summary.json](summary.json), built by `scripts/t5_compare.py evaluate`.

- **Reference.** 79 adjudicated dev drafts (64 pilot, 15 expansion): 43 localized errors, 20 clean, 14 unlocalizable (off-topic or cut off) and 2 extraction-only (the reasoning is fine and the scorer read the wrong number). Unlocalizable and extraction-only drafts are counted separately and never as clean. The expansion oversamples checker misses, so pooled rates describe this sample.
- **Error types.** 12 arithmetic, 19 wrong operation, 11 misread question and 1 other. The checker found 5 of the 12 arithmetic errors and none of the other 31. The judge found 11 of 11, 12 of 13 and 9 of 9 on the pilot.
- **Checker misses.** On the 24 pilot errors in drafts with no checker flag, the judge found 24. Entropy's highest line found 5 of 33 across both cohorts.
- **Entropy.** Its highest-entropy line comes before the first error in 35 of 43 drafts. It marks uncertainty near the start of a solution, not the mistake.
- **Paired tests** on the 34 pilot errors: judge against checker 33 vs 5, judge against the entropy cutoff 33 vs 3 (exact McNemar p below 0.001 for both). Checker against entropy shows no detectable difference at this sample size.
- **Cutoffs** were fixed in [calibration.json](calibration.json) on 334 dev drafts outside every human packet, using no human label, and committed before the evaluation ran.

## Limits

- The judge audit by a person (20 drafts) and the checker audit are still open. See [the open reviews](../../docs/reviews/t5-audits.md).
- The adjudicator was also one of the two primary readers, and the reference equals the primary labels on all 64 pilot drafts. Scored against the second reader alone, the judge matched 6 of 7 first lines, the same as the two human readings matched each other. Seven drafts is too few to say more.
- 3 of the 20 clean drafts are cases where the reader, the scorer and the judge agree with each other and disagree with the benchmark answer.

## Masks a finder would produce

[mask_preview.json](mask_preview.json) (`scripts/t5_mask_preview.py`) is a CPU count of tokens on the 62 nonempty pilot drafts. No draft was refined. Hiding everything from the judge's line to the end covers the first error and all reader-marked dependents in 31 of 31 wrong drafts while hiding 50% of their tokens, and leaves 12 of 16 correct-answer drafts untouched. The proposed refinement design is in `docs/decisions.md` (2026-11-27).
