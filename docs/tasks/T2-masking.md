# T2-masking  Masking rules at matched budgets (RQ2, RQ3, RQ7)
RQ: RQ2, RQ3, RQ7    Status: todo
Depends on: T1 (dev drafts)
Steps (both arenas, docs/protocol.md rule 2):
  1. Budgets on dev drafts. Bisect each rule's parameter (k, τ, τ_lo with w ∈ {0.1, 0.2, 0.3}) with mask.bisect_param so that:
     a. Selective math (`specref_expand: false`): the mean masked share hits ρ ∈ {0.15, 0.30, 0.45, ρ_SpecRef}.
     b. All math hidden (`specref_expand: true`, `choose_from: non_math`): the share of visible tokens hidden hits ρ_free ∈ {0.25, 0.50, 0.75, ρ_free,SpecRef}.
     ρ_SpecRef and ρ_free,SpecRef come from results/mask_shares_dev.json (T1). Save chosen params to configs/budgets_dev.yaml, and set `target_share` in each run's config (`specref` for the SpecRef column).
  2. Dev pilot in both arenas: TopK, Thresh, Graded, Soft, Random at each budget, S = 64 (or 32 for the pilot), seeds [0,1,2] for random rules. Midway: at least TopK and Graded at one budget per arena.
  3. Fixed-count runs (no expansion, exactly SpecRef's n_i per draft): `mask: {name: fixed_count, count_from: specref, pick: entropy}` and `pick: random`.
  3b. RQ3 decomposition (midway if budget allows): the six configs/decomp_*_dev.yaml runs. They fill reports/midway/tables/specref_decomposition_dev.tex.
      Estimate: about 8 run-equivalents on 500 dev problems (the random run has three seeds). At SpecRef's 6.8 s/problem on an RTX 4090 that's about 1 GPU-h each, so 8 to 11 GPU-h, roughly $9 to $12 on an A10G. Check the real speed in T0 first.
  4. Soft at fixed strengths 0.25, 0.5, 1.0 on Thresh's tokens.
  5. Final: same grid on test with frozen params.
Outputs: results/rq2_*/ ; tables masking_{dev,test}.tex (selective math) and masking_nonmath_{dev,test}.tex (all math hidden); figure F and B vs budget, one panel per arena
Acceptance checks: masked share within ±1 point of each target; Eq. 1 holds; same cached drafts across rules; every run is in exactly one arena (selective math: specref_expand false; all math hidden: specref_expand true and choose_from non_math); decomposition runs share one drafts hash
Compute estimate: to be measured in T0/T1, likely the largest cost of the project. Two arenas double the grid, so pilot with the fewest rules and budgets that answer RQ2 in each arena first
Feeds: Figure (F/B vs ρ), RQ2/RQ3/RQ7 rows
