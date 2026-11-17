# T2-masking  Masking rules at matched budgets (RQ2, RQ3, RQ7)
RQ: RQ2, RQ3, RQ7    Status: todo
Depends on: T1 (dev drafts)
Steps:
  1. On dev drafts, bisect each rule's parameter (k, τ, τ_lo with w ∈ {0.1, 0.2, 0.3}) so the mean masked share hits ρ ∈ {0.15, 0.30, 0.45, ρ_SpecRef}, with SpecRef's fixed rules off (`specref_expand: false`, protocol rule 2). ρ_SpecRef is the full SpecRef share in results/mask_shares_dev.json (T1). Save chosen params to configs/budgets_dev.yaml, and set `target_share` in each run's config.
  2. Dev pilot: TopK, Thresh, Graded, Soft, Random at each ρ, S = 64 (or 32 for the pilot), seeds [0,1,2] for random rules.
  3. Fixed-count runs (no expansion, exactly SpecRef's n_i per draft): `mask: {name: fixed_count, count_from: specref, pick: entropy}` and `pick: random`.
  3b. RQ3 decomposition (midway, if budget allows): the six configs/decomp_*_dev.yaml runs. They fill reports/midway/tables/specref_decomposition_dev.tex.
      Then apply the non-math gate in decisions.md (2026-11-17 evening): exact McNemar between decomp_specref_dev and decomp_fixed_only_dev. Record p and the decision in decisions.md.
      Estimate: about 8 run-equivalents on 500 dev problems (the random run has three seeds). At SpecRef's 6.8 s/problem on an RTX 4090 that's about 1 GPU-h each, so 8 to 11 GPU-h, roughly $9 to $12 on an A10G. Check the real speed in T0 first.
  4. Soft at fixed strengths 0.25, 0.5, 1.0 on Thresh's tokens.
  5. Final: same grid on test with frozen params.
Outputs: results/rq2_*/ ; figure F and B vs ρ
Acceptance checks: masked share within ±1 point of each target; Eq. 1 holds; same cached drafts across rules; budget-curve runs have specref_expand: false; decomposition runs share one drafts hash
Compute estimate: to be measured in T0/T1, likely the largest cost of the project; pilot on 200 dev problems first
Feeds: Figure (F/B vs ρ), RQ2/RQ3/RQ7 rows
