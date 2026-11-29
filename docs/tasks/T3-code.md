# T3-code  Refinement tension on code: SpecRef, masking rules and syntax-aware masking (RQ1 code half, RQ4)
RQ: RQ1, RQ4, RQ2 (code)    Status: done. T3-A to T3-D complete and the code direction is closed (`decisions.md`, 2026-11-29). Human verification and manuscript approval pending    Core (`decisions.md`, 2026-11-19)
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

### T3-C preflight and resume

From the repository root, make the pinned Phi-2 and LLaDA tokenizers available in the local Hugging Face cache, then run:

```sh
PYTHONPATH=src python scripts/t3c.py --out results/t3_code_freeze/t3c_manifest.json
```

The manifest binds the v3 validation receipt, the implementation and both archived test cohorts. It includes all ten policy and seed combinations, realized validation budgets, Soft coverage and a decode-only L40S estimate based on saved MBPP validation timing. Replay by running the same command again. The freeze packet is ready for review. [Freeze packet](../reviews/t3c-freeze.md)

After approval, run each manifest arm on a CUDA host through the logged launcher. For example:

```sh
python scripts/run.py --t3c-manifest results/t3_code_freeze/t3c_manifest.json --benchmark humaneval \
  --policy topk --seed 0 --platform local --gpu L40S
```

Each arm saves one atomic checkpoint per draft under `results/t3c_<benchmark>_<policy>_s<seed>/`. Rerun the same command with the same result directory to resume. On Colab, use `--results` to select a persistent destination. Checkpoint identity includes the manifest, draft, policy, seed, platform and GPU label. Grade the completed edits with the frozen base and Plus harnesses in the evaluation step.

For each completed arm, run base grading on the frozen macOS Python runtime and Plus grading with the existing offline EvalPlus sandbox. For example:

```sh
manifest=results/t3_code_freeze/t3c_manifest.json
arm=results/t3c_mbpp_topk_s0
PYTHONPATH=src python scripts/t3_grade_control.py --run-dir "$arm" --t3c-manifest "$manifest"
PYTHONPATH=src python scripts/t3_grade_control_plus.py --run-dir "$arm" --t3c-manifest "$manifest" \
  --shard-size 24 --outer-memory-mib 8192 --checkpoint "$arm/plus_checkpoints"
```

Both commands verify checkpoint coverage, draft hashes, policy and mask counts before evaluating edits. Base scoring checks the pre-edit pass outcomes against the saved baseline. Plus scoring checks the frozen test-case and draft-sample hashes before sandbox execution, then checks the pre-edit outcomes against the baseline.

After all arms finish grading, replay the paired report from their outcome files:

```sh
mkdir -p results/t3c_comparison
PYTHONPATH=src python scripts/t3c_report.py --out results/t3c_comparison/paired_summary.json \
  --table results/t3c_comparison/report.md
```

The report averages stochastic seeds per problem before the paired bootstrap and uses seed 0 for exact McNemar tests. Check realized masked shares before interpreting the selective comparisons. The tail-off and full SpecRef arms have their own masked shares.

### T3-C on Modal

With the pinned tokenizers available locally, run the Modal preflight first:

```sh
MODAL_PROFILE=sksound modal run modal_app.py::t3c_modal
```

To launch, set the separate ledger and provide the workspace balance available at launch:

```sh
MODAL_PROFILE=sksound GUIDE_COMPUTE_LOG="$PWD/docs/compute_log_t3c_modal.csv" \
  modal run --detach modal_app.py::t3c_modal --launch --workspace-remaining-usd 29.35
```

The launcher stages the frozen drafts, then runs the arms sequentially on one L40S. It commits checkpoints in groups of 16 to the dedicated volume. Detached mode keeps the worker running through a client disconnect. Run one launch at a time. If the worker stops, collect the committed files with the command below and reconcile the logged allowance with the stopped app's provider timestamps before relaunching. The worker skips compatible checkpoints.

