# T3-code  Refinement tension on code: SpecRef control, then the five rules (RQ1 code half, RQ4)
RQ: RQ1, RQ4, RQ2 (code)    Status: in progress    Core (`decisions.md`, 2026-11-19)
Depends on: nothing for T3-A. T3-B needs T3-A. T3-C needs T3-B and the GSM8K Thresh and Soft runs (T2).
Why: SpecRef's paper reports HumanEval falling from 44.51% to 25.61%. That collapse motivates GUIDE, but the paper gives no per-problem outcomes, so our own SpecRef run on our own frozen code drafts is the control every masking rule is compared against (F and B are paired per problem). Matching the paper's number isn't the goal. If SpecRef doesn't break code in our setup, report that. It changes the code part of objective 2.

T3-A adds versioned code loaders, a candidate Phi-2 prompt, deterministic extraction and a local sandboxed runner. `src/guide/checker.py` contains the existing arithmetic repair.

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

### T3-A validation and runner settings

`scripts/t3_harness_validation.py --out results/t3_harness_validation` reruns the official MBPP full validation canonical checks on a macOS host with Python and the Hugging Face `datasets` dependency. The [canonical summary](../../results/t3_harness_validation/canonical_summary.json) and [per-problem outcomes](../../results/t3_harness_validation/validation_outcomes.jsonl) record the pinned source revision and every base assertion outcome. HumanEval's `check(candidate)` path has controlled fixtures and enters the benchmark after the settings freeze. [MBPP dataset card](https://huggingface.co/datasets/google-research-datasets/mbpp), [HumanEval dataset card](https://huggingface.co/datasets/openai/openai_humaneval).

The local runner uses macOS Seatbelt in deny-by-default mode. One fresh interpreter runs each submission. The parent enforces a one-second wall deadline for setup, submission initialization and each assertion or test. A timeout kills that worker, and any remaining MBPP tests receive `not_run`. HumanEval's assert expressions get their own outcomes inside the official `check` function. The worker also has no network, no subprocess creation, a read-only runtime, a minimal environment, and a 60-second problem wall limit. The parent samples resident memory during execution with a 512 MiB ceiling. On other platforms the runner fails closed. Tests and submission share a sandboxed interpreter, so the result protocol assumes benchmark outputs are ordinary code completions. See the installed Apple manual with `man sandbox-exec`.

The primary rows use HumanEval base and MBPP full's standard `test_list`. MBPP's separate challenge assertions are available on the loaded problem. The EvalPlus adapter pins HumanEval+ v0.1.10 and MBPP+ v0.2.0. It prepares an offline bundle for EvalPlus 0.3.1 with the same base candidate code, case IDs and distinct denominators. MBPP+ has 378 tasks across its release. Its held-out comparison uses the intersection with the 500 official MBPP test IDs. A network-blocked Modal gVisor sandbox ran the pinned upstream evaluator on controlled fixtures for both suites. The correct function passed base and plus, a function specialized to the base input failed plus only and the wrong function failed both. Rerun with `python scripts/t3_evalplus_fixture_smoke.py`. Use the same isolation for the held-out Plus bundles after the freeze, with the bundle's dataset override so EvalPlus applies its original task-specific oracles. [Fixture evidence](../../results/t3_harness_validation/evalplus_fixture_smoke.json). [EvalPlus installation and sandbox guidance](https://github.com/evalplus/evalplus/tree/v0.3.1), [release versions](https://github.com/evalplus/evalplus/tree/v0.3.1/evalplus/data).

