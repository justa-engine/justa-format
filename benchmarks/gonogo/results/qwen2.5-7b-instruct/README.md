# qwen2.5:7b-instruct

The go / no-go test on a 7B model from the same family as the
[3B run](../qwen2.5-3b-instruct/). On the outcomes criterion, the decision rule
puts this run **In between**: 22 of 30 is above the Rethink line (18) and below
the Go line (24). Link accuracy is not checked yet, so this is not the go /
no-go decision.

## Setup

| Item | Value |
|---|---|
| Model | `qwen2.5:7b-instruct` through Ollama 0.32.0 |
| Settings | temperature 0, seed 0, `--max-turns 12`, `--timeout 300` (the same as the 3B run) |
| Hardware | Lambda Cloud `gpu_2x_a6000`, Ubuntu, Python 3.10.12; Ollama ran the model on one A6000 (48 GB) |
| Wall time | 118 s for the 30 tasks |
| Date | 2026-12-21 |

```bash
python run.py --model qwen2.5:7b-instruct --max-turns 12 \
  --out results/qwen2.5-7b-instruct/runs.jsonl \
  --log-dir results/qwen2.5-7b-instruct/logs
python score.py tasks.jsonl results/qwen2.5-7b-instruct/runs.jsonl
```

`run.py`, `prompt.txt`, `tools.json` and `tasks.jsonl` are unchanged from commit
`2076a58`. No request timed out, so `--resume` was not needed.

## Score (`score.txt`)

```
essential    13/18
irrelevant   5/5
one of two   4/7
outcomes     22/30
answers      24/30
fact recall  70%
fact precision 100%
```

- **28 of 30 tasks reached `finish` with a valid claim ID**, using 2.2 model
  turns per task on average. The other two (`calc-03`, `evid-08`) ended after two
  rejected calls in a row.
- **10 tool calls were rejected in total**, against 87 for the 3B model.
- **Every fact the model linked was a right one** (100% precision). Recall is 70%:
  the model often linked a conclusion to some, but not all, of the facts it
  needed.
- **Irrelevant facts: 5/5.** The model does not link everything to everything,
  which is the cheat that scores 18 of 30.
- **Answers: 24/30.** Wrong answers: `calc-01`, `calc-03`, `calc-04`, `calc-06`,
  `evid-06`, `evid-08`.

22 of 30 has a 95% Wilson interval of about 56% to 86%.

## Failure modes

From the transcripts in `logs/`.

1. **Text where an ID is expected.** The same failure as the 3B model, but much
   rarer. `calc-03` passed the claim's text (`'Model C scores 72.'`) to `finish`
   six times instead of its ID, and the task ended.
2. **Missing premises.** `evid-08` called a tool without `premises`, then named a
   claim that did not exist, and the task ended.
3. **Incomplete links.** The main reason outcomes are wrong even when the task
   finishes: a conclusion is linked to some of its facts but not all, so
   withdrawing a missing fact does not take the answer down (essential 13/18,
   one of two 4/7).

Failure 1 is about the shape of the tools. Failure 3 is about the skill the test
measures. Under the decision rule ("In between"), the next step is to improve
the prompt and repair loop and rerun once.

## Not done yet

- **Hand check of links.** `links.csv` has no rows yet, so link accuracy is
  unknown.