```sh
MODAL_PROFILE=sksound modal run modal_app.py::t3c_modal --collect-only
```

### T3-B validation preflight

The recorded MBPP validation continuations now replay through the code token-retention path before teacher-forced readback. The [fixed-mask geometry](../../results/t3b_mbpp_validation_preflight/fixed_mask_geometry.json) measures the strict math window and tail on the retained text and the pinned LLaDA tokenizer. It measures the fixed portion of SpecRef only. The pilot saved text, so this check re-encodes the text and makes no claim about the original Phi-2 token IDs.

### Paired MBPP validation control

The single validation control compares Phi-2 drafts with greedy SpecRef on the same MBPP full validation problems. The [paired summary](../../results/t3b_mbpp_validation/paired_summary.json) records pass counts, fixes, breaks and paired uncertainty. The [per-problem outcomes](../../results/t3b_mbpp_validation/paired_outcomes.json) retain extraction and execution statuses for both arms. The control showed fewer fixes than breaks on validation. The interval for the net change includes zero.

The launch settings, model revisions, raw features, edits, masks and passes are saved alongside the outcomes. Recompute with:

```sh
python scripts/t3_grade_validation.py --run-dir results/t3b_mbpp_validation --config configs/t3b_mbpp_validation.yaml
```

The saved validation mask geometry, runtime and extraction behavior can now inform the remaining settings freeze. Record the final code comparison configurations and masking budgets in the decision log before scoring held-out code. The validation output is non-final. A second-person review remains pending for report use.

### Held-out SpecRef control (extraction v3, current)

SpecRef lowers the pass rate on every held-out code suite. On HumanEval our Phi-2 drafts pass 75 of 164 (45.7%), close to the paper's 44.51%, and SpecRef lowers that to 68 of 164. On MBPP it breaks 38 passing programs and fixes 6. These are the results to report. The v2 results below them came from a parser bug.

| Suite | Draft pass | SpecRef pass | Fixes among wrong | Breaks among right | Paired change [95% interval] | Exact p |
|---|---:|---:|---:|---:|---:|---:|
| HumanEval base | 75/164 (45.7%) | 68/164 (41.5%) | 3/89 | 10/75 | -4.3 pp [-8.5, 0.0] | 0.09 |
| HumanEval Plus | 65/164 (39.6%) | 60/164 (36.6%) | 3/99 | 8/65 | -3.0 pp [-6.7, +0.6] | 0.23 |
| MBPP base | 174/500 (34.8%) | 142/500 (28.4%) | 6/326 | 38/174 | -6.4 pp [-9.0, -4.0] | <0.001 |
| MBPP Plus | 83/221 (37.6%) | 73/221 (33.0%) | 6/138 | 16/83 | -4.5 pp [-8.6, -0.5] | 0.05 |

The MBPP drop is clear. The HumanEval drops point the same way, but 164 problems with only 13 changed outcomes cannot rule out no change. Extraction failures are now rare: 3 of 164 HumanEval drafts and 8 of 500 MBPP drafts. Every fix started as a draft that parsed and failed its tests, so these are logic repairs, not parse rescues.

How it was run. `docs/decisions.md` (2026-11-19, extraction v3) records why and how the code stop changed after held-out outcomes were read. The cached Phi-2 test drafts were cut on a token boundary, keeping their features, and only LLaDA SpecRef refinement was rerun at S = 64 with the frozen SpecRef mask (`modal run modal_app.py::t3_heldout_cut_control --benchmark <humaneval|mbpp>`). Grading used the same base harness and EvalPlus sandbox as v2. Results are in [HumanEval](../../results/t3b_humaneval_specref_cut_test) and [MBPP](../../results/t3b_mbpp_specref_cut_test): `base_summary.json`, `plus_summary.json`, `outcome_diagnostics.json`, `failure_status_counts.json`, and an unfilled `spot_check_packet.json` for the same ten preselected IDs per benchmark. Refinement took 0.29 L40S GPU-hours ($0.57). The two Plus gradings cost at most $0.19 in CPU sandboxes. Regrade with:

