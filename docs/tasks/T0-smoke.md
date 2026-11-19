# T0-smoke  End-to-end smoke test on 8 dev problems
RQ: all              Status: done. The open answer-extraction item below was resolved by T0b (`gsm8k-v2`, then `gsm8k-v3`).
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
  - compute_log.csv includes both smoke stages, with the GPU named as on Modal's price list. Log a separately launched S = 64 probe as its own row.
  - Resume works: stop the refine run partway (Ctrl-C), rerun the same command, and check it finishes without redoing finished problems
  - `python scripts/mask_shares.py --split dev --cache-tag smoke --limit 8` runs on the 8 smoke drafts (plumbing check only)
Compute estimate: < 0.5 GPU-h
Feeds: nothing (plumbing), plus the speed numbers that size the midway runs
T0 run review (2026-11-17):
  - Draft and refine ran on Modal L40S. S = 8 metrics and the interrupted checkpoint IDs are in results/smoke_specref_s8/. The process received SIGINT and a fresh worker completed the run with the same config. The checkpoint prefix was byte-identical afterward. Each per-problem row records how many visible token IDs were verified.
  - The tokenizer decoded the prompt and draft exactly at their boundary for all smoke rows. The mask token matches the official ML-GSAI/LLaDA generate.py. Hidden-state keys, token spans, entropy bounds, mask shares, and the S = 8 accuracy identity passed.
  - The S = 64 timing probe used configs/smoke_refine_s64.yaml on the first cached smoke draft. See results/smoke_specref_s64/metrics.json. Its wall time is logged separately.
  - Answer extraction is open. See results/smoke_specref_s8/answer_review.csv for a Codex review of each draft and edit. Follow-up questions, truncated arithmetic, and malformed endings can make the parser select an unrelated number. Review scoring on dev before T1. The smoke results keep the original scorer and remain final: false.
