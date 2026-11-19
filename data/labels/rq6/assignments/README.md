# Independent human annotation assignments — T5/RQ6

These are **blinded subsets** of the existing frozen reviewer packets. They are assignment copies only. The original `pilot.jsonl`, `expansion.jsonl`, `second_reader.jsonl`, judge predictions and result files remain unchanged.

## First-pass work

| Assignment | Reader | Size | Files |
| --- | --- | ---: | --- |
| Primary A pilot | Vedanth (actual reviewer identity at submission) | 32 | `primary_a_pilot.md`, `primary_a_pilot.jsonl`, `primary_a_pilot_responses.csv` |
| Primary B pilot | Different team member | 32 | `primary_b_pilot.md`, `primary_b_pilot.jsonl`, `primary_b_pilot_responses.csv` |
| Primary A expansion overlap | Same Primary A reader | 7 | `primary_a_expansion_overlap.*` |
| Primary B expansion overlap | Same Primary B reader | 8 | `primary_b_expansion_overlap.*` |
| Independent second-reader | A third human, distinct from both primary readers | 30 | Use the **existing** `../second_reader.md`, `../second_reader.jsonl`, `../second_reader_responses.csv` |

The two pilot sets are disjoint and exhaust the original 64 records. Assignment stratification was performed using the frozen scorer-derived correctness flags without exposing per-case flags to readers. Each pilot reader has an equal mix of the two preselected sampling strata, with the predetermined pilot overlap also balanced between readers. The 15 additional expansion assignments cover the second-reader cases that are not in the pilot; they can be done after the pilot if needed, but agreement on all 30 cases requires them.

## Human process

1. Each primary reader works alone from their assigned `.md` and fills only their `_responses.csv`. Record `status` as `localized`, `no_error`, or `unlocalizable`, first wrong `L###` when applicable, error category, dependents (or `NONE` / `?`), independent later errors, and short rationale. Keep ID and SHA columns unchanged.
2. The third reader independently reviews the original second-reader packet with no access to any first-pass labels. Nobody is assigned the same draft twice as an independent rater.
3. The coordinator locks each CSV against its corresponding JSONL with `python scripts/t5_review.py submit --packet <assignment.jsonl> --responses <filled.csv> --reviewer "Actual name" --out <unique_locked.jsonl>`. Use non-overlapping output paths. Never invent a human reviewer name.
4. For agreement, pass **all four** primary locked JSONL files through `--primary` and the third reader's 30-case locked JSONL through `--secondary`, using `../second_reader.jsonl` as the overlap packet. Adjudicate disagreements after independent labels are frozen. The judge predictions remain sealed until then.

## Source integrity

Frozen original pilot blob: `f16498c76bef19216e8fe236dd909dad66e494d8`. Original expansion blob: `77689a07eac1987e88062671f288ba3ce122872f`. Original second-reader blob: `91fe4af18f4079eb518a72cb5dc556a3d1d7e316`. This assignment operation only copies existing IDs, questions, line texts and offsets; it does not fill or infer labels. The existing `results/decomp_specref_dev/outcomes.csv` was used by the coordinator solely to balance the pilot sampling strata. Do not show correctness strata or gold answers in reviewer materials.
