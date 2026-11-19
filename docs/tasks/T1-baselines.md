# T1-baselines  Baseline results for the midway (RQ1)
RQ: RQ1              Status: done. Test replication done and verified, the 10-problem human spot-check is done, and the test column of `mask_shares.tex` is filled (PR #15). See the test replication section at the end.
Depends on: T0-smoke and T0b-stop-and-score (done, settings approved in PR10)
## Original dev drafting stage, 2026-11-18

The team froze 384 new tokens, the current prompt, `gsm8k-v2`, and all six stop markers in `docs/decisions.md`. The user authorized T1 dev drafting and a fresh blind check. This stage does not launch test drafting or refinement and does not change the frozen scorer.

1. Draft all 500 dev problems once through `modal_app.py`, using `configs/t1_dev_draft.yaml`. The new cache is `cache/gsm8k_dev_t1_frozen_v2_cap384/` on local disk or the Modal volume. Do not mix it with old untagged, smoke, or pilot caches. Resume the same config if interrupted.
2. Before generation, select 50 fresh dev IDs with seed 10423, excluding the 58 IDs previously inspected in T0 and T0b. `results/t1_dev_draft_v2/blind_selection.json` records the exact sample, exclusions, and split hash. Export only id, kind, question, and draft text after drafting completes.
3. Have a fresh GPT-6.2 Sol reviewer at medium reasoning read those 50 outputs without gold, parser readings, or previous audit context. Use the same answer, incomplete, ambiguous, and none statuses as T0b, with exact supporting quotes. Validate quotes using the existing review helpers. Review disagreement measures extraction fidelity rather than mathematical correctness. Leave human confirmation empty for new disputes. On 2026-11-18 the user directed a fresh Claude subagent (Claude Opus 5.5) to do this review instead, with the same T0b instruction. It saw only `review_input.jsonl`.
4. Run `python scripts/t1_dev_audit.py export` after download and `python scripts/t1_dev_audit.py compare --reviewer "<who reviewed>"` after the blind output is saved as `results/t1_dev_draft_v2/review_output.jsonl`. Save non-final A0 with its bootstrap interval, stop reasons, extraction counts, token lengths, timing, cache and scorer hashes, the blind records, and the comparison summary under `results/t1_dev_draft_v2/`. Verify feature dimensions and immutable source hashes. No F or B is defined for drafting alone.
5. Log compute and AI use, run the CPU suite and report regeneration, and submit a PR for team review. Stop before test or refinement. Any scorer change requires a new dated team decision and a new version, not a silent fix during this check.

```bash
modal run modal_app.py --config configs/t1_dev_draft.yaml
# Download into an existing local directory, then inspect the completed cache.
modal volume get guide-data cache/gsm8k_dev_t1_frozen_v2_cap384 cache/
```

### Parallel execution update

The user requested parallel execution after an attached-client cancellation and a stalled download. The 50 feature-complete checkpoint rows are preserved. The remaining 450 IDs are partitioned across four isolated caches, with 113, 113, 112, and 112 rows. `shard_plan.json` and `configs/t1_dev_shard*.yaml` record every ID. CPU validation checks that the union is exactly the original 500 IDs, with no overlap and identical frozen draft settings. The original blind sample remains unchanged.

Model weights and the dataset are downloaded once to the shared volume on CPU. A CPU-only offline check verifies the frozen model revision and all 500 dev inputs before allocating GPUs. Each detached GPU job uses cached assets and its own output directory through the existing runner. Completed shards are merged on CPU into the canonical T1 cache with duplicate, missing-ID, settings, feature, and preserved-checkpoint checks. Both interrupted launches are included in compute accounting. This changes execution and caching only, with no scorer or generation-policy changes.

Dev acceptance checks

- Exactly the 500 committed dev IDs, each once, with frozen settings and complete matching features.
- The blind selection is committed before generation and excludes all prior development examples.
- Fifty valid blind records, exact evidence validation, a generated agreement summary, and a human disagreement sheet.
- Source hashes for the scorer, protocol, splits, and evaluator match the pre-run snapshot. No test or refinement work.
- Compute log, AI-use log, result artifacts, and generated report data are committed. All checks pass.

## Original baseline acceptance checks

After the fresh-dev scorer check is reviewed, T1 can proceed with `configs/draft_gsm8k_test.yaml`, `configs/specref_topk_s64_test.yaml`, and `configs/specref_topk_s8_test.yaml`, using the same test IDs and a separately frozen cache. CPU mask-share analysis and dev calibration for T2 remain subsequent tasks. The full-baseline acceptance checks below are not completed by the dev stage.

Replication settings to state in the report: SpecRef's three-part mask (top 60% by entropy, ±2 tokens around math characters, every token past position 150), our math character set (digits and + - * / = × ÷, since the paper doesn't give its regex and its code isn't public), our drafting prompt (decisions.md, 2026-11-17), and answer extraction (src/guide/answers.py).
Outputs: cache/gsm8k_test_t1_frozen_v2_cap384/, cache/gsm8k_dev_t1_frozen_v2_cap384/, results/t1_dev_draft_v2/, results/specref_topk_s64_test/, results/specref_topk_s8_test/, results/mask_shares_*.json, configs/budgets_dev.yaml; then `make report-data` fills results/index.csv and reports/midway/tables/{replication,mask_shares}.tex
Acceptance checks:
  - Phi-2 A0 reported with 95% CI (paper: 47.38%)
  - SpecRef A, F, B, masked share, seconds/problem, and forward passes reported (paper: 54.28% at S = 64)
  - Both test refine runs have the same ids_sha256, and replication.tex shows the same A0 for each
  - A second person reran or spot-checked 10 problems, including answer extraction
  - compute_log.csv rows present (needed for the midway compute section), with run_name filled in
  - mask_shares files committed and mask_shares.tex filled: fixed rules' share, visible share, ρ_SpecRef, ρ_free,SpecRef, and how many drafts have nothing left visible
  - configs/budgets_dev.yaml committed, with every `achieved` within ±0.01 of its target
  - `make report-data` run and its outputs committed
Compute estimate: drafting ~1 GPU-h; SpecRef S = 64 on 1,319 problems ~2.5 GPU-h at the paper's reported RTX 4090 speed (6.8 s/problem). Measure real speed in T0
Feeds: midway Table (replication: paper vs ours), mask-shares table, midway Section 7 (compute)


## V3 development scorer and replication handoff, 2026-11-18

The original PR #11 draw excluded 58 T0 and T0b IDs. For this validation, the first
preselection excluded those 58 and the original 50. Five of the selected IDs also
appeared in PR #11's marker-scan lists. We kept the first review, removed every
listed scan ID from eligibility, and committed five random reserve IDs before their
blind reading. The scorer stayed fixed. The [final selection](../../results/t1_dev_draft_v3/fresh_selection.json)
identifies the replacements, seed, and sampling pool. The 50 baseline edit IDs were
drawn from the shared 100 and committed before inference in `2277082`.

Fresh GPT-6.2 Sol reviewers read only the questions and verbatim generated texts.
The comparisons validated evidence before joining gold. [Random draft check](../../results/t1_dev_draft_v3/fresh_unseen_review/summary.json)
and [targeted changes](../../results/t1_dev_draft_v3/changed_review/summary.json) include
status counts, flips, and disagreements. The targeted check has one invalid numerical
quotation. The reviewer converted “2 hours and 15 minutes” to 2.25 hours. The existing
validator requires a directly stated value and excluded that row from the flip rate.

The canonical development cache remains on `guide-data` at
`cache/gsm8k_dev_t1_frozen_v2_cap384`. The full set and its fixed shared 100 have
separate mask-share files. The 18 calibrated rules in `configs/budgets_dev.yaml`
apply to the tagged shared 100. The mean fraction of remaining visible tokens
masked excludes drafts with zero visible tokens.

The test draft job uses `configs/draft_gsm8k_test.yaml`. Eight detached workers each
generated a disjoint set of IDs. Generation-only mode stores the raw text, per-token
features, and line hidden states with scoring deferred. The S = 64 and S = 8 test
configs both select the entire tagged test cache for the next task.

**Development baseline complete.** The shared 100 produced 19 fixes and six breaks.
The [baseline verification](../../results/decomp_specref_dev/verification.json)
checks every draft hash and v3 reading, the metric identity, intervals, counts,
and actual forward passes. The [edit check](../../results/decomp_specref_dev/edit_review/summary.json)
passed with zero correctness-label flips in 50, so the decomposition table now includes the run.

**Test drafting complete.** The canonical cache on `guide-data` contains the 1,319
expected, unscored test IDs, each with aligned token features and line hidden states.
A fresh download matched the three local file hashes. The [generation manifest](../../results/t1_test_draft/manifest.json)
records the model revision, per-shard Modal jobs, and round-trip checksums.
The next task can evaluate these drafts with v3 and run the paired S = 64 and S = 8 refinements.


## Test replication and the first RQ2 dev point, 2026-11-18

Five refine runs read the frozen caches (`t1_frozen_v2_cap384`) and score every draft and edit with
`gsm8k-v3` at run time. Nothing was tuned on test. The selective-math runs use the frozen parameters in
`configs/budgets_dev.yaml`. Every run recorded commit `e446d37` without uncommitted code.

| Run | Modal app | Notes |
|---|---|---|
| `specref_topk_s64_test` | `ap-3JOxuiHhbOjDNbJXhynZRm`, then `ap-UVV922Ibfl5Qz8YxeflDl7` | Cancelled after 779 of 1,319 problems, then resumed with the same config |
| `specref_topk_s8_test` | `ap-HicZrEd6sxVn00jfLrYsO0` | |
| `m_sel_topk_30_dev` | `ap-z0SfBR94innIxm4mI4hVi1` | |
| `m_sel_graded_30_dev` | `ap-vaYDat4r3pCSQMVarooHKK` | Seeds 0, 1, 2 |
| `m_sel_random_30_dev` | `ap-2RebO53FasdsdatQm8UNRO` | Seeds 0, 1, 2 |

**Why S = 64 was resumed.** `modal_app.py` calls the GPU function with a synchronous `.remote`. Modal
cancels a synchronous call about two minutes after the local client loses its connection, even with
`--detach` (Modal guide, function invocation methods, "Durability"). The container log shows the
cancellation signal. The run resumed from its 779 saved rows. Those rows are identical in the final
file. The cancelled session has its own compute-log row, timed from Modal's app metadata. Keep the
launching machine awake and online for long runs.

**Checks.** `python scripts/t1_replication_checks.py` writes `results/<run>/verification.json` for each run
and [`results/t1_replication_checks.json`](../../results/t1_replication_checks.json). It confirms these points:

- Every requested ID appears exactly once.
- Each draft and each edit, re-read with v3 from the cached text, matches the saved outcome.
- The metrics, Eq. 1, and the bootstrap intervals recompute exactly.
- Each draft's hidden count gives its masked share. Forward passes equal the smaller of S and the hidden count.
- Both test runs have the same `ids_sha256`, the same drafts hash as the [test handoff manifest](../../results/t1_test_draft/manifest.json), the same A0, and the same draft outcome on every problem.
- The three dev runs share the IDs and drafts of `configs/budgets_dev.yaml` and `decomp_specref_dev`, and each realized share is within ±0.01 of 0.30.

The report tables `replication.tex`, `rq2_paired_dev.tex`, `masking_dev.tex`, and `compute.tex` regenerate
from these folders.

**Masked share definition.** Two of the shared 100 dev drafts are empty (dev 117 and 5013). Calibration
skips drafts without tokens, while the refine runs count them as share 0. Over the 98 nonempty drafts,
TopK at ρ = 0.30 hides the calibrated share exactly, and over all 100 its realized share is lower.
The difference is within the tolerance. Nothing was changed.

**Spot-check (acceptance check, done).** [`results/specref_topk_s64_test/spot_check.csv`](../../results/specref_topk_s64_test/spot_check.csv)
holds 10 test problems drawn with seed 10423 from the S = 64 run, with question, draft, edit, gold,
and both extracted answers. Vedanth Ramanathan adjudicated all 10 in its `human_check` column on 2026-11-18
(commit `4084ef1`). Each call agrees with the run's saved label: 2 fixed, 4 stayed correct, and 4 stayed wrong.
One extraction error does not change a label. In test 1163, v3 reads 2 from an edit that states six, and
both the draft and the edit are wrong (gold 12). Test 966 has an empty draft and edit. It stays in the denominator
as wrong. `scripts/t1_replication_checks.py` keeps this file and never rewrites it.

**PR #12 blind checks after the human calls.** The same file records the correctness-label flips
with each `human_confirm` call in place of the blind reviewer's reading, next to the reviewer-only
counts. Scores are unchanged.

Both remaining acceptance items are now done. The human spot-check is above. PR #15 ran
`scripts/mask_shares.py --split test --cache-tag t1_frozen_v2_cap384`, which fills the test column of
`mask_shares.tex`. Its full SpecRef share equals the S = 64 test run's mean masked share.
