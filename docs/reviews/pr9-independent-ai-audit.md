# GUIDE PR #9: Independent AI second-pass audit

**Reviewer:** GPT-6 (ChatGPT), 2026-11-18. **Basis:** all 67 gold-free dispute rows in PR #9's two `review_disagreements.csv` artifacts. These source CSVs show the existing parser predictions and earlier GPT-6.2 reviewer results; this is an **independent case-by-case assessment but not a blinded human review**. GSM8K gold answers were not used to choose an extracted answer. Do **not** treat this file as human sign-off or fill `human_confirm` on its basis.

## Decision

**Request changes before freezing T1 evaluation.** The last-number fallback still picks irrelevant numeric literals even in otherwise complete answers. The explicit-answer regex can match the numbered introductory `Answer: 1.` before a solution rather than the actual concluding number. Contradictory final claims are silently assigned precedence, and `\\boxed{60\\%}` is missed despite visibly asserting 60 percent. With published blind-review agreement of 79% (current) and 54% (boxed), the pilot A0/A/F/B cannot yet be treated as validated.

The current prompt is the better development candidate (18% of drafts at token cap versus 54% boxed), but a 50-example pilot is not a final accuracy estimate. Keep 256 tokens for the first documented replication baseline if desired, and measure any 384-token alternative on dev with a separately versioned cache. Publish invalid/abstain rates. Preserve a **reference-compatible, last-number** metric for baseline comparability while using an independently specified **strict primary** extraction rule that returns `None` when the requested final answer is unsupported or contradictory.

## Adjudication policy

`answer N` means the output asserted N as the requested quantity, irrespective of whether its reasoning is mathematically correct. `none` means the text answered another task or gave no answer; `incomplete` means a necessary requested result was never reached; `ambiguous` means competing numeric conclusions. Numbers at an answer marker can be accepted as an asserted answer despite subsequent output drift, but should be flagged as low-quality generations. The following tables cover **all** reported disagreements, not all 200 generated outputs.

### Current prompt (21 disagreements)

| ID (gsm8k-dev-) | Kind | This review | Reason |
|---|---|---|---|
| 522 | draft | none | Only unrelated student-class facts |
| 522 | edit | none | Isolated 3 precedes unrelated student problem; no owl answer |
| 883 | draft | ambiguous | States 125 then contradicts it with 122 |
| 883 | edit | incomplete | 74 bolts and 39 nuts, without total |
| 1324 | draft | incomplete | Stops before total lunch cost |
| 1969 | draft | none | Explicitly says no solution |
| 1969 | edit | none | Explicitly says no solution |
| 2057 | draft | answer 10 | Explicit 10 rocks, despite incorrect reasoning |
| 2384 | draft | answer 7 | Explicit 7 pfennigs before new exercise |
| 3193 | draft | answer 55 | Concludes 55 minutes; trailing 5 is a modifier |
| 3193 | edit | answer 55 | Concludes 55 minutes; trailing 5 is a modifier |
| 3835 | draft | incomplete | Cuts off mid-word after 512 |
| 4210 | draft | answer 64.32 | Final cost 64.32; Answer: 1 is step numbering |
| 4562 | edit | answer 2 | Standalone leading 2 asserted; subsequent units corrupted |
| 4573 | draft | incomplete | No final class total |
| 4648 | draft | answer 912 | Explicit savings 912 before Exercise 2 |
| 4959 | draft | incomplete | 21 and 10 separately; requested combined total absent |
| 5121 | draft | incomplete | Stops before final subtraction |
| 5613 | draft | answer 4000 | Concludes 4000 pictures before follow-up text |
| 6171 | draft | answer 25 | Concludes $25; later 5 and 10 are modifiers |
| 6175 | draft | incomplete | Stops at average-calculation setup |

### Boxed prompt (46 disagreements)

