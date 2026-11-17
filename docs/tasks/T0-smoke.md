# T0-smoke  End-to-end smoke test on 8 dev problems
RQ: all              Status: todo
Depends on: none
Command:
  python scripts/run.py --config configs/smoke_draft.yaml --platform colab --gpu T4
  python scripts/run.py --config configs/smoke_refine.yaml --platform colab --gpu T4
  (or: modal run modal_app.py --config configs/smoke_draft.yaml, then smoke_refine.yaml)
Outputs: cache/gsm8k_dev/drafts.jsonl, line_hidden.npz; results/smoke_specref_s8/{metrics.json,per_problem.jsonl,manifest.json}
Acceptance checks:
  - 8 drafts, each with token_spans, entropy_norm in [0,1], line_spans
  - LLaDA MASK_ID and chat template match the official LLaDA repo (fix refine.py if not)
  - edited text differs from the draft only at hidden positions (spot-check 2 by eye)
  - metrics.json satisfies Eq. 1 (asserted in code)
  - compute_log.csv got two rows
  - `python scripts/mask_shares.py --split dev` runs on the 8 smoke drafts (plumbing check only; T1 measures the real shares)
Compute estimate: < 0.5 GPU-h (T4 or L4)
Feeds: nothing (plumbing)
Notes: draft.py and refine.py have never run on a GPU. Expect small API fixes; record them in decisions.md.
