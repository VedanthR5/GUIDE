# T7-finding-fixing  Finding vs fixing (RQ9)
RQ: RQ9              Status: todo    Core (`decisions.md`, 2026-11-19)
Depends on: T5 step 2 (hand-labeled first wrong lines). T2 runs with saved `masked_view` and per-draft counts already exist.
Question: when a rule fails to fix a wrong draft, is it because the mask missed the mistake (finding) or because LLaDA didn't repair a covered mistake (fixing)? The proposal's lens is F ≈ P(E ⊆ M) × q_fix and B ≈ b × n_fp.

Saved masked views show which positions were hidden, not where the mistake is. So no coverage or repair number is reported until T5's verified error locations exist.

Steps:
  1. **Align each labeled first wrong line** to LLaDA token positions in the frozen dev drafts, with `src/guide/align.py`. Check the alignment by hand on 10 drafts.
  2. **For every T2 run, on the labeled wrong drafts:**
     - coverage P(E ⊆ M): the share whose mistake was fully hidden
     - repair once covered, q_fix: the share fixed when it was
     - repair when not covered (should be near zero; if not, LLaDA is fixing something else)
  3. **Breakage on correct drafts:** b, the break rate per hidden correct token, against n_fp, the number of correct tokens hidden.
  4. **Check the lens:** compare predicted F = P(E ⊆ M) × q_fix and predicted B = b × n_fp with the observed values per rule. Then say which limits each rule more, finding or fixing.
  5. **Controlled repair rate.** Hide exactly the labeled mistake line and measure q_fix with nothing else hidden. This is a few GPU runs on the labeled subset.

Acceptance checks:
  - alignment checked by hand
  - every number computed from the saved outcomes and labels by a script
  - counts reported with rates (AGENTS.md "Reporting results")

Outputs: `results/rq9_*/`
Feeds: Figure: predicted vs observed F and B per rule (RQ9).
