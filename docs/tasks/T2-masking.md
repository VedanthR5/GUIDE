# T2-masking  Masking rules at matched budgets (RQ2, RQ3, RQ7)
RQ: RQ2, RQ3, RQ7    Status: todo
Depends on: T1 steps 4 to 6 (dev drafts, mask shares, configs/budgets_dev.yaml)
Midway target (decisions.md, 2026-11-17 night): three budgets per arena on one shared 100-problem dev subset (data.limit: 100, subset_seed: 0), S = 64, plus the ablations and exact-count runs, as far as GPU time allows. Don't hold a run back waiting on another run's result. Reasonable minimum for Friday if time is short: TopK vs Graded at one budget per arena (ρ = 0.30 selective, ρ_free = 0.50 all math hidden). Unfinished rows go in the report as labeled skeleton rows.

Configs ready (26 configs, 46 passes over the subset):

  | Block | Configs | Passes |
  |---|---|---|
  | Selective math (primary) | m_sel_{topk,graded}_{15,30,45}_dev, m_sel_{thresh,random,soft}_30_dev | 17 |
  | All math hidden | m_nm_{topk,graded}_{25,50,75}_dev, m_nm_{thresh,random,soft}_50_dev | 17 |
  | Ablations | decomp_{specref,fixed_only,count_entropy,entropy_only,count_random,specref_punct}_dev | 8 |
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
Compute estimate: the whole set is 46 passes × 100 problems ≈ 8.7 GPU-h at the paper's 6.8 s/problem (RTX 4090). Modal's default L40S should be roughly A100 speed. An H100 is about 1.5x faster but costs about 1.9x as much per hour. Measure in T0, then size the subset and how far down the order to go so T1 plus T2 stay under the Modal cap. Colab GPUs are a free fallback.
Feeds: Figure (F/B vs budget, one panel per arena), RQ2/RQ3/RQ7 rows, midway tables above
