# T0b Draft stopping and answer extraction

Status: in progress. Depends on T0 smoke. RQ1 prerequisite. Needs team approval before T1.

Acceptance checks

- Inspect every smoke draft and edit, verify marker placement, document the reference protocols, and exercise generation with the installed Transformers version.
- Stop and trim follow-ups, record the stop reason, and verify that all saved features describe the kept tokens.
- Apply one gold-blind extractor to drafts and edits. Save the method and every seed's edited text. Add CPU regressions for the smoke failures.
- Compare the current and boxed prompts on the same 50 dev IDs at 256 tokens. Use isolated caches, SpecRef S=64, and non-final configs. Record timings excluding model load, stop reasons, extraction methods, truncation, A0, A, F, and B.
- Have a fresh GPT-6.2 Sol reviewer at medium reasoning read only id, kind, question, and text. Validate its quoted evidence, compare answers, and join gold only to measure label changes. Leave disagreements for a teammate to confirm.
- Submit the rules, generated results, audit, compute log, AI-use entry, and decisions about truncation, prompts, and ambiguity in one PR. T1 requires a separate decision.

### Smoke evidence

In 4766, follow-up problems overwrite the original conclusion. In 4098, the old scorer reads a denominator in a follow-up. Their observed headings are `Follow-up Question 1:` and `Follow-up Questions:`. The shared delimiter is the literal prefix `\nFollow-up Question`. The other observed delimiter is `\nComplete detailed textbook-level solutions`, which follows a completed response in 139, 519, 2124, and 2527. The old draft code already trimmed `\nQuestion:` after generation. This retained compatibility boundary did not appear in the saved smoke texts. An exact search of each dev reference solution found none of the three delimiters. Numbered subquestions in 307 occur inside its calculation and must survive. [GSM8K train source used with the committed dev indices](https://github.com/openai/grade-school-math/blob/master/grade_school_math/data/train.jsonl)

Drafts 307 and 6291 end in an equals sign. Draft 307 starts with the literal `<|question_end|>Solution:`. Its edit starts with `<|blank_1|>`. These prefixes occur before substantive reasoning. Several edits repeat words or contradict intermediate arithmetic while still stating a final number. The S8 and S64 edits of 139 both repeat their stated answer at the beginning and end. The S8 edit of 307 ends in competing corrupted numeric lines. In the S8 edit of 519, a complete cost calculation precedes a damaged box. The conservative fallback abstains there, which can still count as a break. A teammate should decide how to treat such endings. See [the original smoke review](../../results/smoke_specref_s8/answer_review.csv).

### Reproduce the audit

The four configs start with `configs/t0b_`. Each refinement uses its matching draft cache. Run `python scripts/summarize_t0b.py` with both caches and result folders present. It checks paired IDs, draft hashes, and saved feature dimensions before writing per-arm summaries. Each result folder contains its reviewed texts and draft audit.

Export and compare one arm with the commands below. The other arm uses `boxed` in both paths. Only `review_input.jsonl` goes to the reviewer. After comparison, a teammate reads each dispute in `review_disagreements.csv` and enters the text's stated answer or status with a brief reason in `human_confirm`. Judge what the text says without solving the question. Those judgments are pending team review.

```bash
run=results/t0b_current_refine_s64
drafts=cache/gsm8k_dev_t0b_current/drafts.jsonl
python scripts/review_pilot.py export --run "$run" --drafts "$drafts"
python scripts/review_pilot.py compare --run "$run" --drafts "$drafts" --model "GPT-6.2 Sol (medium)"
```

The blind reader received this instruction: “For each row, report what the text itself gives as its final answer to the question. Don't solve the problem, and don't fix the model's arithmetic. Return one JSON line per row with: id, kind, status (answer, incomplete, ambiguous, or none), answer, and evidence (an exact quote from the text that states the answer).” Non-answer statuses use JSON null and quote the passage supporting the judgment.

### PR #9 review follow-up, 2026-11-18

Authorized scope: widen stops after scanning both saved draft sets and dev references, add real-text parser regressions, rescore on CPU without changing original outputs, re-review only changed or still-disputed current-prompt readings, and redraft only the nine current-prompt cap hits at 384 in a separate cache. No T1 or final run. The cap, scorer, and markers need team approval.

Candidate marker list is now `\nFollow-up`, `\nExercise`, `\nPh.D.-level Essay:`, `\nTopic:`, `\nComplete detailed textbook-level solutions`, and `\nQuestion:`. In the 100 saved drafts, the first catches current 3818 (`Follow-up Puzzle:`) and 5613 (`Follow-up questions:`). Exercise catches current 2384 and 4648 (`Exercise 2:`), and boxed 2101 (`Exercise:`). The essay and topic markers occur in current 4207, after the allowance solution. Every occurrence follows the original solution, and none appears in any of the 500 dev reference solutions. The last two markers retain the smoke evidence above. Numbered `Question 1:` headings survive. The separate cap-check config selects exactly the nine recorded max-token rows.