```sh
PYTHONPATH=src:scripts python scripts/t3_grade_control.py --run-dir results/t3b_<benchmark>_specref_cut_test
PYTHONPATH=src:scripts python scripts/t3_control_audit.py --run-dir results/t3b_<benchmark>_specref_cut_test
PYTHONPATH=src:scripts python scripts/t3_grade_control_plus.py --run-dir results/t3b_<benchmark>_specref_cut_test \
  [--shard-size 24 --outer-memory-mib 8192 --checkpoint <dir>]   # MBPP needs the batched form
```

MBPP Plus covers 221 tasks: the 224 MBPP+ v0.2.0 tasks that are also MBPP test IDs, minus 3 whose function names differ between releases (`Mbpp/160`, `Mbpp/166`, `Mbpp/167`). Plus summaries store statuses and failing-test counts, not failing inputs.

T3-C reused the extraction-v3 caches and recalibrated on the archived MBPP validation drafts. The held-out comparison and tail-off diagnostic are complete. Selective hard masks broke fewer working programs than full SpecRef. Tail-off had little effect, and Soft touched every token and increased breaks. The baseline human spot-checks remain pending under protocol rule 8. The results are non-final pending human review. [Results](../../results/t3c_comparison/report.md) · [Paired replay](../../results/t3c_comparison/verification.json)

### T3-C results and interpretation

T3-C is complete and closes the masking-rule comparison on code. No further code experiments are planned. On all four suites, the selective hard masks (TopK, Thresh, Graded and Random) broke fewer initially passing programs than full SpecRef, and every paired break-rate interval excludes zero. They repaired about as few failing programs. Turning off SpecRef's position-150 rule changed little. Soft broke more programs than full SpecRef on all four suites. That difference is clear on HumanEval and HumanEval+, but the paired intervals include zero on MBPP and MBPP+. [Results](../../results/t3c_comparison/report.md) · [Paired summary](../../results/t3c_comparison/paired_summary.json)

Read the budgets in two parts:

- **Requested budget.** The five selective rules were calibrated to a 0.30 share on the 90 MBPP validation drafts. Full SpecRef and the tail-off diagnostic have no requested share. Their fixed rules set their own masked share. [Calibration receipt](../../results/t3_code_freeze/validation_masks_v3.json) · [Frozen settings](../../results/t3_code_freeze/t3c_manifest.json)
- **Realized budget.** The report's budget column is the mean share measured on the held-out drafts. The selective hard rules realized shares close to the 0.30 request, and the two SpecRef arms hid about 0.8 of each draft. The paired summary records each pair's `mean_budget_difference`.
- **Soft.** Soft's budget is its mean blend strength, which met the request. Soft still touched every editable token (touched share 1.00). Its comparisons with the hard rules hold the mean strength fixed, not the number of altered tokens. Report the strength and the touched share together, as in T2.

These are comparisons of complete policies. Each rule chose its own positions and, apart from the calibration target, its own count on each draft. They show which policy broke fewer programs. They do not isolate placement at equal counts. T3-D asks that narrower question. Paired intervals average stochastic seeds per problem, and exact McNemar tests use seed 0.

Outstanding before manuscript use:

1. Human spot-checks of the T3-B baseline packets, 10 preselected cases each for HumanEval and MBPP, by a second person (protocol rule 8). [HumanEval packet](../../results/t3b_humaneval_specref_cut_test/spot_check_packet.json) · [MBPP packet](../../results/t3b_mbpp_specref_cut_test/spot_check_packet.json)
2. A second-person check of the T3-C numbers. The independent automated replay passes (`PYTHONPATH=src python scripts/t3c_verify.py`). It recomputes the counts and exact tests from the saved grades. `human_spot_checks` in the verification file remains `pending`.
3. Team approval for manuscript use, after which the source records can be marked `final: true`.