The validation-only Phi-2 pilot uses `configs/t3a_mbpp_prompt_pilot.yaml`. The prompt contains the task description and Python function signature. Tests, reference bodies and expected outputs stay outside the model input. The L40S pilot took 0.09 GPU-hours at an estimated $0.18. It used greedy 4-bit Phi-2 at revision `810d3678` and 24 preselected MBPP validation tasks. [Raw completions](../../results/t3a_mbpp_prompt_pilot/raw_completions.jsonl), [launch and source hashes](../../results/t3a_mbpp_prompt_pilot/launch_sources.json), [compute and configuration](../../results/t3a_mbpp_prompt_pilot/pilot_metadata.json), [Phi-2 code format](https://huggingface.co/microsoft/phi-2#code-format).

The first extraction pass recovered 4 of 24 function bodies. The revised pass recovered all 24. Stop at the first column-zero `# Test the function` or `# Write a function` boundary, keeping those strings when they occur inside multiline Python strings. The first marker matched 22 outputs, the second matched one, and one reached the 384-token cap. The median retained continuation was 36 tokens. Seven of the 24 extracted functions passed the base assertions. These examples defined the stopping change. The 384-token cap stays a candidate for the freeze because one sampled continuation used the entire cap. [Initial extraction](../../results/t3a_mbpp_prompt_pilot/initial_extraction/canonical_summary.json), [pilot replay](../../results/t3a_mbpp_prompt_pilot/pilot_evaluation/canonical_summary.json).

For another validation-only launch use `modal run modal_app.py --t3-prompt-pilot --config configs/t3a_mbpp_prompt_pilot.yaml` in a clean output directory. Replay the captured text with `python scripts/t3_harness_validation.py --out <out> --completions results/t3a_mbpp_prompt_pilot/raw_completions.jsonl --phi2-tokenizer-revision 810d367871c1d460086d9f82db8696f2e0a0fcd0`. The T3-B validation control below now uses that stop-aware draft feature path. The full protocol rule 9 freeze still precedes either held-out benchmark.

## T3-B  Frozen drafts and the SpecRef control (GPU)

1. **Draft on MBPP validation first** with entropy features as for GSM8K. Verify the generation stop cuts the same text as extraction and measure runtime. Complete T3-C's validation calibration and record the prompt, format, cap, harness, budgets and exact compared configs in `decisions.md` under protocol rule 9. After the freeze, draft MBPP test and HumanEval under separate cache tags.
2. **After freezing settings, verify canonical solutions** on held-out HumanEval and MBPP test cases with the frozen harness. Record unexpected failures as evaluation limitations; do not retune from held-out outcomes.
3. **Check the token positions SpecRef's fixed rules would hide on code.** That means the math window on digits and operators, and the tail past position 150. Report the mask shares per benchmark (`scripts/mask_shares.py`, extended), since code has far more operator characters than math prose.
4. **Run SpecRef at S = 64 on each benchmark** with paired per-problem outcomes. Report A0, A, F, and B with counts and 95% intervals, against the paper's numbers in `docs/reference_results.yaml`.
5. **Human spot-check:** 10 problems per benchmark. Check the draft, the edit, the extracted function, and the test result.

Acceptance: the same IDs and drafts hash across every code run, Eq. 1 holds, the spot-check is done, and compute is logged. Estimate before launching: 664 test problems plus 90 validation problems. GSM8K ran at about 2.5 s per problem at S = 64 on the L40S, but code drafts may be longer, so measure on validation first.

## T3-C  The five rules on code (GPU)

1. **Calibrate budgets on MBPP validation before the T3-B freeze** for TopK, Thresh, Graded, Soft, and Random. Choose the code arena and whether to apply the math window. Record both in `decisions.md` with the compared configs.
2. **Run the frozen configs once** on HumanEval and MBPP test, paired against the SpecRef control.
3. **Also run SpecRef with the position-150 rule off** (RQ4). The GSM8K results suggest the tail drives many edits, and the planning notes suspected it drives the code damage.
4. **Report** ΔA, ΔF, and ΔB against SpecRef with paired intervals and exact McNemar, following AGENTS.md "Reporting results".

Acceptance: settings frozen before test (protocol rule 9), every comparison paired on the same drafts, and the Soft audit metrics reported as in T2.

Outputs: `cache/<benchmark>_<tag>/`, `results/code_*`, `reports/<report>/tables/code_*.tex`
Feeds: Table: code A, F, and B (RQ4). The code row of the replication table (RQ1).

### T3-B validation preflight

The recorded MBPP validation continuations now replay through the code token-retention path before teacher-forced readback. The [fixed-mask geometry](../../results/t3b_mbpp_validation_preflight/fixed_mask_geometry.json) measures the strict math window and tail on the retained text and the pinned LLaDA tokenizer. It measures the fixed portion of SpecRef only. The pilot saved text, so this check re-encodes the text and makes no claim about the original Phi-2 token IDs.

### Paired MBPP validation control

The single validation control compares Phi-2 drafts with greedy SpecRef on the same MBPP full validation problems. The [paired summary](../../results/t3b_mbpp_validation/paired_summary.json) records pass counts, fixes, breaks and paired uncertainty. The [per-problem outcomes](../../results/t3b_mbpp_validation/paired_outcomes.json) retain extraction and execution statuses for both arms. The control showed fewer fixes than breaks on validation. The interval for the net change includes zero.

The launch settings, model revisions, raw features, edits, masks and passes are saved alongside the outcomes. Recompute with:

```sh
python scripts/t3_grade_validation.py --run-dir results/t3b_mbpp_validation --config configs/t3b_mbpp_validation.yaml
```

The saved validation mask geometry, runtime and extraction behavior can now inform the remaining settings freeze. Record the final code comparison configurations and masking budgets in the decision log before scoring held-out code. The validation output is non-final. A second-person review remains pending for report use.

### Frozen held-out controls

The [code freeze](../../configs/t3_code_freeze.yaml) and [MBPP-validation mask receipt](../../results/t3_code_freeze/validation_masks.json) were committed before opening held-out outcomes. The five selective policies use one matched expected budget. Soft retains separate strength and touched-share records. Full SpecRef and the tail-off diagnostic keep their natural counts.

The frozen [HumanEval base](../../results/t3b_humaneval_specref_test/base_summary.json) and [MBPP base](../../results/t3b_mbpp_specref_test/base_summary.json) controls show opposite net changes. Both show damage to some initially passing drafts. The [HumanEval transition audit](../../results/t3b_humaneval_specref_test/outcome_diagnostics.json) shows that most apparent HumanEval repairs started with extraction failures under the frozen parser. The base score keeps such failures in the denominator. Reference failures under the frozen MBPP harness are recorded in its canonical result.

### MBPP Plus

On MBPP Plus, SpecRef lost more passing programs than it repaired. The pass count fell from 82 to 72 of 221, with 6 fixes among 139 failing drafts and 16 breaks among 82 passing drafts. The paired change is -4.5 points, with a 95% interval from -8.6 to -0.5 points. The exact McNemar p-value is 0.052, so the direction matches MBPP base but the evidence for a drop is borderline on this smaller set.

The 221 tasks are the MBPP+ v0.2.0 tasks that are also among the 500 MBPP test IDs (224), minus 3 whose function names differ between the two releases (`Mbpp/160`, `Mbpp/166`, `Mbpp/167`). Grading used the frozen drafts and edits, EvalPlus 0.3.1 in a network-disabled gVisor sandbox, and ten batches of 24 tasks with a 4 GiB evaluator cap. The [MBPP Plus summary](../../results/t3b_mbpp_specref_test/plus_summary.json) stores statuses and failing-test counts per task, not the failing inputs. Rerun with:

```sh
PYTHONPATH=src python scripts/t3_grade_control_plus.py --run-dir results/t3b_mbpp_specref_test \
  --shard-size 24 --outer-memory-mib 8192 --checkpoint <empty or reused checkpoint dir>
```

Two earlier attempts, one unchunked and one in seven batches at 4 GiB, ended when Modal reported the sandbox had already shut down. A third attempt checkpointed 3 of 10 batches before its client stopped, and the final run reused those 3 after checking their input hashes. All five Plus sandbox sessions, including HumanEval Plus, are logged as CPU-only rows in the compute log, about $0.37 in total as an upper bound.

### Extraction failures

Most HumanEval drafts never reach the tests. Under the frozen parser, 108 of the 164 HumanEval drafts fail extraction because the extracted function does not parse. That is 108 of the 144 failing drafts. On MBPP test, 36 of the 500 drafts fail this way, or 36 of 328 failing drafts. This is the most likely reason our HumanEval draft pass rate (20 of 164, 12.2%) sits far below the paper's 44.51%, and it means the HumanEval gain mostly measures SpecRef turning unparseable drafts into parseable code. The extraction path is frozen and was not changed.

| Test set | Draft failures | of which extraction | Edit failures | of which extraction | Extraction failed in both arms |
|---|---:|---:|---:|---:|---:|
| HumanEval base | 144 of 164 | 108 | 128 of 164 | 53 | 40 |
| MBPP base | 328 of 500 | 36 | 357 of 500 | 31 | 12 |

Among the 25 HumanEval fixes, 23 began as extraction failures. Among the 9 MBPP fixes, 3 did. The counts come from the saved base outcomes via `scripts/t3_control_audit.py`, which writes `failure_status_counts.json` in each [HumanEval](../../results/t3b_humaneval_specref_test/failure_status_counts.json) and [MBPP](../../results/t3b_mbpp_specref_test/failure_status_counts.json) result folder.

The paired test drafts and features in both result directories are the caches for subsequent comparisons. A human review is pending for each preselected ten-case packet. Grade report use under protocol rule 8. The frozen comparison policies and the tail-off diagnostic await their own runs.
