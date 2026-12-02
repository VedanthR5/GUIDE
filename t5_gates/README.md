# T5 draft gates

Code for [docs/tasks/T5-draft-gates.md](../docs/tasks/T5-draft-gates.md): draft gates, line routers, the S=8 vote and Soft hints on the 500 router drafts. It calls the shared `guide` package and never edits it.

| File | What |
|---|---|
| `common.py` | Constants (revisions, seeds, cohorts, ledger) and small helpers |
| `inputs.py` | Draft cohorts and their checks against the judge requests and the saved runs' masked views |
| `features.py` | Phi-2 features from saved token IDs through upstream's `generate_features`, written as a draft cache |
| `models.py` | Gate inputs, logistic regression, trees, the GRU and transformer, training loops |
| `fit.py` | Fits on train, cutoffs, `frozen.json`, and model scores on dev or test |
| `refill.py` | Pinned LLaDA, line plus tail with exact-count entropy, Soft hints, and the mask check |
| `score.py` | Every setup on one evaluation set, with paired statistics |
| `replay.py` | Independent replay of the scored counts (protocol rule 8) |
| `launch.py` | Plan, cost and approval for every Modal launch, and the separate ledger |
| `modal_app.py` | Modal entry points |
| `cli.py` | Local steps |

## Order

Each Modal step is planned, approved and then launched:

```
python -m t5_gates.launch plan <kind> --run-name <name> --args '<json>' --seconds <estimate> [--input <path>]
# review results/<name>/plan.json and cost.json, write results/<name>/approval.json from approval_template.json
git add results/<name> && git commit
modal run t5_gates/modal_app.py::launch --run-name <name>
modal volume get guide-data results/<name> results/   # for steps that write to the volume
```

1. `python -m t5_gates.cli verify-inputs --dir <local copy of /inputs/drafts>` checks the three draft files and records their SHA-256.
2. `prepare_assets` downloads Phi-2, LLaDA and GSM8K at the pinned revisions.
3. `features` with `{"split": ..., "input_sha256": ...}` once per split builds the draft caches.
4. `mask_check` with `{"saved_runs": {"dev": "decomp_specref_dev", "test": "specref_topk_s64_test"}}` (bind both `per_problem.jsonl` files with `--input`) must report no mismatches before any LLaDA run.
5. `specref` with `{"config": "configs/t5g_specref_train500.yaml"}` (bind the config with `--input`). The run name equals the config's.
6. `fit` fits every model and scores the dev drafts. Then copy `results/t5g_fit` and run `python -m t5_gates.cli freeze`. Commit `frozen.json` before any dev 400 scoring, and copy it back to the volume (`modal volume put guide-data results/t5g_fit/frozen.json results/t5g_fit/frozen.json`), because `predict` and `plan_linetail` check it there.
7. `specref` for `t5g_specref_dev400` and `t5g_specref_s8_dev500`, `soft_hint` with `{"split": "dev", "level": "20" or "50", "ids": [...dev 400...]}`, `plan_linetail` then `linetail` with `{"split": "dev", "plan_file": ...}`.
8. `python -m t5_gates.cli score --set dev`, then `python -m t5_gates.cli replay --set dev`.
9. Commit the test plan in the card before any test step.
10. `predict` with `{"split": "test", "frozen_sha256": ...}`, then copy `results/t5g_fit/predictions_test.json` from the volume.
11. `specref` for `t5g_specref_pin_test100`, then `python -m t5_gates.cli pin-check`.
12. `plan_linetail` then `linetail` with `{"split": "test", ...}` as for dev.
13. `python -m t5_gates.cli score --set test`, then `python -m t5_gates.cli replay --set test`.

Compute rows go to `docs/compute_log_t5_gates_modal.csv`, which has its own monthly budget check.
