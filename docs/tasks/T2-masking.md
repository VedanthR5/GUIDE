# T2-masking  Masking rules at matched budgets (RQ2, RQ3, RQ7)
RQ: RQ2, RQ3, RQ7    Status: **Exploratory GSM8K masking complete.** 22 of 28 dev configs have verified results. The scheduled middle-budget Thresh and Soft runs are complete. Vedanth waived the five-edit PR 18 sample. Its judgments remain blank. The [separately preregistered confirmation](https://github.com/VedanthR5/GUIDE/pull/21) completed on the exact development complement. See the run record below and the earlier completed spot-check in `results/t2_dev_spot_check.csv`.
Depends on: T1 steps 4 to 6 (dev drafts, mask shares, configs/budgets_dev.yaml)
Midway target (decisions.md, 2026-11-17 night): three budgets per arena on one shared 100-problem dev subset (data.limit: 100, subset_seed: 0), S = 64, plus the ablations and exact-count runs, as far as GPU time allows. Don't hold a run back waiting on another run's result. Reasonable minimum for Friday if time is short: TopK vs Graded at one budget per arena (ρ = 0.30 selective, ρ_free = 0.50 all math hidden). Unfinished rows go in the report as labeled skeleton rows.

Configs ready (28 configs, 48 passes over the subset):

  | Block | Configs | Passes |
  |---|---|---|
  | Selective math (primary) | m_sel_{topk,graded}_{15,30,45}_dev, m_sel_{thresh,random,soft}_30_dev | 17 |
  | All math hidden | m_nm_{topk,graded}_{25,50,75}_dev, m_nm_{thresh,random,soft}_50_dev | 17 |
  | Ablations | decomp_{specref,fixed_only,math_only,tail_only,count_entropy,entropy_only,count_random,specref_punct}_dev | 10 |
  | Exact count | exact_sel_topk_specref_total_dev, exact_nm_graded_specref_extra_dev | 4 |

Suggested launch order (by what each answers per GPU-hour):
  1. decomp_specref_dev, decomp_fixed_only_dev, decomp_count_entropy_dev. Fixed rules only vs same count by entropy holds the mask size fixed, so it asks only whether the fixed rules pick better positions.
  2. m_sel_topk_30_dev and m_sel_graded_30_dev (the primary RQ2 contrast), then m_nm_topk_50_dev and m_nm_graded_50_dev.
  3. The other budgets: selective 0.15 and 0.45, all math hidden 0.25 and 0.75.
  4. exact_nm_graded_specref_extra_dev and exact_sel_topk_specref_total_dev (both pair with decomp_specref_dev).
  5. decomp_entropy_only_dev, decomp_count_random_dev.
  6. Thresh, Random, and Soft at the middle budget in each arena, then decomp_specref_punct_dev (most useful if the replication misses 54.28% by more than 3 points).

Steps:
  1. `make calibrate` (T1 step 6) fills every `auto` parameter. Graded and Soft use w = 0.2.
  2. Launch in the order above. Runs read the same cached dev drafts and can run in parallel on Modal.
  3. `make report-data`. Tables: masking_dev.tex (selective), masking_nonmath_dev.tex (all math hidden, with total share), specref_decomposition_dev.tex (ablations and exact count), rq2_paired_dev.tex (each rule minus TopK at the same budget, and the exact-count runs minus full SpecRef, paired).
  4. Size: these are pilot curves. 100 problems detects differences of roughly 9 to 12 points, and F rests on about 50 wrong drafts. Say so in the report. To resize, change `limit` in every dev config of the set together and rerun `make calibrate`.
  After the midway: expand the paired sample, finish whatever didn't run, add the ρ_SpecRef and ρ_free,SpecRef columns and Soft at fixed strengths 0.25, 0.5, 1.0 on Thresh's tokens, then run the frozen settings on test.
Acceptance checks:
  - Every run's achieved share (masked_share, or free_masked_share in the all-math-hidden arena) within ±0.01 of its target on the subset
  - Both exact-count runs: every draft's hidden count equals full SpecRef's (asserted in code, counts saved per draft)
  - Runs that are compared have the same ids_sha256 and drafts_sha256 (the tables refuse to pair runs that don't)
  - Eq. 1 holds; every run is in exactly one arena; compute_log rows have run_name
  - A second person spot-checks 5 edits per arena with masked_view
Original compute estimate before the component ablations: 46 passes × 100 problems ≈ 8.7 GPU-h at the paper's 6.8 s/problem (RTX 4090). GUIDE throughput on the default L40S is unmeasured. Measure in T0, then size the subset and how far down the order to go so T1 plus T2 stay under the Modal cap. Colab GPUs are a free fallback.
Feeds: Figure (F/B vs budget, one panel per arena), RQ2/RQ3/RQ7 rows, midway tables above


## All-math-hidden RQ2, selective 0.45, and the RQ3 decomposition, 2026-11-18

Twelve refine runs on the shared 100 dev problems (cache tag `t1_frozen_v2_cap384`, S = 64) ran in parallel
on Modal from commit `a38eb67`. They use the existing configs and the frozen parameters in `configs/budgets_dev.yaml`.
Nothing was tuned, and nothing ran on test. PR #13 already ran `decomp_specref_dev` and the three selective
runs at ρ = 0.30.

| Run | Modal app | Seeds |
|---|---|---:|
| `m_nm_topk_50_dev` | `ap-dv8CrS7CjetWGEzys0s0Np` | 1 |
| `m_nm_graded_50_dev` | `ap-hdcnwRsoARFkortk4j2xcV` | 3 |
| `m_nm_topk_25_dev` | `ap-O7BSBKrJjlgtdHdWVBWmOk` | 1 |
| `m_nm_graded_25_dev` | `ap-d9CYN5gQ58erDUK3au5drh` | 3 |
| `m_nm_topk_75_dev` | `ap-IEQAKOyykpu5qzOpLWNcSy` | 1 |
| `m_nm_graded_75_dev` | `ap-Gvt3PyIHHVlyloyCaJQdjs` | 3 |
| `m_sel_topk_45_dev` | `ap-VdlO90ULaH7QuvUVjGbQEj` | 1 |
| `m_sel_graded_45_dev` | `ap-eMuRXgqTVCa3sB2CeV1ttq` | 3 |
| `decomp_fixed_only_dev` | `ap-Gm5z842NPoF2PqCVIRcwyx` | 1 |
| `decomp_entropy_only_dev` | `ap-p9q54mI1HEKOvtkBQZW2bX` | 1 |
| `decomp_count_entropy_dev` | `ap-05absvbCUdSGLIBY8g2Xfb` | 1 |
| `decomp_count_random_dev` | `ap-anGYhp1TyuGeUb3BOAzgP1` | 3 |

**Checks.** `python scripts/t2_dev_checks.py` applies the per-run checks of `scripts/t1_replication_checks.py`
to each run, writes `results/<run>/verification.json`, and writes [`results/t2_dev_checks.json`](../../results/t2_dev_checks.json)
for the cross-run checks. It confirms these points:

- Every run has the same `ids_sha256` and drafts hash as `decomp_specref_dev` and the calibration.
- Each realized share is within ±0.01 of its target. In the all-math-hidden arena that share is ρ_free, the
  share of the tokens the fixed rules leave visible, averaged over drafts that have any.
- Each draft and each seed's edit, re-read with v3 from the cached text, matches the saved outcome.
- The metrics, Eq. 1, the bootstrap intervals, the masked shares, and the forward passes recompute exactly.
- All math hidden: on every draft, the hidden tokens are the picked tokens plus the fixed rules' tokens, and the
  free share is the picked count over the candidate count.
- Fixed rules only hides exactly the fixed-rule tokens counted in `decomp_specref_dev` on every draft. Both
  count runs hide exactly that count on every draft and seed.

The paired Graded − TopK cells, the exact McNemar tests on Graded seed 0, and the decomposition rows are in the
same file. The tables `rq2_paired_dev.tex`, `masking_dev.tex`, `masking_nonmath_dev.tex`, and
`specref_decomposition_dev.tex` regenerate from these folders.

**Masked share and empty drafts.** As in PR #13, the two empty drafts (dev 117 and 5013) count as share 0 in
the selective runs and are skipped by calibration. Over the 98 nonempty drafts, TopK at ρ = 0.45 matches the
calibrated share to the six decimals `budgets_dev.yaml` stores. In the all-math-hidden arena these two drafts
are the only ones with no visible tokens, and they are left out of ρ_free.

**LLaDA revision.** Each container loaded `08b83a6feb34df1a6011b80c3c00c7563e963b07`, the only snapshot in its
Hugging Face cache. `results/<run>/runtime.json` records it next to each manifest, and `docs/decisions.md` records it for
every run so far. The code has no revision key, so `configs/base.yaml` is unchanged.

**Test mask shares.** `scripts/mask_shares.py --split test --cache-tag t1_frozen_v2_cap384` wrote
`results/mask_shares_test_t1_frozen_v2_cap384.json`. `tables.py` now reads the tagged test file, so the test
column of `mask_shares.tex` fills. Its full SpecRef share equals the S = 64 test run's mean masked share.

**Spot-check, done.** Vedanth Ramanathan checked 5 edits per arena with `masked_view` on 2026-11-18
(`results/t2_dev_spot_check.csv`, 10 calls across 9 RQ2 runs). The decomposition runs aren't in this sample.

**Still to do.**
- 10 configs have not run: `m_sel_{topk,graded}_15_dev`, `m_sel_{thresh,soft}_30_dev`,
  `m_nm_{thresh,random,soft}_50_dev`, `decomp_specref_punct_dev`, and the two `exact_*` runs.

## Math window and tail on the shared dev drafts

Both parts fixed wrong drafts on the shared dev sample. The math window fixed 8 of 48, the tail fixed 9, and using them together fixed 15.

The components hide different token shares. Count-matched controls for each component are a follow-up.
The [generated decomposition table](../../reports/midway/tables/specref_decomposition_dev.tex) gives the rates.
The [paired checks](../../results/t2_component_checks.json) give the exact McNemar tests on wrong and correct drafts separately.

Both runs used the frozen cache and the same LLaDA snapshot as full SpecRef.
The CPU preflight compared token positions with independent definitions of the math window and tail on every draft.
Their union reproduced the saved fixed-rules mask. After download, the same check reproduced both saved masked views
and hidden counts. The per-run checks matched the baseline IDs and drafts hash, reproduced every saved draft and edit
outcome with the frozen scorer, and verified Eq. 1. Run `python scripts/t2_component_checks.py` to repeat the checks.

[Modal math-window run](https://modal.com/apps/vedanthr5/main/ap-7HNCrRA6oWuWEFK7tgBCPQ) · [Modal tail run](https://modal.com/apps/vedanthr5/main/ap-IVQ3ouMGqqNElHCUy3pWX1)

## Direction, 2026-11-19

Per `decisions.md` (2026-11-19), GSM8K ablations are paused once these finish:

- **Scheduled in this decision (now complete):** `m_sel_thresh_30_dev`, `m_sel_soft_30_dev`, `m_nm_thresh_50_dev`, and `m_nm_soft_50_dev`. These complete the five-rule comparison at the middle budget in each arena (RQ3, RQ7).
- **Soft audit, required.** LLaDA regenerates every position Soft touches, however weak its blend (`src/guide/refine.py`), so a Soft budget is a mean strength, not a count of hidden tokens. Each Soft run reports:
  - mean strength
  - `touched_share`
  - mean forward passes
  - the share of draft tokens actually changed in the edit

  No Soft result is called a matched-budget win without those numbers next to it.
- **Lower priority, not scheduled:** `m_sel_{topk,graded}_15_dev`, `m_nm_random_50_dev`, `decomp_specref_punct_dev`, and the two `exact_*` runs.
- **Earlier proposal, superseded by the dated confirmation decision above.** The prior proposal listed these three hypotheses. Only the first was selected for the confirmation on the 400 development problems:
  - the fixed rules fix more wrong drafts than entropy at the same count
  - TopK at ρ_free = 0.50 matches full SpecRef's accuracy with fewer breaks
  - wrong drafts run longer than correct ones

## Middle-budget Thresh and Soft, 2026-11-19

These runs complete the scheduled GSM8K work for RQ3 and RQ7 on the shared dev subset. All five rules have run in selective math. Random in all-math-hidden remains deferred under the direction above.

| Run | Frozen parameter | Predicted share | Realized share | Modal app |
|---|---|---:|---:|---|
| `m_sel_thresh_30_dev` | `tau = 0.036377` | 0.29 | 0.29 | [ap-jY2jN1CEbh47p91R0FFV66](https://modal.com/apps/vedanthr5/main/ap-jY2jN1CEbh47p91R0FFV66) |
| `m_sel_soft_30_dev` | `tau_lo = -0.02832` | 0.29 | 0.29 | [ap-ZsNj3rJREnEyXd1HsoVGRR](https://modal.com/apps/vedanthr5/main/ap-ZsNj3rJREnEyXd1HsoVGRR) |
| `m_nm_thresh_50_dev` | `tau = 0.014404` | 0.50 | 0.50 | [ap-EvpKJOo7RC8udh55Jylbwu](https://modal.com/apps/vedanthr5/main/ap-EvpKJOo7RC8udh55Jylbwu) |
| `m_nm_soft_50_dev` | `tau_lo = -0.061523` | 0.50 | 0.50 | [ap-3O7bANFcddpHAc0RJp0A92](https://modal.com/apps/vedanthr5/main/ap-3O7bANFcddpHAc0RJp0A92) |

The selective share is over all draft tokens, with empty drafts contributing zero. The all-math-hidden share is over the free tokens in drafts that have any. For Soft both columns measure blend strength. The [paired checks and token audit](../../results/t2_middle_checks.json) give the overall strength, touched share, mean forward passes, and changed-token share for Soft, TopK, and Thresh.

Run `python scripts/t2_middle_checks.py --preflight` to replay the frozen parameters on CPU. Run it without the flag to reproduce the checks, paired intervals, and exact tests. Each new run folder contains its original outputs, its live revision record, and its verification. The [five-edit spot-check](../../results/t2_middle_spot_check.csv) covers all four runs. Vedanth waived this manual sample for PR 18. The five cells remain blank. Report use follows protocol rule 8. [Waiver](https://github.com/VedanthR5/GUIDE/pull/18#issuecomment-7004243711).
