# GUIDE: Graded Uncertainty for Iterative Diffusion Editing

CMU 10-423/623/723 Generative AI, Fall 2026 course project.

A small model (Phi-2) writes an answer, and a diffusion model (LLaDA-8B) rewrites the parts we hide. Speculative Refinement (SpecRef) hides the 60% of tokens Phi-2 was least sure about. That helps on math but breaks correct code. GUIDE studies **which tokens to hide**: masking rules (TopK, Thresh, Graded, Soft, Random) and ways to find mistakes (entropy, an arithmetic checker, a learned router, an LLM judge), all compared at the same masked share and measured by how many wrong answers get fixed and how many right answers get broken.

- Plan: [`docs/proposal/submitted.md`](docs/proposal/submitted.md) · Feedback: [`docs/proposal/feedback.md`](docs/proposal/feedback.md)
- Rules: [`docs/protocol.md`](docs/protocol.md) · Terms: [`docs/glossary.md`](docs/glossary.md) · Decisions: [`docs/decisions.md`](docs/decisions.md)
- What's left: [`docs/research_questions.md`](docs/research_questions.md) and [`docs/tasks/`](docs/tasks/)
- Course: [`docs/course/project-handout.md`](docs/course/project-handout.md), [`rubrics/`](rubrics/)

## Quickstart

```bash
pip install -e ".[dev]" && make test                 # CPU tests

# Colab (GPU runtime)
pip install -e ".[gpu]"
python scripts/run.py --config configs/smoke_draft.yaml  --platform colab --gpu T4
python scripts/run.py --config configs/smoke_refine.yaml --platform colab --gpu T4

# Modal
pip install modal && modal setup
modal secret create huggingface HF_TOKEN=<your token>
modal run modal_app.py --config configs/smoke_draft.yaml
```

## Layout

```
configs/             one YAML per experiment, merged over base.yaml
data/splits/         fixed GSM8K train/dev split (committed)
docs/                protocol, glossary, decisions, RQ map, task cards, AI-use and compute logs, course notes
reports/midway/      midway report, synced two ways with Overleaf (see reports/README.md)
rubrics/             course rubric workbook + one Markdown file per deliverable
scripts/             run.py (GPU stages), overleaf_sync.sh, check_configs.py
modal_app.py         run a stage on Modal
src/guide/           data, drafting, alignment, masking, LLaDA refine, checker, metrics, pipeline
tests/               CPU tests (checker, masks, metrics, alignment, protocol guards)
```

## Overleaf

`reports/midway/` mirrors the Overleaf project for the midway report. Edit in either place. See [`reports/README.md`](reports/README.md).