| ID (gsm8k-dev-) | Kind | This review | Reason |
|---|---|---|---|
| 62 | draft | ambiguous | Contradicts 5 liters per can with no oil |
| 82 | draft | none | Only repeats base pay |
| 82 | edit | answer 600 | Explicit income 600, even if numerically wrong |
| 128 | draft | none | Unrelated classroom facilities, no hotel rooms |
| 128 | edit | incomplete | Repeats setup without final number |
| 167 | draft | none | Unrelated class-ratio solution |
| 167 | edit | answer 9600 | Initial answer marker asserts 9600; later text unrelated |
| 224 | draft | answer 255 | Explicit fifth-scroll age 255 |
| 287 | draft | none | Unrelated laptop discount problem |
| 287 | edit | answer 18 | Explicit remaining tuition 18 |
| 522 | draft | none | Repeated unrelated student numbers |
| 522 | edit | none | Unrelated class reasoning |
| 883 | draft | answer 115 | Explicit total 115 before repetition |
| 883 | edit | incomplete | Uncombined and mismatched bolt/nut calculations |
| 1324 | draft | none | Unrelated class ratio |
| 1324 | edit | none | Entire edit answers another class question |
| 1969 | draft | none | Claims Stacy started with 43, not Steve |
| 2057 | draft | incomplete | Starts Jack's solution, stops before conclusion |
| 2057 | edit | none | Boxed 6 answers unrelated balls problem |
| 2101 | draft | answer 5 | Explicit five pizzas before another exercise |
| 2101 | edit | answer 5 | Concludes five pizzas |
| 2209 | draft | none | Unrelated repeated fractions |
| 2384 | draft | answer 7 | Concludes seven pfennigs before boilerplate |
| 3193 | draft | none | Unrelated repeated fractions |
| 3818 | draft | none | Discusses apples, not balloons |
| 4120 | draft | none | Only repeated unrelated class facts |
| 4120 | edit | none | Different student-class question |
| 4207 | draft | none | Repeated fractions, no allowance result |
| 4212 | draft | ambiguous | Contradictory asserted totals 800, 2400, 7200 |
| 4224 | draft | none | Unrelated book progression |
| 4420 | draft | none | Unrelated pencil-list repetition |
| 4485 | draft | none | Unrelated slope equation |
| 4485 | edit | none | Unrelated geometry multiple-choice answer |
| 4648 | draft | answer 896 | Explicit $896 savings |
| 4887 | draft | answer 54 | Explicit 54 stickers kept |
| 4959 | draft | incomplete | Stops before requested combined total |
| 5047 | draft | incomplete | Stops mid-calculation of total messages |
| 5695 | draft | incomplete | No Lyle percentage |
| 5695 | edit | answer 60 | Explicit boxed 60 percent, unsupported by regex |
| 5706 | draft | none | Unrelated colored balls |
| 5706 | edit | none | Initial 40 followed by unrelated balls explanation; no stickers answer |
| 6285 | draft | answer 20 | Concludes 20 goldfish before unrelated section |
| 6297 | draft | incomplete | Stops before final weight loss |
| 6297 | edit | ambiguous | Initial answer marker 28 contradicts later #### 20 and final answer 20 |
| 6769 | draft | incomplete | Two fish counts 30 and 57, no combined total |
| 6769 | edit | incomplete | Two fish counts 30 and 57, no combined total |

## Particularly important independent judgments

- **Current 522 edit:** The earlier blind reviewer chose 3 from an isolated `<|imagine_end|>3`, but the rest solves an unrelated student problem. No supported owl answer.
- **Boxed 5706 edit:** The earlier blind reviewer chose 40 from an isolated opening number; the actual generated explanation concerns unrelated colored balls. No supported answer to the sticker question.
- **Boxed 6297 edit:** The earlier blind reviewer chose opening 28, but the output also contains `#### 20` and `The answer is: 20`. Treat as ambiguous; neither precedent nor gold should settle this contradiction.
- **Current 4210 draft:** `Answer: 1.` starts a numbered solution; final conclusion is $64.32. Regex needs a regression.
- **Current 3193 draft and edit:** Both explicitly conclude 55 minutes, with 5 appearing later as the number of smoothies. Last-number fallback is wrong.
- **Boxed 5695 edit:** `\\boxed{60\\%}` should be recognized as 60 percent; score normalization must preserve the percent-versus-fraction convention.

## Next validation steps

1. Add real-text regression tests for IDs 4210, 3193, 6171, 5613, 5695, 6297, and the irrelevant-task cases.
2. Correct the parser or explicitly document a strict no-answer policy. Independently evaluate the original reference-compatible parser; keep both metrics labeled distinctly.
3. Rescore preserved drafts and all per-seed edits with a versioned scorer; don't overwrite the original raw outputs. Recompute A0/A/F/B, including differences from the saved pilot metrics.
4. Run a fresh development audit with two independently configured reviewers, blind to both gold and parser predictions; a *person* may inspect a small stratified subset if claiming human verification in the rubric.
5. Do not use the test split to tune these rules. Leave pilot configs `final: false`. The present case review is AI use and belongs in `docs/ai_use_log.md` if reused.
