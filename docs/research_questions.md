# Research questions → experiments → outputs

> **Current direction** (`decisions.md`, 2026-11-19). GUIDE asks whether choosing *what to hide* can keep SpecRef's repairs while breaking fewer correct answers, across math and code. Four objectives:
> 1. **Refinement tension across domains:** GSM8K and code (RQ1, RQ4).
> 2. **Which masking rules reduce damage:** all five rules at matched budgets (RQ2, RQ3, RQ7).
> 3. **Finding errors:** checker, human labels, LLM judge, and router (RQ6).
> 4. **Finding vs fixing** (RQ9).
>
> "Focus" never means dropping code, the router, or the judge. Before planning any work, check this table and the latest `decisions.md` entries.

The study is done when every core row has its output artifact generated from `results/`. Task cards live in `docs/tasks/`. Status words: **done**, **done on dev pilot** (the shared 100 dev problems), **partial**, and **not started**.

| RQ | Question | Scope | Task cards | Output (paper) | Status |
|---|---|---|---|---|---|
| RQ1 | Replication (proposal): SpecRef with S ∈ {8, 64}, within 3 points of the paper on GSM8K (54.28% at S = 64), and does code drop similarly? | Core | T0, T0b, T1 (GSM8K), T3 (code) | Table: replication (paper vs ours) | **partial.** GSM8K done: 54.97% at S = 64, within 3 points. S = 8 done. Frozen extraction-v3 held-out code controls are complete (RQ4). LLaDA alone and S ∈ {1, 16, 32} are stretch |
| RQ2 | Does Graded lower B vs TopK at the same ρ, with F within 3 points and A no lower? Asked in both arenas | Core | T2 (GSM8K), T3-C (code) | Figure: F and B vs budget per rule; `rq2_paired` table | **done on dev pilot for GSM8K.** Graded did not beat TopK at any of five budgets. Code not started |
| RQ3 | Why? Thresh, Random, the fixed-count runs, and which part of SpecRef's mask brings the fixes and the breaks | Core | T1 (mask shares), T2 | `specref_decomposition`, `mask_shares` tables | **partial.** Decomposition done on dev pilot: the fixed rules, not entropy, bring the fixes, and the math window and tail each bring about half. Middle-budget Thresh is verified in both arenas. The disjoint development confirmation reproduced the repair advantage (52 vs 26 fixes among 199 wrong drafts). The fixed rules also broke more correct drafts ([PR 21](https://github.com/VedanthR5/GUIDE/pull/21)) |
| RQ4 | Code: does SpecRef break code in our setup, and does any rule break less on HumanEval(+) and MBPP(+)? Position-150 rule off? Does syntax-aware placement help at equal counts? | Core, with focused follow-up | T3 (including [T3-D](tasks/T3-code.md#t3-d--syntax-aware-masking-on-code)) | Table: code A, F and B | **partial.** Extraction v3 controls show a drop on all four suites. MBPP: 6 fixes, 38 breaks. T3-C and tail-off pending. T3-D proposes a count-matched test of syntax-aware masking, motivated by midway feedback |
| RQ5 | Selection: K ∈ {1, 4} × filters (keep, likelihood, vote, program check, LLM judge) | Stretch | T4 (not written) | Table: selection | not started |
| RQ6 | Finding mistakes: entropy vs checker vs router vs LLM judge, on hand-labeled natural errors and ProcessBench | Core | T5 | Table: catch rate and false alarms | **partial.** Checker census, frozen human reference, independent overlap agreement and pilot finder comparison complete. Remaining annotations, audits, router, ProcessBench and finder-guided masking tracked in [PR #33](https://github.com/VedanthR5/GUIDE/pull/33) |
| RQ7 | Soft vs Graded and Thresh at the same ρ | Core | T2 | Figure: F/B vs ρ (Soft line) | **done on the GSM8K middle-budget dev pilot.** Both arenas have a [Soft audit and paired comparisons](../results/t2_middle_checks.json). PR 18 manual sample waived. Report verification follows protocol rule 8 |
| RQ8 | Latent editor: hidden-state vs embedding editor vs LLaDA | Stretch | T8 (not written) | Table: latent editor | not started |
| RQ9 | Finding vs fixing: do mask coverage P(E ⊆ M), repair once covered q_fix, and per-token breakage b predict each rule's F and B? | Core | T7 (uses frozen T5 labels) | Table: paired interventions and reasoning review; figure: predicted vs observed | **partial.** Reviewed development experiment complete: first error plus dependents fixed 11 of 31 initially wrong drafts versus 1 of 31 for exact-count entropy; first-error-only and its control fixed none. Blinded reasoning review and second-person results check recorded. Saved-edit coverage summaries and broader predictive analysis remain ([PR #25](https://github.com/VedanthR5/GUIDE/pull/25)) |
| RQ10 | Masking by score source at the same ρ, with and without dependents, plus Python repair | Stretch (router- and checker-guided masking runs are part of RQ6) | T6 (not written) | Table: matched-budget masking | not started |