### Superseded: v2 controls (parser bug)

Kept as the record of what went wrong. Do not report these numbers. They replay at commit a0a26da.

Under extraction v2, 108 of 164 HumanEval drafts failed extraction. Phi-2 often wrote a correct function and then kept inventing new functions or forum-style answers until the 384-token cap cut one off mid-docstring, so the whole text failed to parse. That made the HumanEval draft pass rate 12.2% (20 of 164) and turned most of SpecRef's apparent HumanEval gain (+9.8 points, 23 of 25 fixes from extraction failures) into an artifact of SpecRef producing parseable text. MBPP was much less affected (36 of 500 drafts), and its v2 results (172 to 143 of 500 on base, 82 to 72 of 221 on Plus) match v3 closely. Results are in [HumanEval v2](../../results/t3b_humaneval_specref_test) and [MBPP v2](../../results/t3b_mbpp_specref_test), with `failure_status_counts.json` giving extraction failures per arm.

The v2 MBPP Plus grading needed three attempts. Two ended when Modal reported the sandbox had already shut down (unchunked, then seven batches at 4 GiB). A third checkpointed 3 of 10 batches before its client stopped, and the final run reused those 3 after checking their input hashes. All Plus sandbox sessions are logged as CPU-only rows in the compute log.

## T3-D  Syntax-aware masking on code

RQ: RQ4, RQ2 (code). Status: done. The MBPP and MBPP+ held-out comparison is complete and independently replayed. Human verification and manuscript approval are pending.
Depends on: T3-B extraction v3 controls and frozen drafts. Reuse T3-C controls when their masks match. Do not delay T3-C, T5 or T7.

### Question

Does cutting across Python statements contribute to SpecRef's high break rate?

