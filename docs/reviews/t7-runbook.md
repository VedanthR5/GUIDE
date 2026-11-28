# T7 execution

Use the frozen GSM8K dev drafts, the original 100-problem T2 pilot, LLaDA at the recorded revision, greedy decoding with 64 steps and the `gsm8k-v3` scorer. Work from PR #25. Keep reviewer returns and approval receipts in the team's private intake directory.

## Completed run and remaining work

The approved four-arm development run and blinded reasoning review are complete. See the [T7 card](../tasks/T7-finding-fixing.md) and [committed run evidence](../../results/rq9_oracle_07303cd70596af8f/metrics.json). The launch commands below are retained for reproducibility and recovery, not a request to launch the same run again. The [closeout export and evidence](closeout/README.md) provide cohort accounting, report-safe per-draft outcomes and saved-edit coverage. The model assessment uses the existing data, with independent predictive validation outstanding. Keep the run non-final until report eligibility is explicitly approved.

## Human work

- Lock the independent T5 returns and adjudicate the first error and dependencies using the [T5 handoff](t5-review-handoff.md). Use the documented adjudicated JSONL schema. Keep the judge sealed until the human labels are frozen.
- Complete all ten [token-alignment checks](t7-token-alignment.md). Resolve any flagged mapping before preparing an oracle plan. The reviewer creates a JSON receipt with their `reviewer`, `reviewed_at` (YYYY-MM-DD), the sheet's `alignment_sha256` and all ten reviewed `approved_problem_ids`.
- Approve the exact plan and cost after the CPU analysis. The approver records `approver`, `approved_at` (YYYY-MM-DD), `plan_sha256`, `cost_sha256` and a numeric `max_usd`. Check other queued compute and any team reserves against the monthly ceiling before authorizing launch.

## CPU commands

Set `DRAFTS` to the existing frozen dev `drafts.jsonl` and `T7_PRIVATE` to an existing private intake directory. Use the CPU Python environment with the cached LLaDA tokenizer at the revision in the alignment sheet. The commands create new output files.

```sh
PACKET=data/labels/rq6/pilot.jsonl
python scripts/t7_saved_analysis.py --drafts "$DRAFTS" --replay-only \
  --out "$T7_PRIVATE/saved_replay.json"

python scripts/t7_oracle_preflight.py --packet "$PACKET" --drafts "$DRAFTS" \
  --labels "$T7_PRIVATE/adjudicated.jsonl" --alignment-review "$T7_PRIVATE/alignment_review.json" \
  --out "$T7_PRIVATE/plan.json"
python scripts/t7_saved_analysis.py --drafts "$DRAFTS" --plan "$T7_PRIVATE/plan.json" \
  --out "$T7_PRIVATE/saved_analysis.json"
python scripts/t7_cost.py --plan "$T7_PRIVATE/plan.json" --out "$T7_PRIVATE/cost.json"
shasum -a 256 "$T7_PRIVATE/plan.json" "$T7_PRIVATE/cost.json"
```

Before labels arrive, use `python scripts/t7_cost.py --upper-bound --out "$T7_PRIVATE/budget_scenario.json"` for the largest possible cohort. Read the saved-edit analysis before requesting GPU approval. It reports repairs with and without coverage. Soft's whole-line exposure is reported alongside strength. The cost receipt counts eligible cases, arm requests, unique masks per draft and expected forward passes. It uses logged L40S times from the T2 fixed-rule and entropy comparisons. The approval check uses a larger allowance based on the slowest historical rate plus startup margin. The exact cost estimate depends on the reviewed cohort.

## GPU commands after approval

```sh
modal run --detach modal_app.py::t7_oracle --packet "$PACKET" --drafts "$DRAFTS" \
  --labels "$T7_PRIVATE/adjudicated.jsonl" --alignment-review "$T7_PRIVATE/alignment_review.json" \
  --plan "$T7_PRIVATE/plan.json" --cost "$T7_PRIVATE/cost.json" \
  --budget-approval "$T7_PRIVATE/budget_approval.json"
```

The launcher prints the new run directory and saves the call ID. Use the printed directory to reconnect.

```sh
python scripts/t7_oracle_launch.py --collect "results/rq9_oracle_${PLAN_SHA256_PREFIX}"
```

The prefix is the first 16 characters of the plan SHA-256. Compare each oracle with its own exact-count entropy control. Review a blinded sample of edits for actual reasoning repair before reporting that outcome, and record the second-person results check in the PR.
