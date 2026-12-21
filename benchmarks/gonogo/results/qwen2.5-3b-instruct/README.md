# qwen2.5:3b-instruct

A first run of the go / no-go test on a small local model. On the outcomes
criterion alone, the decision rule puts this run in **Rethink**. This model is
smaller than the one the plan names, and link accuracy is not checked yet, so
this run is not the go / no-go decision for the format.

## Setup

| Item | Value |
|---|---|
| Model | `qwen2.5:3b-instruct` (3.1B parameters, Q4_K_M) through Ollama 0.32.0 |
| Settings | temperature 0, seed 0, `--max-turns 12`, `--timeout 300` |
| Hardware | One laptop, Windows 11 |
| Wall time | 5,907 s in total (about 98 minutes) |
| Date | 2026-12-21 |

```bash
python run.py --model qwen2.5:3b-instruct --max-turns 12 \
  --out results/qwen2.5-3b-instruct/runs.jsonl \
  --log-dir results/qwen2.5-3b-instruct/logs
python score.py tasks.jsonl results/qwen2.5-3b-instruct/runs.jsonl
```

There are two differences from the plan:

- **Model size.** The plan names an 8B model (`llama3.1:8b`). This model has 3B
  parameters.
- **Turn cap.** The cap is 12 turns, not the default 30. An earlier attempt with
  the default cap took about 10 minutes per task, and none of its first 3 tasks
  finished. That attempt was stopped and is not reported here.

After 26 tasks a request timed out and the run stopped. It was finished with
`--resume`. Task `evid-07` then timed out twice, at 300 s each, so it is recorded
with an `error` field and no answer. Its transcript is empty.

## Score (`score.txt`)

```
essential    3/18
irrelevant   1/5
one of two   0/7
outcomes     4/30
answers      5/30
fact recall  25%
fact precision 93%
```

- **8 of 30 tasks reached `finish` with a valid claim ID.** In the other 22, the
  model either stopped after two rejected calls in a row, ran out of turns, or
  timed out (`evid-07`).
- **87 tool calls were rejected in total.**
- **High precision, low recall.** The facts the model did link were mostly the
  right ones (93% precision). It linked only a quarter of the facts it needed
  (25% recall), mainly because most tasks ended early.

## Failure modes

These come from the transcripts in `logs/`.

1. **Text where an ID is expected.** This is the main cause. The model passes a
   claim's text to `finish`, `add_support` and `derive`, often the question
   itself, where those tools expect the ID that `derive` returned (`C1`, `C2`, …).
   The runner rejects these calls as "unknown claim" (73 of the 87 rejection
   messages).
2. **Malformed premises.** The model passes premises as a string or an empty
   list instead of a list of IDs (8 rejections).
3. **Missing arguments** (5 rejections).
4. **Loops.** Some tasks derive the same claim again and again until they run
   out of turns. For example, `rule-04` created 31 claims and `rule-02` created
   23.

Failure 1 is about how the tools are shaped, not about knowing which facts a
conclusion rests on. A larger model, or a runner that maps exact claim text back
to its ID, may remove most of it. Under the decision rule ("In between"), that
kind of change is the prompt and repair-loop work to try before a rerun. This
result does not yet show that the format fails.

## Not done yet

- **Hand check of links.** `links.csv` has no rows yet, so link accuracy is
  unknown.
- **The planned 8B model.** It has not been run.
