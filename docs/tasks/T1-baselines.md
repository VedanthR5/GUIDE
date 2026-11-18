# T1-baselines  Baseline results for the midway (RQ1)
RQ: RQ1              Status: todo
Depends on: T0-smoke
Commands (start the replication as soon as T0 passes):
  1. Phi-2 drafts, GSM8K test (A0):        configs/draft_gsm8k_test.yaml
  2. SpecRef TopK, S = 64, GSM8K test:     configs/specref_topk_s64_test.yaml
  3. SpecRef TopK, S = 8, GSM8K test:      configs/specref_topk_s8_test.yaml   (same test problem IDs as step 2)
  4. Phi-2 drafts, GSM8K dev (all 500):    configs/draft_gsm8k_dev.yaml        (needed for T2 and T5)
  5. Mask shares (CPU, no GPU):            python scripts/mask_shares.py --split dev --limit 100
                                           python scripts/mask_shares.py --split dev
                                           python scripts/mask_shares.py --split test
  6. Budgets (CPU, no GPU):                make calibrate   (writes configs/budgets_dev.yaml for T2)
     (if drafted on Modal, first: modal volume get guide-data cache/gsm8k_<split> cache/)
  If T0's speed says the full test set won't finish, add `limit: 500` to the data block of BOTH test refine configs (they must keep the same problem IDs) and say so in the report.
Replication settings to state in the report: SpecRef's three-part mask (top 60% by entropy, ±2 tokens around math characters, every token past position 150), our math character set (digits and + - * / = × ÷, since the paper doesn't give its regex and its code isn't public), our drafting prompt (decisions.md, 2026-11-17), and answer extraction (src/guide/answers.py).
Outputs: cache/gsm8k_test/, cache/gsm8k_dev/, results/specref_topk_s64_test/, results/specref_topk_s8_test/, results/mask_shares_*.json, configs/budgets_dev.yaml; then `make report-data` fills results/index.csv and reports/midway/tables/{replication,mask_shares}.tex
Acceptance checks:
  - Phi-2 A0 reported with 95% CI (paper: 47.38%)
  - SpecRef A, F, B, masked share, seconds/problem, and forward passes reported (paper: 54.28% at S = 64)
  - Both test refine runs have the same ids_sha256, and replication.tex shows the same A0 for each
  - A second person reran or spot-checked 10 problems, including answer extraction
  - compute_log.csv rows present (needed for the midway compute section), with run_name filled in
  - mask_shares files committed and mask_shares.tex filled: fixed rules' share, visible share, ρ_SpecRef, ρ_free,SpecRef, and how many drafts have nothing left visible
  - configs/budgets_dev.yaml committed, with every `achieved` within ±0.01 of its target
  - `make report-data` run and its outputs committed
Compute estimate: drafting ~1 GPU-h; SpecRef S = 64 on 1,319 problems ~2.5 GPU-h at the paper's reported RTX 4090 speed (6.8 s/problem). Measure real speed in T0
Feeds: midway Table (replication: paper vs ours), mask-shares table, midway Section 7 (compute)