SpecRef hides about 80% of MBPP code. It fixes 6 of 326 failing drafts and breaks 38 of 174 passing drafts ([T3 control](#held-out-specref-control-extraction-v3-current)). Its math window can split expressions and its position-150 rule can cut through a statement or block. The midway reviewer asked whether code structure explains some of the damage.

We expect masking complete code units to break fewer working programs at the same token count. It may also improve logic repairs. At an 80% budget, too little code may remain visible for either policy to work well.

### Comparisons

Use the same cached Phi-2 drafts, extraction v3, pinned LLaDA revision, greedy S = 64 and base/Plus harnesses as T3-B. Do not redraft or change the prompt, cap or scorer.

| Target count per draft | Existing reference | New mask |
|---|---|---|
| Full SpecRef count | Full SpecRef | Syntax-aware |
| T3-C selective TopK count (30% target) | TopK | Syntax-aware |

For each syntax-aware mask, compare against token-level TopK at its **actual** hidden count, even at the high budget. This controls for edit size and avoids attributing differences from SpecRef's extra math and tail rules to syntax alone. Reuse an existing edit only when the draft, mask, refiner settings and seed match exactly. Full SpecRef keeps its natural mask. If the counts differ, describe that comparison as descriptive rather than exact-count.

### Mask construction

1. Parse the executable draft with Python's AST. Include the frozen prompt prefix when parsing a continuation and translate spans back to the editable draft. Never mask prompt tokens.
2. Use non-overlapping complete statements inside function bodies. Recurse into compound statements while keeping their headers, function signatures and leading indentation visible. Keep multiline statements together. Map spans onto LLaDA tokens using the frozen tokenizer. Exclude tokens crossing protected boundaries and handle UTF-8 byte versus character offsets correctly.
3. Score each unit by mean transferred Phi-2 entropy. Choose complete units to get as close as possible to the target without exceeding it. Maximize the covered token count, then summed entropy, with stable source-order ties. Do not fill gaps with isolated tokens. Record the target, actual count, gap and eligible token count. The high budget may be unreachable with protected structure.
4. If parsing fails, use a fixed line-level fallback on the retained draft. Keep indentation visible and group multiline spans when tokenization permits. Use an empty mask if there is no safe unit. Keep these cases in the overall denominator and report them separately. Fallback results are not evidence for AST masking.

Check the policy on all 90 MBPP validation tasks. Measure budget gaps and fallback frequency. If the full SpecRef count is impractical, use the exact-actual-count entropy control for the placement question and retain full SpecRef as a descriptive reference. Freeze choices before new held-out comparisons.

### Measurements

- Primary: paired break-rate difference against exact-count entropy among initially passing drafts.
- Secondary: fix rate among failing drafts, pass@1, actual masked share, forward passes, runtime and cost. Report counts, paired 95% bootstrap intervals and exact McNemar tests.
- Record parse and compile success before and after editing, extraction failures separately and test failures on code that still parses. Count breaks that introduce invalid syntax and breaks that leave valid but incorrect code.
- Report initially parseable and unparseable cohorts, fallback frequency, empty masks and budget gaps. Do not drop failures.

Fewer breaks at equal counts would support syntax-aware placement as a policy. This comparison does not isolate statement grouping from the protection of indentation and headers. If both policies struggle at high budgets but improve at 30%, edit size may matter more. If code still parses but fails tests, syntax preservation alone is insufficient.

### Execution and checks

Replay the CPU mask plan from the repository root with the pinned tokenizers available locally:

```sh
PYTHONPATH=src python scripts/t3d_preflight.py --config configs/t3d_validation.yaml
```

The plan records the editable units, both exact-count pairs, zero-mask cases and the L40S decode estimate from the archived validation timing. On validation, all drafts used the AST route. Statement selection fell well short of the natural SpecRef and TopK targets. The intended primary comparisons use the actual statement counts. Full SpecRef and selective TopK are descriptive references at their natural budgets. Zero-mask drafts stay paired and retain their original output. [Replayable validation plan](../../results/t3d_validation/mask_plan.json)

The committed validation plan runs in Shiva's separate Modal workspace. The validation worker decodes each distinct nonempty mask once per draft and checkpoints the four outputs together. Recover a completed call after disconnection with `--call-id` and the same inputs.

```sh
MODAL_PROFILE=sksound GUIDE_COMPUTE_LOG="$PWD/docs/compute_log_t3d_modal.csv" \
  modal run --detach modal_app.py::t3d_validation --launch
PYTHONPATH=src python scripts/t3d_validation.py
PYTHONPATH=src python scripts/t3d_freeze.py
```

Run the grader with the frozen macOS Python 3.12.15 environment. The held-out commands use the approved manifest and its separate T3-D ledger.

```sh
MODAL_PROFILE=sksound GUIDE_COMPUTE_LOG="$PWD/docs/compute_log_t3d_modal.csv" \
  modal run --detach modal_app.py::t3d_heldout --launch
PYTHONPATH=src python scripts/t3d_grade.py base
for arm in specref_statement specref_entropy topk_statement topk_entropy; do
  MODAL_PROFILE=sksound PYTHONPATH=src python scripts/t3d_grade.py plus --arm "$arm"
done
PYTHONPATH=src python scripts/t3d_grade.py report
```

The freeze command uses the measured validation runtime and the archived MBPP cohort hash to prepare a held-out proposal for team review. In validation, neither statement mask repaired a failing draft. At the higher realized budget, statement masking broke one additional passing draft relative to entropy. The lower-budget arms had identical pass verdicts. [Validation grades](../../results/t3d_validation/grading.json) · [Held-out review packet](../reviews/t3d-mbpp-freeze.md)

This post-hoc study was motivated by the earlier code results. The team approved the frozen MBPP-first comparison before the run. On MBPP, the higher-budget statement mask broke more working drafts than equal-count entropy, and most of those edited drafts still compiled. At the lower matched budget, neither suite showed a detectable break-rate difference. The results remain non-final pending human verification. [Held-out report](../../results/t3d_mbpp_test/report.md) · [Verification](../../results/t3d_mbpp_test/verification.json)

### T3-D results and interpretation

Syntax-aware placement did not help on held-out MBPP. Keep this negative result in the record and the report. At the count taken from full SpecRef, statement masks broke 28 of 174 initially passing MBPP programs. Token-level entropy at exactly the same count on every draft broke 9. The paired difference is +10.9 percentage points (95% interval +5.7 to +16.7, exact p < 0.001). MBPP+ pointed the same way, with 12 against 6 of 83 and an interval that reaches zero. At the count taken from selective TopK, neither suite showed a detectable difference. Fix counts were small at both counts and did not differ detectably. [Paired summary](../../results/t3d_mbpp_test/paired_summary.json) · [Review table](../reviews/closeout/code_statement.tsv)

**Syntactic validity is not semantic correctness.** Statement masks keep headers and indentation visible and hide whole statements, so the refiner's output usually stays valid Python. It did here. Of the 28 MBPP programs that statement masking broke, 26 still compiled and failed their tests. The other 2 failed extraction with a syntax error. Every entropy break also left compilable code. Hiding complete statements removes whole units of program logic, and the refiner can fill them with code that parses and behaves differently. Keeping edited code parseable does not keep it correct.

**Requested and realized budgets.** The requested count on each draft came from the frozen full SpecRef or selective TopK mask on that draft, about 0.80 and 0.30 of MBPP draft tokens. Protected structure and indivisible statements meant the statement masks realized 0.37 and 0.12, and 85 and 216 drafts received no mask. Each entropy mask used the statement mask's realized count on the same draft, so the pairs are exact at the realized count, not at the request. Report both shares. Full SpecRef and selective TopK remain descriptive references at their own budgets.

**Two kinds of comparison.** T3-D is an exact-count placement comparison. It holds the number of hidden tokens fixed on every draft and changes only which tokens are hidden. T3-C compares complete policies, each with its own placement and count. Keep the two in separate tables and do not form contrasts across them.

**Scope.** The run covered MBPP and MBPP+ only. Eight MBPP drafts took the logical-line fallback. All eight were initially failing, and none was fixed. HumanEval was outside the approved MBPP-first plan and will not be run, because the code direction is closed (`decisions.md`, 2026-11-29).

Outstanding before manuscript use:

1. A second-person check of the T3-D numbers (protocol rule 8). The independent automated replay passes (`python scripts/t3d_verify.py`). It recomputes the cohort sizes, exact-count pairing, counts, valid-code breaks and exact break tests from the saved grades. `human_review` in the verification file remains `pending`. [Verification](../../results/t3d_mbpp_test/verification.json)
2. Team approval for manuscript use, after which the paired summary can be marked `final: true`. [Verification proposal](../reviews/code-verification.md)

Acceptance:
- Test spans and protected tokens on nested blocks, multiline statements, Unicode, malformed drafts and empty masks.
- Verify frozen draft hashes, IDs, refiner settings and harness across arms. Assert equal actual counts for each exact-count entropy pair.
- Save reproducible per-problem results, paired comparisons and failure categories. Have a second person spot-check results before paper use (protocol rule 8).
- Log compute and keep T3-C, T5 and T7 moving.

Compute estimate: T3-B v3 refinement took 0.29 L40S GPU-hours for both test benchmarks. Measure validation runtime first and estimate the new cost from distinct masks and observed passes. Check the remaining monthly budget. Start with MBPP and extend to HumanEval under the frozen plan only if time and compute permit.

Outputs: dedicated `results/t3d_*/` directories with manifests, masks, budget gaps, outcomes and paired summaries.
Feeds: a short code placement table for RQ4 with fix/break rates and newly invalid code. No new research question is needed.
