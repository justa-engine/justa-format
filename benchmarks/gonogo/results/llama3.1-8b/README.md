# llama3.1:8b

The go / no-go test on the 8B model the plan names. It got **0 of 30** outcomes
right, but it did not get as far as the skill the test measures: it finished 1
task of 30, mostly because it wrote its tool calls as plain text instead of
calling the tools. This run says the model and Ollama's tool-call handling do
not work together with this runner. It does not say whether the model can link
premises.

## Setup

| Item | Value |
|---|---|
| Model | `llama3.1:8b` through Ollama 0.32.0 |
| Settings | temperature 0, seed 0, `--max-turns 12`, `--timeout 300` (the same as the 3B run) |
| Hardware | Lambda Cloud `gpu_2x_a6000`, Ubuntu, Python 3.10.12; Ollama ran the model on one A6000 (48 GB) |
| Wall time | 227 s for the 30 tasks |
| Date | 2026-12-21 |

```bash
python run.py --model llama3.1:8b --max-turns 12 \
  --out results/llama3.1-8b/runs.jsonl \
  --log-dir results/llama3.1-8b/logs
python score.py tasks.jsonl results/llama3.1-8b/runs.jsonl
```

`run.py`, `prompt.txt`, `tools.json` and `tasks.jsonl` are unchanged from commit
`2076a58`. No request timed out.

## Score (`score.txt`)

```
essential    0/18
irrelevant   0/5
one of two   0/7
outcomes     0/30
answers      1/30
fact recall  2%
fact precision 100%
```

How the 30 tasks ended:

| Ending | Tasks |
|---|---|
| The model stopped calling tools (replied in text after the runner's one nudge) | 19 |
| Two rejected calls in a row | 9 |
| Turn cap (12) | 1 |
| `finish` with a valid claim ID (`calc-09`) | 1 |

48 tool calls were rejected, and 45 replies contained no tool call.

## Failure modes

From the transcripts in `logs/`.

1. **Tool calls written as text.** The main cause. The model often answers in
   prose ("The answer is yes.") or writes a call into the message text, for
   example `{"name": "finish", "parameters": {"conclusion":"yes"}}`, which the
   server does not return as a tool call. The runner nudges once ("Use the
   tools") and then ends the task.
2. **Malformed premises.** Premises passed as something other than a non-empty
   list of IDs (17 rejections).
3. **Missing arguments.** Most often `finish` without `claim` (15 rejections),
   and `derive` without `text` (2).

All three are about calling the tools, not about knowing which facts a
conclusion rests on. A runner that parses a tool call written as text, or
serving the model with a different tool-call template, may change this result.
That is a change to the harness, so it should be reported as a separate run.

## Not done yet

- **Hand check of links.** Not meaningful for this run: only one task produced
  links.
