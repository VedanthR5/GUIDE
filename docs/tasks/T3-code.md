# T3-code  Refinement tension on code: SpecRef control, then the five rules (RQ1 code half, RQ4)
RQ: RQ1, RQ4, RQ2 (code)    Status: todo    Core (`decisions.md`, 2026-11-19)
Depends on: nothing for T3-A. T3-B needs T3-A. T3-C needs T3-B and the GSM8K Thresh and Soft runs (T2).
Why: SpecRef's paper reports HumanEval falling from 44.51% to 25.61%. That collapse motivates GUIDE, but the paper gives no per-problem outcomes, so our own SpecRef run on our own frozen code drafts is the control every masking rule is compared against (F and B are paired per problem). Matching the paper's number isn't the goal. If SpecRef doesn't break code in our setup, report that. It changes the code part of objective 2.

What exists: `src/guide/data.py` names the datasets (`openai/openai_humaneval`, `google-research-datasets/mbpp` `full`), and `src/guide/checker.py` has Python repair. There's no code loader, prompt, extraction, or test runner yet. Check EvalPlus's current install, data format, and sandboxing guidance in its official docs (github.com/evalplus/evalplus) before building on it, and cite what you used.

## T3-A  Harness (CPU)

1. **Loaders** for HumanEval(+) (164) and MBPP(+) (`full`: validation 90, test 500), with stable problem IDs and their test cases.
2. **A Phi-2 code prompt and stop rule** chosen on MBPP validation only. Use the GSM8K stop-marker lessons (T0b): look at real completions for where Phi-2 starts new material.
3. **Completion extraction:** turn a draft or edit into the function the tests call.
4. **A sandboxed runner** (protocol rule 10): one process per problem, a time limit per test, no network, and exceptions and timeouts recorded as failures with their reason.
5. **Tests on CPU:**
   - Canonical solutions pass on MBPP validation and controlled known-good fixtures; do not execute held-out HumanEval or MBPP test cases before the settings freeze.
   - Known-bad solutions fail: a wrong return, an exception, and an infinite loop that must time out.
   - Extraction handles the completion shapes seen on MBPP validation.

Acceptance: MBPP-validation canonical pass rate 100% (or each exception explained), the known-bad cases fail for the right reason, and runner settings are recorded in `decisions.md`. Held-out benchmark canonical checks occur after the settings freeze in T3-B.

## T3-B  Frozen drafts and the SpecRef control (GPU)

1. **Draft and freeze** Phi-2 completions for MBPP validation, MBPP test, and HumanEval, under their own cache tags, with entropy features as for GSM8K. Settle the prompt, stop rule, cap, and extraction on validation, then record them in `decisions.md` before reading any test outcome (protocol rule 9).
2. **After freezing settings, verify canonical solutions** on held-out HumanEval and MBPP test cases with the frozen harness. Record unexpected failures as evaluation limitations; do not retune from held-out outcomes.
3. **Check the token positions SpecRef's fixed rules would hide on code.** That means the math window on digits and operators, and the tail past position 150. Report the mask shares per benchmark (`scripts/mask_shares.py`, extended), since code has far more operator characters than math prose.
4. **Run SpecRef at S = 64 on each benchmark** with paired per-problem outcomes. Report A0, A, F, and B with counts and 95% intervals, against the paper's numbers in `docs/reference_results.yaml`.
5. **Human spot-check:** 10 problems per benchmark. Check the draft, the edit, the extracted function, and the test result.

Acceptance: the same IDs and drafts hash across every code run, Eq. 1 holds, the spot-check is done, and compute is logged. Estimate before launching: 664 test problems plus 90 validation problems. GSM8K ran at about 2.5 s per problem at S = 64 on the L40S, but code drafts may be longer, so measure on validation first.

## T3-C  The five rules on code (GPU)

1. **Calibrate budgets on MBPP validation only:** TopK, Thresh, Graded, Soft, and Random, in the arena(s) that make sense for code. Decide whether the "math window" means anything for code, and record the choice in `decisions.md` before test.
2. **Run the frozen configs once** on HumanEval and MBPP test, paired against the SpecRef control.
3. **Also run SpecRef with the position-150 rule off** (RQ4). The GSM8K results suggest the tail drives many edits, and the planning notes suspected it drives the code damage.
4. **Report** ΔA, ΔF, and ΔB against SpecRef with paired intervals and exact McNemar, following AGENTS.md "Reporting results".

Acceptance: settings frozen before test (protocol rule 9), every comparison paired on the same drafts, and the Soft audit metrics reported as in T2.

Outputs: `cache/<benchmark>_<tag>/`, `results/code_*`, `reports/<report>/tables/code_*.tex`
Feeds: Table: code A, F, and B (RQ4). The code row of the replication table (RQ1).
