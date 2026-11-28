# T5 test confirmation

**RQ6, core. Frozen November 27, 2026 before new test predictions or outcomes.** This task extends the completed T5 development comparison to all 1,319 GSM8K test problems. Team approval of the plan and the separate API and Modal budgets is required before billable execution. Test outputs start as non-final and require a results review before promotion.

## Frozen inputs

- Use the T1 Phi-2 test drafts without regeneration. Draft bytes have SHA-256 `8cb44147eb365e00ccb98898a6b7f9036ecfeb0311b719cee7484aa798706e78`, cohort ID digest `5b042a7b0b23` and Phi-2 revision `810d367871c1d460086d9f82db8696f2e0a0fcd0`. Verify the full digest, exact test IDs, settings file and model provenance against the [T1 receipt](../../results/t1_test_draft/manifest.json).
- Use only the saved full SpecRef S=64 test run ([verification](../../results/specref_topk_s64_test/verification.json)), including its scorer and per-problem digest. Its historical LLaDA revision is inferred from the [November 18 snapshot evidence](../decisions.md#2026-11-18-llada-revision-record-pending-team-review). The historical test manifest does not record a commit revision from within that worker. The new run pins `08b83a6feb34df1a6011b80c3c00c7563e963b07`, reuses the development infiller and runs greedy S=64, seed 0 and scorer `gsm8k-v3`.
- Judge each nonempty scoring-prefix draft with the [existing prompt](../../data/labels/rq6/judge_prompt.txt), [strict schema](../../data/labels/rq6/judge_output.schema.json), `gpt-6.1-terra`, medium reasoning and tool-free OpenAI Responses API. The request contains only the question and numbered verbatim draft lines, plus the fixed instructions. IDs and hashes are local lineage. Hide gold answers, labels, correctness, checker results and past edits. Use the same transport throughout. Save one record per ID with request lineage, model returned, usage and latency where available. Seal the records in request order with SHA-256 before plans or outcome joins. Refuse a returned model mismatch for the whole cohort.

## Policies and contrasts

| Policy | Intervention |
| --- | --- |
| Unedited Phi-2 | Keep every draft. |
| Full SpecRef | Reuse every saved S=64 SpecRef edit and its recorded outcome. This is the historical cross-policy benchmark. |
| Judge-gated SpecRef | Use the exact saved SpecRef edit only when the validated judge identifies a token-aligned first error. Otherwise keep Phi-2. |
| Judge suffix | Hide from the start of the first flagged line through the end of the draft. |
| Exact-count entropy | On the same drafts selected by the judge, hide as many tokens as the judge suffix, selecting highest transferred Phi-2 entropy with the existing tie ordering. |
| Finder-free suffix | Hide the last ceiling of 0.2726393857407805 times the token count for each draft. The fraction comes from the committed [development plan](../../results/rq6_refine_dev/plan_judge.json). |

The primary comparison is judge suffix versus exact-count entropy. It holds the edited drafts and per-draft token counts fixed and tests placement. Judge-gated versus full SpecRef isolates the effect of the gate while preserving the available edits. Additional paired contrasts compare judge suffix with judge-gated SpecRef, finder-free suffix, full SpecRef and unedited Phi-2. The finder-free comparison bundles selection, placement and potentially different realized budgets. Report it as a policy comparison, along with the observed shares. The full SpecRef comparisons include fixed math and position expansion and also compare complete policies. Report unadjusted two-sided exact McNemar p-values with the primary contrast distinguished from secondary contrasts. Report paired problem bootstrap 95% intervals for accuracy, fix and break differences using the appropriate denominators.

## Failures, metrics and acceptance

- Keep all 1,319 problems. Empty scoring-prefix drafts, clean or unlocalizable responses, malformed or refused responses, failed requests and localized lines without aligned tokens yield no judge edit. Empty drafts receive no mask. Continue the finder-free suffix independently of judge failures. Make one API attempt per nonempty request with automatic retries disabled. A recorded interrupted attempt is retained as a failed attempt. Reject incomplete or duplicated cohorts and mismatched provenance. A failed GPU job yields no partial evaluation.
- Report accuracy on all drafts, fix rate among initially wrong drafts, break rate among initially correct drafts, intervention rate and mean token mask share with zeros for unchanged cases. Report counts, per-policy LLaDA passes and latency, judge overhead, actual unique inference work after mask deduplication, estimated billed compute and historical reuse separately. Report conditions and costs even if the primary comparison is null. Final-answer correctness is the only test endpoint.
- Run offline preflight and CPU tests before asking for approval. Record the frozen protocol commit, API request seal and approved budgets, and verify historical saved edit lineage at the outcome join. Use an exclusive run directory keyed by the derivative mask plan. Do not replace prior predictions or runs.
