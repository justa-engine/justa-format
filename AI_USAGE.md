# AI usage log

JOSS requires all use of generative AI to be disclosed. This file is the
running record that the paper's "AI usage disclosure" section is built from. Add
an entry for every session in which AI tools produced code, text or data that
entered the repository.

| Date | Tool and version | Where used | Nature and scope | Human review |
|---|---|---|---|---|
| 2026-12-16 | Chat assistant (Research mode off, ordinary web searches) | Project plan (not in repository) | Drafted the design plan, related-work survey and go / no-go task set. The task answers were then hand-checked. | Plan read and edited by the author. All 30 task answers checked by hand. |
| 2026-12-21 | Claude Code (Claude Opus 5.5) | Whole initial repository: `src/`, `tests/`, `conformance/`, `benchmarks/gonogo/run.py`, docs, `paper/` | Generated the first-iteration implementation from the design plan. The go / no-go tasks, prompt, tool schemas and `score.py` were copied from the plan. | Pending: the author must review every file before the v0.1 release, and record the date here. |
| 2026-12-21 | Claude Code (Claude Opus 5.5) | `benchmarks/gonogo/results/qwen2.5-7b-instruct/`, `benchmarks/gonogo/results/llama3.1-8b/`, `benchmarks/gonogo/README.md`, `CHANGELOG.md` | Ran the unchanged go / no-go runner on a Lambda Cloud GPU for both models, summarised the transcripts, and drafted the two result READMEs. The scores in `score.txt` come from `score.py`, not from the model. | Pending: Shreeya Dasa Lakshminath to read both READMEs against the transcripts. |
| 2026-12-22 | Claude Code (Claude Opus 5.5) | `benchmarks/gonogo/links.py`, `links.csv`, `links-second.csv`, `links-context.md`, `benchmarks/gonogo/README.md`, `tests/test_gonogo.py` | Wrote the script that builds and scores the hand-check sheets, and generated the blank sheets from the qwen2.5:7b-instruct run. Every verdict is left blank: the hand check itself is done by people. | Pending: Shreeya Dasa Lakshminath to review the script and sheets. |

## Review checklist (to complete before release)

- [ ] Read every module in `src/justa_format/` and confirm the design matches `docs/spec.md`.
- [ ] Check the conformance cases by hand against the semantics.
- [ ] Re-run the test suite and CI.
- [ ] Check every reference in `paper/paper.bib` against the source.
