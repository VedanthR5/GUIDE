# GSM8K test confirmation execution

The [frozen protocol](../tasks/T5-test-confirmation.md) was committed as `3f71e5a`. The [offline preflight receipt](../../results/rq6_test_preflight/preflight.json) verifies the 1,319 draft IDs, local draft and settings files, Phi-2 revision and historical S=64 SpecRef digest. The refiner uses the recorded LLaDA snapshot, runtime and scorer. The historical test worker did not emit a revision receipt, so its model revision follows the November 18 snapshot evidence.

## Budget for team approval

| Service | Expected incremental cost | Proposed reserve |
| --- | ---: | ---: |
| Responses API | $1.95 | $2.93 |
| Modal | $4.14 | $6.28 projected |
| Total | $6.09 | $9.21 projected |

The API estimate scales observed pilot request and completion tokens to the 1,273 nonempty test inputs. The independent ProcessBench usage gives $1.86 under the same rates. The reserve is a planning allowance. Compare the token-based estimate with the provider bill when closing the run. Failed and interrupted calls can have unreported usage. [OpenAI model pricing](https://developers.openai.com/api/docs/models/gpt-6.1-terra)

The Modal estimate scales deduplicated forward passes for the three eligible development arms to the full test cohort. The reserve uses a 1.5 runtime multiplier and startup and teardown allowances. It will be recomputed from the sealed test masks before launch. Both figures include estimated CPU and memory costs. November's project ledger shows $28.29 in logged Modal spend at preflight. A $33 ceiling leaves $4.71. A $6.28 reserve would bring the logged estimate to $34.57. Check the ledger, provider bill and any simultaneous runs before approving the November budget. [Modal pricing](https://modal.com/pricing)

## Commands

Use a checkout of this PR with the repository's CPU environment. Set `DRAFTS` to the frozen T1 test file and `WORK` to a new private cache directory. Keep the API environment file and all approval files outside version control. Use the frozen LLaDA tokenizer snapshot already in the local Hugging Face cache for the CPU mask plan.

```sh
export DRAFTS="$PWD/cache/gsm8k_test_t1_frozen_v2_cap384/drafts.jsonl"
export WORK="$PWD/cache/rq6-gsm8k-test"
python scripts/t5_test_confirmation.py preflight --drafts "$DRAFTS" --work "$WORK"
```

After the team approves the frozen plan, preflight receipt and API reserve, save a private API approval JSON with `approver`, `approved_at` (YYYY-MM-DD), `freeze_commit`, `requests_sha256` from preflight and a numeric `max_api_usd`. The recorded reserve is checked before API calls. The API client uses one attempt per nonempty request and keeps durable private attempt markers. An interrupted invocation can resume in the same work directory. Set `JUDGE_ENV` to the existing OpenAI key file and install the CPU tokenizer and client dependencies in the active environment if needed.

```sh
python -m pip install openai 'transformers==4.46.3' 'jinja2>=3.1'
python scripts/t5_test_confirmation.py judge --drafts "$DRAFTS" --work "$WORK" \
  --env-file "$JUDGE_ENV" --approval "$WORK/api_approval.json"
python scripts/t5_test_confirmation.py plan --drafts "$DRAFTS" --work "$WORK" \
  --out "$WORK/masks.json"
shasum -a 256 "$WORK/judge_seal.json" "$WORK/masks.json" "$WORK/masks_cost.json"
```

After the team separately approves the mask plan and Modal reserve, save a private Modal approval JSON with `approver`, `approved_at`, `freeze_commit`, `judge_seal_sha256`, `plan_sha256`, `cost_sha256` and numeric `max_usd`. If the team raised the monthly ceiling, set `GUIDE_MONTHLY_BUDGET_USD` to that approved ceiling in the launch environment. The launcher checks the approval, local judge seal, exact replay of the planned masks, frozen implementation and remaining monthly budget before spawning inference. The Modal worker checks the mounted draft hash and pins the LLaDA revision. It writes a new result directory keyed by the mask plan hash.

```sh
modal run --detach modal_app.py::t5_refine --drafts "$DRAFTS" --plan "$WORK/masks.json" \
  --approval "$WORK/modal_approval.json"
```

To retrieve an already submitted call, use the run directory printed by the launcher. Compare estimated compute with provider charges and reconcile the ledger if the call times out before it returns worker seconds.

```sh
PLAN_PREFIX=$(shasum -a 256 "$WORK/masks.json" | cut -c 1-12)
python scripts/t5_refine.py collect --plan "$WORK/masks.json" \
  --run "results/rq6_refine_test_judge_${PLAN_PREFIX}"
python scripts/t5_test_results.py --drafts "$DRAFTS" --plan "$WORK/masks.json" \
  --run "results/rq6_refine_test_judge_${PLAN_PREFIX}"
make report-data
```

The collect step verifies the historical saved edits and joins outcomes only after the judge records have been sealed. Standalone policy timing and forward-pass estimates count saved SpecRef work when that policy would use it. The incremental execution counts deduplicated new inference and the API requests. The result stores paired accuracy, fix and break comparisons and carries all problems through every policy. Keep this run non-final until review, including independent reproduction of the paired comparisons.

The verification step independently replays every score, mask count and paired comparison against the frozen drafts and saved outputs. It generates a verification receipt, a review table and a paired accuracy figure.

## Historical Modal retry option

The first test worker was terminated by Modal after 2,935.8 seconds when the workspace reached its billing-cycle spend limit. No refinement outcomes were saved from that attempt. The [provider task receipt](../../results/rq6_refine_test_judge_d9a835d5d7ab/failure.json) and project GPU ledger account for it. The API predictions and exact masks were already sealed and remain available.

The test evaluation completed on Delta, so these commands document the unused Modal retry option. Before a Modal retry, the workspace would need at least $6.77 of billing-cycle headroom. The current project ledger leaves the same retry reserve only under a ceiling of at least $36.66. The team needs to approve both. Bind the retry to the same freeze, judge seal, plan and cost hashes in a new private approval file with the additional fields `attempt: 2` and numeric `monthly_ceiling_usd: 36.66`. The earlier authorization is for the first attempt. Keep its run directory and receipts.

```sh
GUIDE_MONTHLY_BUDGET_USD=36.66 modal run --detach modal_app.py::t5_refine \
  --drafts "$DRAFTS" --plan "$WORK/masks.json" --approval "$WORK/modal_retry_approval.json" --attempt 2
PLAN_PREFIX=$(shasum -a 256 "$WORK/masks.json" | cut -c 1-12)
RUN="rq6_refine_test_judge_${PLAN_PREFIX}_attempt2"
python scripts/t5_refine.py collect --run "results/$RUN" --plan "$WORK/masks.json"
python scripts/t5_test_results.py --run "results/$RUN" --plan "$WORK/masks.json" --drafts "$DRAFTS"
```

The retry commits every complete 64-draft batch to the Modal volume under the frozen plan hash. A later approved attempt can reuse validated complete batches. Collection requires the full cohort. If a completed worker's RPC result is unavailable, recover the complete volume result and then run the same independent verifier.

```sh
modal volume get guide-data "/results/$RUN/result.json" "$WORK/$RUN-worker.json"
python scripts/t5_refine.py collect --run "results/$RUN" --plan "$WORK/masks.json" \
  --worker-result "$WORK/$RUN-worker.json"
```

For a later terminal failure without a complete volume result, use the provider task record to capture the call ID, termination reason and measured task duration. In a private receipt JSON, include `call_id`, `reason`, `seconds`, `completed_evaluation: false` and `recoverable_output: false`. Keep the provider task identifier and status in the receipt for traceability. This command records the receipt and logs the measured duration once.

```sh
python scripts/t5_refine.py record-failure --run "results/$RUN" --receipt "$WORK/$RUN-provider-failure.json"
```

## Run on NCSA Delta

After the Modal termination, the Delta run reuses the original signed prediction and mask hashes. Use one A100 with an approved four-hour wall limit. The preemptible A100 queue uses half the allocation units per GPU-hour and was initially queued based on the earlier scheduling estimate. Verify the course allocation using `accounts`. The A100 replaces L40S for the three new refinement policies. Record that hardware distinction when comparing with the saved full SpecRef reference.

Stage the bundle on a machine with the sealed predictions and the pinned tokenizer. The stage step independently rebuilds and checks every mask. Copy only the staged inputs, the committed source directory and the required worker scripts into the owner's private Delta directory. Keep the raw judge responses and secrets local.

```sh
DELTA_PARTITION=gpuA100x4-preempt
python scripts/t5_delta.py stage --drafts "$DRAFTS" --plan "$WORK/masks.json" --out "$WORK/delta" \
  --partition "$DELTA_PARTITION"
```

On Delta, prepare a Python 3.11 environment with CUDA 12.1 PyTorch 2.4.1, Transformers 4.46.3, Accelerate 1.1.1, Jinja2, NumPy and PyYAML. Cache the pinned LLaDA model on the login node in the private directory's `hf` subdirectory. The worker checks the package versions and patch hashes before inference. Set `DELTA_PRIVATE` to the private directory and place the source under `$DELTA_PRIVATE/code`, the staged files under `$DELTA_PRIVATE/input` and the environment under `$DELTA_PRIVATE/env`.

```sh
mkdir -p "$DELTA_PRIVATE/logs"
JOB_ID=$(sbatch --parsable --partition="$DELTA_PARTITION" --output="$DELTA_PRIVATE/logs/%x-%j.out" \
  "$DELTA_PRIVATE/code/scripts/t5_delta.slurm" "$DELTA_PRIVATE")
JOB_ID=${JOB_ID%%;*}
sacct -X -j "$JOB_ID" --parsable2 --format=JobIDRaw,State,ElapsedRaw,ExitCode
```

After Slurm reports completion, copy `output/result.json` back to the local private work directory. Use the root job's `ElapsedRaw` for `ELAPSED_SECONDS` and the Slurm job ID for `JOB_ID`.

```sh
python scripts/t5_delta.py collect --inputs "$WORK/delta" --worker-result "$WORK/delta-result.json" \
  --plan "$WORK/masks.json" --job-id "$JOB_ID" --allocated-seconds "$ELAPSED_SECONDS"
PLAN_PREFIX=$(shasum -a 256 "$WORK/masks.json" | cut -c 1-12)
python scripts/t5_test_results.py --run "results/rq6_refine_test_judge_${PLAN_PREFIX}_delta" \
  --drafts "$DRAFTS" --plan "$WORK/masks.json"
make report-data
```

The Delta worker checkpoints every complete batch on the private filesystem. Until all drafts are present, the checkpoints are recovery data. Collect and verify the full cohort before reporting.

### Completed Delta execution

The queued preemptible batch reservation was cancelled before allocating a GPU. To avoid the multiday batch delay, the run used two allocations in `gpuA100x4-interactive` with one A100 and a one-hour time limit per job. Both used the same staged inputs and shared checkpoint directory. The completing job resumed from the 12 batches saved by the timed-out job. The full outputs are preserved under the private Delta run directory and in the local cache. The [execution receipt](../../results/rq6_refine_test_judge_d9a835d5d7ab_delta/execution.json) verifies the original files, job states, timings and checkpoint hashes.

For read-only reproduction, point `WORK` at the sealed local cache, `DRAFTS` at the original test draft file and `DELTA_PRIVATE` at the original interactive run directory. The cached worker output is byte-identical to Delta's `output/result.json`.

```sh
sacct -X -n -P -j 24720361,24720607,24722192 --format=JobIDRaw,Partition,State,ElapsedRaw,ExitCode
python scripts/t5_delta.py collect --inputs "$WORK/delta-interactive" \
  --worker-result "$WORK/delta-chain-worker.json" --plan "$WORK/masks.json" \
  --job-id 24720607+24722192 --allocated-seconds 6291
python scripts/t5_test_results.py --run results/rq6_refine_test_judge_d9a835d5d7ab_delta \
  --drafts "$DRAFTS" --plan "$WORK/masks.json"
make report-data
```
