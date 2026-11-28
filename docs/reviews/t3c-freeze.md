# T3-C freeze for team review

**Approval and launch status.** Shiva relayed the team's verbal approval for the frozen RQ2 and RQ4 comparison and its host. He designated his separate Modal account for this run, reported USD 29.35 in remaining usage and requested separate accounting. The run was submitted on one L40S with a 2.00 GPU-hour allowance. [Modal run](https://modal.com/apps/sksound/main/ap-pUQMSBLIsesqdOvXYL9NcS)

## Frozen inputs

- [Execution manifest](../../results/t3_code_freeze/t3c_manifest.json) binds the implementation, calibration receipt, frozen settings and archived draft hashes. SHA-256 is `fb0689ed7c4dddaefd229e01e8d5853551774f2a9c3d4d074858f924664afb4f`.
- [V3 calibration receipt](../../results/t3_code_freeze/validation_masks_v3.json) uses the 90 archived MBPP validation drafts. The team had already seen the full SpecRef test control. Calibration used validation drafts only.
- Compare on the same 164 HumanEval and 500 MBPP extraction-v3 drafts. Grade with the unchanged base and Plus harnesses and the existing Plus cohorts. Use the saved full SpecRef edits as the paired baseline.
- Run TopK, Thresh and Soft at seed 0, Graded and Random at seeds 0, 1 and 2, and the SpecRef tail-off diagnostic at seed 0. The five selective policies target a 0.30 validation budget. Soft averages blend strengths and touches all validation tokens. Tail-off changes the natural masked share and is a separate diagnostic.
- Reuse the pinned LLaDA refiner with greedy decoding and 64 steps. Keep the runs non-final pending review of the results.

## Compute and verification

The manifest estimates **1.18 L40S GPU-hours for decoding** from saved MBPP validation timing. Propose **2.00 L40S GPU-hours** for refinement, with roughly 0.82 GPU-hours of headroom for startup and variation. This is a planning allowance. Confirm host availability and its allocation or billing terms before launch. Base and Plus grading are separate CPU work. The previous Plus baseline grading cost at most $0.19 on its recorded setup. Confirm the grading host and quota separately. [Baseline compute](../tasks/T3-code.md#held-out-specref-control-extraction-v3-current)

The v3 calibration and manifest replayed on CPU. The launcher passed a simulated interrupted resume, and the CPU suite passed with 272 tests and one skip. The frozen base and Plus graders accepted the first completed HumanEval arm with the same draft pass verdicts as the saved control.

## Human review

Assign a reviewer to each baseline packet. For each of the 10 preselected cases in each packet, compare the original draft, edited output, extracted function and recorded test result. Record the reviewer and any discrepancies in the packet. Both reviews are pending. [HumanEval packet](../../results/t3b_humaneval_specref_cut_test/spot_check_packet.json) · [MBPP packet](../../results/t3b_mbpp_specref_cut_test/spot_check_packet.json)

Use the `sksound` Modal profile and the [separate T3-C ledger](../compute_log_t3c_modal.csv). The Modal entry point replays the frozen manifest before staging inputs and uses the dedicated `guide-t3c-data` volume for model files and checkpoints. The launch command requires an explicit workspace balance and checks the reservation against both that balance and the separate ledger. [Modal launch and collection commands](../tasks/T3-code.md#t3-c-on-modal)
