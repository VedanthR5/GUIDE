# T3-C freeze for team review

**Decision requested.** Approve the frozen code masking comparison for RQ2 and RQ4, designate a CUDA host and approve a compute reservation. The proposed execution target is one L40S CUDA host using the logged local runner. Host access, allocation and spend authorization are pending.

## Frozen inputs

- [Execution manifest](../../results/t3_code_freeze/t3c_manifest.json) binds the implementation, calibration receipt, frozen settings and archived draft hashes. SHA-256 is `fb0689ed7c4dddaefd229e01e8d5853551774f2a9c3d4d074858f924664afb4f`.
- [V3 calibration receipt](../../results/t3_code_freeze/validation_masks_v3.json) uses the 90 archived MBPP validation drafts. The team had already seen the full SpecRef test control. Calibration used validation drafts only.
- Compare on the same 164 HumanEval and 500 MBPP extraction-v3 drafts. Grade with the unchanged base and Plus harnesses and the existing Plus cohorts. Use the saved full SpecRef edits as the paired baseline.
- Run TopK, Thresh and Soft at seed 0, Graded and Random at seeds 0, 1 and 2, and the SpecRef tail-off diagnostic at seed 0. The five selective policies target a 0.30 validation budget. Soft averages blend strengths and touches all validation tokens. Tail-off changes the natural masked share and is a separate diagnostic.
- Reuse the pinned LLaDA refiner with greedy decoding and 64 steps. Keep the runs non-final pending review of the results.

## Compute and verification

The manifest estimates **1.18 L40S GPU-hours for decoding** from saved MBPP validation timing. Propose **2.00 L40S GPU-hours** for refinement, with roughly 0.82 GPU-hours of headroom for startup and variation. This is a planning allowance. Confirm host availability and its allocation or billing terms before launch. Base and Plus grading are separate CPU work. The previous Plus baseline grading cost at most $0.19 on its recorded setup. Confirm the grading host and quota separately. [Baseline compute](../tasks/T3-code.md#held-out-specref-control-extraction-v3-current)

The v3 calibration and manifest replayed on CPU. The launcher passed a simulated interrupted resume, and the CPU suite passed with 272 tests and one skip. No new held-out edits or grades exist.

## Human review

Assign a reviewer to each baseline packet. For each of the 10 preselected cases in each packet, compare the original draft, edited output, extracted function and recorded test result. Record the reviewer and any discrepancies in the packet. Both reviews are pending. [HumanEval packet](../../results/t3b_humaneval_specref_cut_test/spot_check_packet.json) · [MBPP packet](../../results/t3b_mbpp_specref_cut_test/spot_check_packet.json)

Record the approved manifest hash, host, compute allowance and approving reviewer before launching any held-out arm. The preflight and resume commands are on the task card. [T3-C runbook](../tasks/T3-code.md#t3-c-preflight-and-resume)
