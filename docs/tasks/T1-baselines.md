# T1-baselines  Baseline results for the midway (RQ1)
RQ: RQ1              Status: todo
Depends on: T0-smoke
Commands:
  1. Phi-2 drafts, GSM8K test (A0):        configs/draft_gsm8k_test.yaml
  2. SpecRef TopK, S = 64, GSM8K test:     configs/specref_topk_s64_test.yaml
  3. SpecRef TopK, S = 8, GSM8K test:      configs/specref_topk_s8_test.yaml   (cheaper, shows the S trend)
  4. Phi-2 drafts, GSM8K dev:              configs/draft_gsm8k_dev.yaml        (needed for T2)
  5. Mask shares (CPU, no GPU):            python scripts/mask_shares.py --split dev, then --split test
     (if drafted on Modal, first: modal volume get guide-data cache/gsm8k_<split> cache/)
  If time runs short, add `data: {limit: 500}` to the test configs and say so in the report.
Outputs: cache/gsm8k_test/, results/specref_topk_s64_test/, results/specref_topk_s8_test/, then `make report-data` fills results/index.csv and reports/midway/tables/replication.tex (both configs already set rq: RQ1, final: true)
Acceptance checks:
  - Phi-2 A0 reported with 95% CI (paper: 47.38%)
  - SpecRef A, F, B, masked share, seconds/problem reported (paper: 54.28% at S = 64)
  - A second person reran or spot-checked 10 problems
  - compute_log.csv rows present (needed for the midway compute section), with run_name filled in
  - results/mask_shares_dev.json and _test.json committed, and mask_shares.tex filled. Record the fixed rules' share, the visible share, ρ_SpecRef, and ρ_free,SpecRef on dev. T2 needs them for both arenas' budgets
  - `make report-data` run and its outputs committed. replication.tex shows both runs and the same A0 for each
Compute estimate: drafting ~1 GPU-h; SpecRef S = 64 on 1,319 problems ~2.5 GPU-h at the paper's reported speed (verify in T0)
Feeds: midway Table (replication: paper vs ours), midway Section 7 (compute)
