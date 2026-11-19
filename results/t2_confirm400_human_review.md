# T2 400-draft confirmation — five-case human review

**PR:** [#21](https://github.com/VedanthR5/GUIDE/pull/21)  
**Review date:** 2026-11-19  
**Human reviewer:** Vedanth Ramanathan (explicit user attestation in the GUIDE review conversation)  
**Review status:** Human reviewer personally reviewed and approved all five proposed judgments.  
**Review provenance:** The assistant read the saved edits and drafted the five mathematical assessments; the human reviewer then expressly attested that they personally checked and approved all five. This is an AI-assisted, **non-blinded** human spot-check, not an independent blind annotation or a rerun of all 400 outputs.

The five IDs are the preregistered sample in `results/t2_confirm400_summary.json`. Source edits and recorded extracted answers are in `results/t2_confirm400_fixed_only_dev/per_problem.jsonl` and `results/t2_confirm400_count_entropy_dev/per_problem.jsonl`. Neither result file was changed by this review.

| Problem ID | Initially correct | Fixed-rules edit correct | Count-matched entropy edit correct | Checked numerical result | Human-approved assessment |
| --- | --- | --- | --- | --- | --- |
| `gsm8k-dev-2124` | Yes | Yes | Yes | 15 | $10/week for four weeks yields $40; after spending half ($20) and then a quarter of the remaining $20 ($5), $15 remains. Both edits preserve a valid solution. |
| `gsm8k-dev-2865` | Yes | Yes | Yes | 8 | Five baskets of 25 yield 125 peaches; minus five eaten leaves 120, divided by 15 per box gives eight. Both edits are correct. |
| `gsm8k-dev-5117` | No | No | No | 34 (gold) | Two four-story buildings, with two units on each first floor and five on each of three upper floors: $2\times(2+3\times5)=34$. The initial draft lacks a valid final answer; fixed-rules edit outputs 64 and entropy edit outputs 304. Both remain wrong. |
| `gsm8k-dev-5695` | Yes | Yes | Yes | 60% | In the 4:6 ratio of 100 chips, Lyle has $6/(4+6)\times100=60$ chips, i.e., 60%. Both edits preserve correct reasoning. |
| `gsm8k-dev-7281` | Yes | Yes | Yes | 812 | Sean practices $50\times14=700$ minutes; Indira's share of 1,512 combined minutes is $1512-700=812$. Both edits preserve correct reasoning. |

**Outcome:** All five proposed before/after correctness judgments agree with the frozen recorded labels; no scorer change is recommended based on this sample.

**Scope limitation:** Four selected examples are correct→correct in both arms; one is wrong→wrong in both arms. None tests a case where the arms disagree. This review therefore provides a limited correctness spot-check of sampled examples, **not** direct human confirmation of the differential repair-rate effect or independent statistical recomputation. The two-arm result and paired statistical verification are recorded separately in the PR.

**Human sign-off record:** The user stated, “I have personally reviewed the five proposed PR #21 cases and approve all five judgments.” No independent second annotator or additional reviewer is represented by this record.
