# T0b Draft stopping and answer extraction

Status: done. Depends on T0 smoke. RQ1 prerequisite. Approved by the team on 2026-11-18. The settings below are frozen for T1.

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

The commands below replay the original current-prompt comparison in a temporary copy. They preserve the live revised disagreement sheet and its human calls. Only `review_input.jsonl` went to the original blind reviewer. See the revision section below for the current replay commands and remaining human checks. The boxed arm is archived and is not being adjudicated.

```bash
run="$(mktemp -d /tmp/guide-t0b-original-review.XXXXXX)"
cp results/t0b_current_refine_s64/{manifest.json,per_problem.jsonl,review_input.jsonl,review_output.jsonl} "$run/"
drafts=cache/gsm8k_dev_t0b_current/drafts.jsonl
python scripts/review_pilot.py export --run "$run" --drafts "$drafts"
python scripts/review_pilot.py compare --run "$run" --drafts "$drafts" --model "GPT-6.2 Sol (medium)"
```

The blind reader received this instruction: “For each row, report what the text itself gives as its final answer to the question. Don't solve the problem, and don't fix the model's arithmetic. Return one JSON line per row with: id, kind, status (answer, incomplete, ambiguous, or none), answer, and evidence (an exact quote from the text that states the answer).” Non-answer statuses use JSON null and quote the passage supporting the judgment.

### PR #9 review follow-up, 2026-11-18

Authorized scope: widen stops after scanning both saved draft sets and dev references, add real-text parser regressions, rescore on CPU without changing original outputs, re-review only changed or still-disputed current-prompt readings, and redraft only the nine current-prompt cap hits at 384 in a separate cache. No T1 or final run. The cap, scorer, and markers were submitted for team approval. The final approval is recorded below.

Approved marker list is `\nFollow-up`, `\nExercise`, `\nPh.D.-level Essay:`, `\nTopic:`, `\nComplete detailed textbook-level solutions`, and `\nQuestion:`. In the 100 saved drafts, the first catches current 3818 (`Follow-up Puzzle:`) and 5613 (`Follow-up questions:`). Exercise catches current 2384 and 4648 (`Exercise 2:`), and boxed 2101 (`Exercise:`). The essay and topic markers occur in current 4207, after the allowance solution. Every occurrence follows the original solution, and none appears in any of the 500 dev reference solutions. The last two markers retain the smoke evidence above. Numbered `Question 1:` headings survive. The separate cap-check config selects exactly the nine recorded max-token rows.


The primary scorer is `gsm8k-v2`. All numeric explicit forms, including answer tokens such as `<|answer_1|>`, must agree or the result is `ambiguous`, scored wrong and counted separately from `none`. A bare `Answer: 1. First ...` starts numbered reasoning. When there is no explicit claim, malformed boxes and trailing equals signs still block fallback. Otherwise read the first quantity in the final prose sentence before the last-number fallback. Equations stay with the last-number fallback. Remove step ordinals and a leading purpose clause before reading the main clause. A boxed `N\%` means the numeric percentage N, so `\boxed{60\%}` is 60 rather than 0.6. These are lexical rules and cannot validate whether the text answers the requested task.

The final-sentence hypothesis alone changes 5 of the 50 current-prompt draft values under the widened stops. I read every change without using gold to select a reading:

| ID | Last-number reading after widened stops | Final-sentence reading | Text assessment |
|---|---:|---:|---|
| 2057 | 4 | 10 | Main clause says Jack needs 10 rocks, after the purpose clause and before the 4-pound modifier |
| 3193 | 5 | 55 | Explicitly concludes 55 minutes for 5 smoothies |
| 4959 | 10 | 21 | States 21 multiple-choice and 10 problem-solving questions separately. Separate counts, with heuristic reading 21. Vedanth now accepts the breakdown, with the scorer limitation documented |
| 5613 | 6 | 4000 | Concludes 4000 pictures of 6 megabytes before the follow-up |
| 6171 | 10 | 25 | Concludes $25 for 5 bananas and 10 oranges |

