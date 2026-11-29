# Code results: outstanding verification and a proposal for the team

The code results have passed independent automated replay. The human checks required by protocol rule 8 are still open, and the team has not yet approved the results for the manuscript. This page lists what remains under the current rules. It also proposes letting automated replay stand in for the numerical part of rule 8, which takes effect only if the team adopts it in `decisions.md`. Until then the current rules apply unchanged. [Protocol rule 8](../protocol.md#hard-rules) · [Decision closing the code direction](../decisions.md)

## Outstanding under the current rules

| Item | Automated evidence that passes now | Human step still required | Status |
|---|---|---|---|
| T3-B HumanEval SpecRef control | Regrade and audit commands on the [T3 card](../tasks/T3-code.md#held-out-specref-control-extraction-v3-current) | A second person reviews the 10 preselected cases: draft, edit, extracted functions, tests and recorded result. [Packet](../../results/t3b_humaneval_specref_cut_test/spot_check_packet.json) | pending |
| T3-B MBPP SpecRef control | Same commands | Same review of 10 cases. [Packet](../../results/t3b_mbpp_specref_cut_test/spot_check_packet.json) | pending |
| T3-C complete-policy comparison | `python scripts/t3c_verify.py` recomputes every policy's counts and every seed-0 exact McNemar test from the saved grades. `scripts/t3c_report.py` reproduces the paired summary and report exactly | A second person reruns or spot-checks the numbers and notes it in the PR | pending |
| T3-D exact-count comparison | `python scripts/t3d_verify.py` recomputes cohort sizes, the exact-count pairing on all 1,000 draft and target pairs, counts, valid-code breaks and the four exact break tests. `scripts/t3d_grade.py report` reproduces the paired summary and report exactly | Same as T3-C | pending |
| Manuscript use | The report tables and figure render as placeholders until approval | The team approves, then marks `final: true` in each paired summary | pending |

After a paired summary is marked final, its SHA-256 changes. Delete that study's `verification.json`, rerun its verifier to write a new receipt and run `make tables figures`. The verifiers refuse to overwrite a receipt that differs.

## Proposal: let independent replay cover the numerical recheck

**What rule 8 asks now.** Before a number enters a report, a second person reruns or spot-checks it and notes this in the PR.

**Why part of that is redundant for code.** Every reported code number is an exact function of committed grade files. Two separate code paths already recompute them. The report scripts regenerate the summaries byte for byte. The verifiers were written separately from the report code and use only the standard library. They recount fixes and breaks, recheck cohort identity and pairing and recompute the exact tests with rational arithmetic. A person rerunning the same counts adds little. Mutation checks of the T3-D verifier confirmed that a single changed grade or an unequal mask pair makes it fail.

**What replay cannot check.** Replay shows that the numbers follow from the saved grades. It cannot show that a grade was right: that extraction took the intended function, that the tests match the benchmark and that a failure reflects behavior and not the harness. The 10-case packets test exactly this. Statement masking produced code that compiles and still fails its tests, so a human reading of draft, edit and test result is worth keeping.

**Proposed change, subject to team approval:**

1. For code results, a passing independent replay satisfies the numerical part of rule 8. The PR cites the command and its receipt.
2. Keep the human packet review of 10 cases per benchmark for the T3-B controls. For each of T3-C and T3-D, add a short qualitative review of 5 broken and 5 fixed programs drawn by a fixed seed. A second person records any disagreement in the packet.
3. Run `scripts/t3c_verify.py` and `scripts/t3d_verify.py` in CI. Together they take well under a second on the committed files.
4. Record the change as a dated `decisions.md` entry approved in a PR, as the rules require for protocol changes. Earlier verification notes stay as they are.

If the team declines, nothing changes. The second-person checks in the table above remain the path to manuscript use.
