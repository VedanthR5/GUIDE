# Glossary

| Term | Meaning |
|---|---|
| Draft (d) | Phi-2's greedy answer to a problem. Cached once per split. |
| Teacher-forced pass | Phi-2 rereads question + draft once to get per-token entropy, log-prob, top-2 gap, and hidden states. |
| s_i | Normalized entropy of draft token i: H_i / log|V|, in [0, 1]. |
| Line (ℓ) | One step of the solution: the draft split at newlines, then at sentence ends. |
| [M] | LLaDA's mask token. Hidden positions start as [M]. |
| S | Number of LLaDA refinement steps. Each step commits the |M|/S most confident guesses. |
| K | Number of edits per draft (1 or 4). |
| ρ | Masked share: mean fraction of draft tokens hidden (for Soft, mean p_i). |
| SpecRef expansion (fixed rules) | SpecRef's masking that ignores entropy: ±2 tokens around math characters (digits and + − × ÷ = by default) and every token past position 150. Switch: `specref_expand`. |
| Arena | Where a masking comparison happens. Selective math: fixed rules off, every token a candidate. All math hidden: fixed rules on, rules choose only among the remaining tokens (`choose_from: non_math`). Runs are compared only within one arena. |
| ρ_free | In the all-math-hidden arena, the share of the tokens left visible by the fixed rules that a rule hides. ρ_free,SpecRef is the share SpecRef's TopK 60% hides. |
| TopK | Hide the top k fraction by score (SpecRef: k = 0.6). |
| Thresh | Hide tokens with score > τ. |
| Graded | Hide each token with probability p_i = clip((s_i − τ_lo)/w, 0, 1) (Eq. 2). |
| Soft | Partial hiding: LLaDA gets (1 − p_i)·e(d_i) + p_i·e([M]). |
| Random | Hide uniformly random tokens (control). |
| Fixed-count run | Hide exactly n_i tokens per draft, where n_i is what the fixed rules (or the full SpecRef mask) would hide on that draft, picked by entropy or at random (`fixed_count`). No expansion. |
| Decomposition | RQ3 runs that split SpecRef's mask into its parts to see which part brings the fixes and which brings the breaks. |
| A₀ | Share of drafts correct before editing. |
| F (fix rate) | Share of wrong drafts made right. |
| B (break rate) | Share of right drafts made wrong. |
| Checker | Recomputes each equation in Python and flags wrong results. Only catches arithmetic slips. |
| Dependent | A later number that reuses a wrong value or is computed from one. |
| Python repair | Fix wrong results and their dependents in Python, with no LLaDA. |
| Router | Logistic regression on Phi-2 line features giving r_ℓ = P(line contains a mistake). |
| Checker plus entropy | Checker-flagged tokens first, then the most uncertain tokens until the budget is met. |
| LLM judge | A model from a different family that marks the first wrong line (and optionally picks between edits). Human-reviewed. |
| Finding vs fixing | F ≈ P(E ⊆ M)·q_fix and B ≈ b·n_fp (Eq. 3): coverage of the mistake vs LLaDA's repair and damage rates. |
| Latent editor | Small bidirectional transformer on frozen Phi-2 hidden states that keeps or replaces allowed tokens (extension). |
| Final run | A run with `final: true` in its config. Only final runs fill report tables. |
| Masked view | The draft with each stretch of hidden tokens wrapped in `[[ ]]` (`per_problem.jsonl`, W&B table). |
| Run index | `results/index.csv`: one row per `results/<run>/`, rebuilt by `make index`. |
| Exact-count comparison | Two runs that hide exactly the same number of tokens on every draft, set by full SpecRef's mask on that draft (`fixed_count` with `count_from: specref` or `specref_extra`). |
| Fixed-count Graded | Graded with the count fixed: samples that many tokens without replacement, with probability proportional to clip((s − τ_lo)/w, 0, 1). Ordinary Graded draws each token independently. |
| Shared dev subset | The fixed set of dev problems every midway dev run uses (`data.limit`, `data.subset_seed`), so runs can be paired. Recorded as `ids_sha256`. |
