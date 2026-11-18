# T0-smoke  End-to-end smoke test on 8 dev problems
RQ: all              Status: in progress
Depends on: none
Command (any platform and any GPU that fits LLaDA-8B; see README "Colab or Modal?"; on Colab, notebooks/colab_guide.ipynb runs these):
  python scripts/run.py --config configs/smoke_draft.yaml --platform <colab|local> --gpu <GPU> [--cache ... --results ...]
  python scripts/run.py --config configs/smoke_refine.yaml --platform <colab|local> --gpu <GPU> [--cache ... --results ...]
  (or: modal run modal_app.py --config configs/smoke_draft.yaml, then smoke_refine.yaml)
Outputs: cache/gsm8k_dev_smoke/ (its own cache, so the real dev drafts are never mixed with smoke drafts); results/smoke_specref_s8/{metrics.json,per_problem.jsonl,outcomes.csv,manifest.json}
Acceptance checks:
  - 8 drafts, each with token_spans, entropy_norm in [0,1], line_spans
  - LLaDA MASK_ID and chat template match the official LLaDA repo (fix refine.py if not)
  - Prompt boundary: the LLaDA input is the chat-template prompt followed by the draft tokens. Decode both parts for 2 problems and check the draft starts exactly where the prompt ends
  - Preserved tokens: for 2 problems, every visible draft token id is unchanged after infilling (compare the token ids, not only the text). per_problem.jsonl's masked_view shows which tokens were hidden
  - Answer extraction: for all 8, check by eye that the extracted number matches what the draft and the edit actually say
  - metrics.json satisfies Eq. 1 (asserted in code)
  - Record seconds_per_problem and forward_passes_mean at S = 8, and time one problem at S = 64. This sets the dev subset size and whether the test replication runs on all 1,319 problems or a 500 subset (decisions.md, 2026-11-17 night)
  - compute_log.csv got two rows, with the GPU named as on Modal's price list
  - Resume works: stop the refine run partway (Ctrl-C), rerun the same command, and check it finishes without redoing finished problems
  - `python scripts/mask_shares.py --split dev --cache-tag smoke --limit 8` runs on the 8 smoke drafts (plumbing check only)
Compute estimate: < 0.5 GPU-h
Feeds: nothing (plumbing), plus the speed numbers that size the midway runs
Notes: draft.py and refine.py have never run on a GPU. Expect small API fixes; record them in decisions.md.