Across all v2 changes, 8 current drafts and 1 current edit change values. Draft changes are 2057, 2384, 3193, 4210, 4648, 4959, 5613, and 6171. The edit is 3193. In 4210 the text concludes $64.32, regardless of its arithmetic. In 2384 and 4648, trimming `Exercise 2:` exposes the existing 7 and 912 conclusions. 4207 and 3818 lose tangents without changing their extracted values. All pilot caches and original metrics remain unchanged. Scoring-time trimming cannot undo the effect those suffixes had on the original refinement, so these are rescores of the original pilots rather than new stopped refinement runs.

| Prompt and scorer | A0 | A | F | B | LLaDA released sensitivity A0 → A |
|---|---:|---:|---:|---:|---:|
| current original | 46.00% | 52.00% | 33.33% | 26.09% | — |
| current gsm8k-v2 | 54.00% | 54.00% | 26.09% | 22.22% | 44.00% → 50.00% |
| boxed original | 16.00% | 44.00% | 35.71% | 12.50% | — |
| boxed gsm8k-v2 | 18.00% | 48.00% | 41.46% | 22.22% | 14.00% → 44.00% |

| Prompt / output / scorer | boxed | hash | phrase | answer_token | conclusion | last_number | ambiguous | none |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| current / draft / original | 0 | 0 | 1 | 0 | 0 | 47 | 0 | 2 |
| current / draft / gsm8k-v2 | 0 | 0 | 0 | 0 | 27 | 21 | 0 | 2 |
| current / edit / original | 12 | 0 | 2 | 0 | 0 | 34 | 0 | 2 |
| current / edit / gsm8k-v2 | 12 | 0 | 2 | 0 | 15 | 19 | 0 | 2 |
| boxed / draft / original | 0 | 0 | 0 | 0 | 0 | 47 | 0 | 3 |
| boxed / draft / gsm8k-v2 | 0 | 0 | 0 | 0 | 13 | 34 | 0 | 3 |
| boxed / edit / original | 12 | 1 | 2 | 0 | 0 | 31 | 0 | 4 |
| boxed / edit / gsm8k-v2 | 13 | 0 | 2 | 1 | 9 | 21 | 1 | 3 |

The released LLaDA OpenCompass rule is one sensitivity column only. It runs on the original saved text, cuts at the first literal `Question:`, and returns the last signed integer or decimal with the exact released regex. Commas are not normalized by that regex. The sensitivity JSON also preserves F and B for inspection. The primary metric remains GUIDE v2. Both arms stay non-final.

The fresh GPT-6.2 Sol reviewer at medium reasoning saw 21 selected current-prompt outputs, with only id, kind, question, and text. All evidence quotes validated. There are 13 remaining parser/reviewer disagreements: 522 draft and edit, 883 draft and edit, 1324 draft, 1969 draft and edit, 3835 draft, 4562 edit, 4573 draft, 4959 draft, 5121 draft, and 6175 draft. These include incomplete calculations, unrelated tasks, and corrupted isolated numbers. The lexical scorer does not resolve these semantic cases. Agreement is not proof of accuracy.

[Human second-pass audit](../reviews/pr9-human-audit.md): Vedanth Ramanathan read all 67 original disputes and made each call, with ChatGPT helping draft the write-up. That review saw the parser and earlier blind readings, but did not use gold. Twelve unchanged current-prompt rows carry those human calls into `human_confirm`. Vedanth has also confirmed all nine changed rows in commit `a051ad0`: drafts 2057, 2384, 3193, 4210, 4648, 4959, 5613, and 6171, plus edit 3193. All 21 current-prompt human cells are filled. For 4959, he accepts the separate counts as an answer to the question, while approving the documented limitation of the scorer that extracts 21. In particular, the carried human call for 522 edit is `none`, while the blind reviewer reads 3 and the parser reads 15. No boxed adjudication was added. The original current disagreement CSV is preserved as `review_disagreements.original.csv`.

Reproduce the CPU artifacts with the commands below. The blind output is already saved and replay does not contact a reviewer. The original caches and per-seed outputs must be present for rescoring. The reference path is the GSM8K train JSONL used for the existing dev indices. The final command uses the downloaded nine-row cap cache and cached LLaDA tokenizer, with no model inference.

