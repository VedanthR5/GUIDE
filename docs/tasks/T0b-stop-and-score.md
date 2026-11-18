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

Drafts 307 and 6291 end in an equals sign. The S8 edit of 307 ends in competing corrupted numeric lines. In the S8 edit of 519, a complete cost calculation precedes a damaged box. The conservative fallback abstains there, which can still count as a break. A teammate should decide how to treat such endings. See [the original smoke review](../../results/smoke_specref_s8/answer_review.csv).
