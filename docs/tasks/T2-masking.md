# T2-masking  Masking rules at matched budgets (RQ2, RQ3, RQ7)
RQ: RQ2, RQ3, RQ7    Status: todo
Depends on: T1 (dev drafts)
Steps:
  1. On dev drafts, bisect each rule's parameter (k, τ, τ_lo with w ∈ {0.1, 0.2, 0.3}) so the mean masked share after expansion hits ρ ∈ {0.15, 0.30, 0.45, ρ_SpecRef} (mask.bisect_param). Save chosen params to configs/budgets_dev.yaml.
  2. Dev pilot: TopK, Thresh, Graded, Soft, Random at each ρ, S = 64 (or 32 for the pilot), seeds [0,1,2] for random rules.
  3. Fixed-count run (no expansion, exactly SpecRef's n_i per draft).
  4. Soft at fixed strengths 0.25, 0.5, 1.0 on Thresh's tokens.
  5. Final: same grid on test with frozen params.
Outputs: results/rq2_*/ ; figure F and B vs ρ
Acceptance checks: masked share within ±1 point of each target; Eq. 1 holds; same cached drafts across rules
Compute estimate: to be measured in T0/T1, likely the largest cost of the project; pilot on 200 dev problems first
Feeds: Figure (F/B vs ρ), RQ2/RQ3/RQ7 rows
