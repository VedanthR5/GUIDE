# T5 reader and response handoff

Vedanth confirmed these assignments after distributing the independent packets on November 19, 2026. The packets contain questions and numbered draft text. All five assigned returns were subsequently locked and the pilot and overlap reference adjudicated. Agreement and the frozen reference are stored privately. The procedure below is retained as the intake record, not an instruction to repeat the completed work. Remaining T5 reviews and experiments are tracked in [PR #33](https://github.com/VedanthR5/GUIDE/pull/33).

| Assignment | Reader | Initial set | Additional overlap set |
| --- | --- | --- | --- |
| Primary A | Vedanth Ramanathan | 32 pilot rows | 7 expansion rows |
| Primary B | Shyamak Singh | 32 pilot rows | 8 expansion rows |
| Independent overlap | Shiva Soundappan | 30 overlap rows | The packet spans both cohorts |

Use the [assignment index](../../data/labels/rq6/assignments/README.md) to match each returned CSV with its exact JSONL. The two primary pilot sets are disjoint. The second reader's set has 15 pilot rows and 15 expansion rows, so full overlap agreement requires the two primary expansion returns.

1. Save the five original CSV returns separately in a private intake directory. Keep the checked-in blank copies as distributed. Assign a unique filename to each original return and its locked output.
2. Run the command below separately for each return. Use the actual reviewer, matching packet and returned CSV. Record the original CSV hash outside the response itself. Compare only after all five responses that contribute to overlap are locked.

       python scripts/t5_review.py submit --packet <exact-packet.jsonl> \
         --responses <returned.csv> --reviewer "<actual name>" --out <new-locked.jsonl>

3. Use the four locked primary outputs and Shiva's locked overlap file with the existing agreement command in the assignment index. Preserve all independent responses and record adjudications separately.
4. Release the sealed judge predictions only after the human labels for the comparison are locked. Use the frozen review selection for the separate judge audit. Pass only the reviewed and adjudicated location labels onward to T7.

The independent five-pair confirmation verification for PR #21 is a separate review from these T5 assignments.
