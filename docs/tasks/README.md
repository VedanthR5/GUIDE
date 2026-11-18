# Task cards

One card per experiment. An agent or person picks the next `todo` card whose dependencies are `done`, sets it to `in progress` in a PR, runs the command, checks every acceptance check, and opens a PR with the outputs and a filled-in AI-use box.

Card template:

```
# <ID> <title>
RQ: <RQ ids>          Status: todo | in progress | done
Depends on: <card ids>
Command: <exact command>
Outputs: <files under cache/ or results/>
Acceptance checks: <list>
Compute estimate: <GPU type, hours>
Feeds: <paper table/figure>
```

| Stage | Cards | Answers | Midway? |
|---|---|---|---|
| 0 Plumbing | T0-smoke | everything | yes |
| 1 Baselines | T1-baselines | RQ1 | **yes (required baseline results)** |
| 2 Masking rules | T2-masking | RQ2, RQ3, RQ7 | dev pilot + RQ3 decomposition if time |
| 3 Code | T3-code (to write) | RQ4 | no |
| 4 Selection | T4-selection (to write) | RQ5 | no |
| 5 Finding mistakes | T5-finding | RQ6 | checker coverage number |
| 6 Masking by score source | T6-score-masking (to write) | RQ10 | no |
| 7 Finding vs fixing | T7-finding-fixing (to write) | RQ9 | no |
| 8 Latent editor | T8-latent-editor (to write) | RQ8 | no |
| 9 Reports | T9-midway-report | all | **yes** |
