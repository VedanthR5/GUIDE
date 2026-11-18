# Research questions → experiments → outputs

The study is done when every row has its output artifact generated from `results/`. Task cards live in `docs/tasks/`.

| RQ | Question | Task cards | Output (paper) | Status |
|---|---|---|---|---|
| RQ1 | Does our SpecRef replication land within 3 points of the paper (GSM8K 54.28% at S = 64)? | T0-*, T1-* | Table: replication (paper vs ours) | todo |
| RQ2 | Does Graded lower B vs TopK at the same ρ, with F within 3 points and A no lower? (primary) Asked in both arenas: selective math and all math hidden | T2-* | Figure: F and B vs budget per rule, one panel per arena; `rq2_paired` table (Graded minus TopK, paired) | todo |
| RQ3 | Why? Thresh, Random, fixed-count run, and which part of SpecRef's mask (entropy or the fixed rules) brings the fixes and the breaks | T1 (mask shares), T2-* | Same figure + fixed-count table + `specref_decomposition` (ablations and exact-count runs) and `mask_shares` tables | todo |
| RQ4 | Code: smaller loss than SpecRef on HumanEval(+)/MBPP(+)? Position-150 rule off? | T3-* | Table: code F/B | todo |
| RQ5 | Selection: K ∈ {1, 4} × filters (keep, likelihood, vote, program check, LLM judge) | T4-* | Table: selection | todo |
| RQ6 | Finding mistakes: entropy vs checker vs router vs LLM judge vs combinations, on verified, hand-labeled, ProcessBench errors | T5-* | Table: AUROC, precision, recall | todo |
| RQ7 | Soft vs Graded at the same ρ | T2-* | Figure: F/B vs ρ (Soft line) | todo |
| RQ8 | Latent editor: hidden-state vs embedding editor vs LLaDA | T8-* | Table: latent editor | todo |
| RQ9 | Finding vs fixing: do P(E⊆M), q_fix, b predict each rule's F and B? | T7-* | Figure: predicted vs observed | todo |
| RQ10 | Masking by score source at the same ρ, with and without dependents, plus Python repair | T6-* | Table: matched-budget masking | todo |
