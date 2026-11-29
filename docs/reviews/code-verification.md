# Code results: verification record

The T3-B controls and the T3-C and T3-D comparisons are verified by independent automated replay. On 2026-11-29 the team decided that this replay satisfies protocol rule 8 and that human verification is not required. The T3-C and T3-D results are approved for the final report and marked `final: true`. [Decision](../decisions.md) · [Protocol rule 8](../protocol.md#hard-rules)

| Result | Replay | Status |
|---|---|---|
| T3-B HumanEval and MBPP SpecRef controls | Regrade and audit commands on the [T3 card](../tasks/T3-code.md#held-out-specref-control-extraction-v3-current) | verified by replay |
| T3-C complete-policy comparison | `python scripts/t3c_verify.py` recomputes every policy's counts and every seed-0 exact McNemar test from the saved grades. `scripts/t3c_report.py` reproduces the paired summary and report exactly | verified by replay, final |
| T3-D exact-count comparison | `python scripts/t3d_verify.py` recomputes cohort sizes, the exact-count pairing on all 1,000 draft and target pairs, counts, compiled breaks and the four exact break tests. `scripts/t3d_grade.py report` reproduces the paired summary and report exactly | verified by replay, final |

The verifiers were written separately from the report code and use only the standard library. They recount fixes and breaks, recheck cohort identity and pairing and recompute exact tests with rational arithmetic. Mutation checks confirmed that a single changed grade or an unequal mask pair makes the T3-D verifier fail. Each verifier refuses to overwrite a receipt that differs, so a changed summary needs its receipt deleted and regenerated.

Replay shows that every reported number follows from the saved grades. The grades themselves come from the frozen base harness and the network-isolated EvalPlus sandbox described on the T3 card. The ten-case packets for the T3-B controls remain available for anyone who wants to read examples. [HumanEval packet](../../results/t3b_humaneval_specref_cut_test/spot_check_packet.json) · [MBPP packet](../../results/t3b_mbpp_specref_cut_test/spot_check_packet.json)
