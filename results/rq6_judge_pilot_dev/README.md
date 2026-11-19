# Blinded judge pilot

One fresh GPT-family session receives the frozen instructions and one question with its numbered draft. The runner passes no gold answer, correctness, checker flags, edits, problem ID or human decision to the judge. The preselected cohort, prompt, schema and human review sample are frozen at e1f4504. The runner uses medium reasoning and the CLI default sampling settings. It rejects tool-use events and invalid line IDs. One independent call per draft is accepted and saved. Model revision beyond the serving alias is unavailable.

The originally requested GPT-6.2 Sol alias was rejected by the local CLI account before any prediction. An input-free transport check established that GPT-6.1 Terra could be explicitly selected. The amended model setting was committed before the first accepted prediction.

Run `python scripts/t5_blind_judge.py --private-dir /path/to/private/rq6_blind_judge_pilot`. The private directory holds one scored model response per request for resealing and review. The public receipt hashes the combined files in frozen request order. The independent human readers should complete their assignments before opening any predictions. The prespecified random review sample and the joined independent human decisions are required for judge accuracy and localization claims.