```bash
python scripts/rescore_t0b.py
python scripts/review_t0b_revision.py
python scripts/summarize_t0b_revision.py --references .planning/gsm8k-train.jsonl
```

### Nine-row cap check

| ID | Ends with numeric answer | Kept Phi-2 tokens | Draft seconds | Stop | Reading |
|---|---|---:|---:|---|---|
| 167 | yes | 288 | 13.56 | eos | 26400 |
| 883 | no | 287 | 12.11 | eos | Concludes there is no solution after contradicting its arithmetic. |
| 1324 | yes | 315 | 12.21 | stop_string | 120 |
| 3835 | no | 384 | 15.19 | max_tokens | Repeated mouse generations stop in the middle of a step. |
| 4207 | yes | 235 | 10.07 | stop_string | 26 |
| 4573 | no | 384 | 15.98 | max_tokens | Still setting up the number of boys, followed by whitespace to the cap. |
| 5121 | no | 384 | 15.42 | max_tokens | Stops before the remaining-rhinestones subtraction, followed by whitespace to the cap. |
| 5613 | yes | 104 | 4.66 | stop_string | 4000 |
| 6175 | yes | 350 | 14.73 | stop_string | 14 |

All nine used the current prompt at 384, the widened markers, and cache tag `t0b_current_cap384_v2`, through `modal_app.py`. Shared token prefixes match the original caches, and saved feature dimensions align. Five end with numeric answers. Three of the seven reasoning cap hits now reach a numeric conclusion, 167, 1324, and 6175. Row 883 instead claims no solution. Rows 3835, 4573, and 5121 still hit the cap. The two missed-marker cases, 4207 and 5613, stop after existing conclusions. Ending judgments describe the text, not its correctness. [Raw texts](../../results/t0b_current_cap384_draft/draft_texts.jsonl) and [ending evidence](../../results/t0b_current_cap384_draft/ending_review.gsm8k-v2.json) are saved.

Per-row times include generation and the feature pass, but exclude queue and model load. They sum to 113.92 seconds. The runner logged 819.9 elapsed seconds and an estimated $0.4441 at the configured rate, including queue and model download. The live app was `ap-Wt1d0F7tCDfD4AJSncvO6e`. No LLaDA refinement was launched.

LLaDA tokenizes the entire question and kept draft at every pass. Holding the widened markers fixed, replacing only these nine drafts changes the 50-problem pilot from 11,562 to 11,971 summed question-plus-draft positions. That adds 409 positions. Applying the existing masks on CPU gives 3.60% more token-pass work. Scaling the saved original S64 timing gives an estimated 4.12 extra seconds for these 50 problems, about $0.0022 at the repository's L40S rate. A quadratic attention-work proxy rises 11.43%, equivalent to 12.85 extra seconds if all runtime scaled that way. These are model-free cost proxies, not measured runtimes or bounds. The full 384-token refinement cost remains unmeasured. Tokenizer differences, prompt length, masks, and whitespace are included. [Projection inputs and calculations](../../results/t0b_current_cap384_draft/cap_summary.gsm8k-v2.json).

### Team approval and freeze, 2026-11-18

[The team approved](https://github.com/VedanthR5/GUIDE/pull/9#issuecomment-6971698800) 384 new draft tokens, the current prompt, `gsm8k-v2` including the percentage convention, ambiguity policy, and limitation on 4959, and all six markers. `configs/base.yaml` now sets 384. The boxed arm is dropped. The released LLaDA rule remains one sensitivity column. The human review is complete, and the settings are frozen for T1. Any subsequent change requires a new dated decisions entry.

The next task is dev first: draft all 500 dev problems, then check the frozen scorer blind on 50 fresh dev drafts before test drafting and refinement. No T1 work was started here.

Validation: `make test` passed 119 tests. `make lint`, `make check-configs`, and `make report-data` passed. Original pilot hashes, the untouched boxed disagreement sheet, the fixed split, `docs/protocol.md`, and `evaluate.py` were checked. Report regeneration updated the generated compute table from the new log row. Accuracy tables remain unchanged because these runs are non-final.
