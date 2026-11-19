# GSM8K first-error review

Open the draft packet assigned to you and copy its response sheet. Use only the question and the numbered draft. Work out the answer independently, then read the draft in order. Save the responses before seeing another reader's work. The study coordinator assigns the second-reader packet to a different person for each overlapping draft.

| Packet | Drafts | Blank response sheet |
|---|---|---|
| Pilot | [Read](pilot.md) | [Copy](pilot_responses.csv) |
| Expansion | [Read](expansion.md) | [Copy](expansion_responses.csv) |
| Supplement | [Read](miss_supplement.md) | [Copy](miss_supplement_responses.csv) |
| Second reader | [Read](second_reader.md) | [Copy](second_reader_responses.csv) |

## Record a decision

Leave the ID and draft hash as supplied. For each row choose one status and give a brief rationale.

| Status | Use when |
|---|---|
| `localized` | A specific numbered line contains the first substantive mistake. |
| `no_error` | The reasoning and the answer to the question are defensible. Record the answer you read in the rationale. The coordinator can check for an extraction mismatch after the responses are locked. |
| `unlocalizable` | The draft is missing an essential step, cuts off or is too ambiguous to identify a first wrong line. Describe what is missing or ambiguous. |

For a localized error, fill in `first_wrong_line_id` and one `error_type`:

- `arithmetic` if the quantities and operation make sense and the computation is wrong.
- `wrong_operation` if the calculation uses the wrong relationship or operation, even when that arithmetic is correct.
- `misread_question` if a line changes a given quantity, fact or constraint.
- `other` for another substantive error, including a standalone incorrect conclusion.

In `dependent_line_ids`, list later lines that repeat or rely on the first error. Enter `NONE` if you checked for dependencies and found none, or `?` if you cannot tell. In `other_error_line_ids`, list later lines with independent mistakes you can support from the printed work. Use spaces between IDs, for example `L006 L009`. Leave all four location and type cells blank for other statuses. Check rounding in context and ignore formatting such as standalone list numbers. When a line expresses a wrong relationship before computing it, use the earlier line. Explain ambiguous cases in the rationale.

One line can contain multiple equations. The line ID identifies the whole displayed line. IDs, text and original draft character offsets are frozen in the JSONL file accompanying each packet. Offsets are zero-based and half-open.

## Submit and compare

Validate each assigned response sheet with the actual reviewer's name. To divide a packet among readers, keep a matching JSONL copy containing exactly the rows assigned to each reader.

```sh
python scripts/t5_review.py submit \
  --packet data/labels/rq6/pilot.jsonl --responses pilot_filled.csv \
  --reviewer "Reviewer name" --out pilot_locked.jsonl

python scripts/t5_review.py agreement \
  --packet data/labels/rq6/second_reader.jsonl \
  --primary pilot_locked.jsonl expansion_locked.jsonl \
  --secondary second_reader_locked.jsonl --out agreement.json
```

Keep the independent responses. Report status agreement across the full overlap and first-line agreement among the cases both people localize. After comparing, adjudicate disagreements with a documented human decision. An `extraction_only` record is assigned at adjudication when the independently read correct answer differs from the frozen scorer's output and the reviewer found no substantive step error. Keep inconclusive cases marked `unlocalizable`.

The intake files have `verification: "human_independent"` and the actual reviewer identity. A resolved gold row for RQ6 and RQ9 uses `verification: "human_adjudicated"` and records the adjudicator and its rationale. Join on `id` and `draft_sha256`. Use `first_wrong_line_id` plus its packet `start` and `end` to recover the exact draft span. Carry the dependency and other-error lists along as separate annotations. `dependencies_reviewed` is true for localized rows with explicit IDs or `NONE`, false for `?` and null when there is no localized error. Use the dependency list only when this decision is true.

## LLM judge setup

The pilot requests are in [judge_pilot_requests.jsonl](judge_pilot_requests.jsonl). Submit each row's `input` as one independent request with the same [judge instructions](judge_prompt.txt). The local `id` and `draft_sha256` are for joining the response. Use a GPT-family judge, which differs from Phi-2 and LLaDA, and record the exact available model identifier, decoding settings, tool access, date and prompt and input hashes. Use one prediction per request. Submit only the printed question and numbered line texts. Use a clean session with no packet assignments, references, scorer/checker outputs, refinement edits or human labels.

Write predictions to a different artifact from human submissions, keyed by ID and draft hash. Validate each against the [response schema](judge_output.schema.json) and that draft's line IDs. Require null location and type for non-localized states. Count malformed or absent responses separately. Keep predictions sealed while the independent first-error review is underway. The coordinator assigned the random 20-case prediction review before any response. A human reviews those predictions after independent responses are locked, and the review judgments remain distinct from the natural-error gold set. Data to join and evaluate comes from the locked records and this preselected review, with counts and denominators reported by cohort.
