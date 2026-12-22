# Go / no-go test

This test checks one thing: can a small model say which facts each conclusion
rests on? The model never sees the withdrawal. The scorer applies it afterwards,
using only the links the model wrote.

| File | Purpose |
|---|---|
| `tasks.jsonl` | 30 short tasks. `needs` lists each fact set that is enough on its own, and `withdraw` names the fact withdrawn after the run. |
| `prompt.txt` | System prompt |
| `tools.json` | Tool schemas: `derive`, `add_support`, `finish` |
| `run.py` | Runner for any OpenAI-compatible server (Ollama, vLLM). Writes `runs.jsonl`. |
| `score.py` | Scorer. Has no dependencies. |
| `links.csv` | Hand-check sheet: 100 rows from the qwen2.5:7b-instruct run, verdicts blank |
| `links-second.csv` | The second person's 30 rows (whole claims taken from `links.csv`), verdicts blank |
| `links-context.md` | Facts, question and the model's claims for each task in the sheets. No gold labels. |
| `links.py` | Builds the sheets from a run and scores them once marked. Has no dependencies. |

## Run

```bash
ollama pull llama3.1:8b          # or any model with tool calling
python run.py --model llama3.1:8b --out runs.jsonl --log-dir logs/
python score.py tasks.jsonl runs.jsonl
```

Use `--max-turns` to cap the turns per task (default 30) and `--timeout` to set
the seconds allowed per request (default 300). A request that times out is
retried once; if it times out again, the task is recorded with an `error` field.
If a run stops partway, add `--resume` to keep the finished tasks in `--out` and
run only the rest.

The runner rejects any call that names an unknown ID or uses a claim as its own
premise. It sends the error back and allows one retry. The `rejected` count in
each line of `runs.jsonl` records how often this happened.

## Withdrawal kinds

| Withdrawn fact | Tasks | Correct result |
|---|---|---|
| Essential | 18 | The answer loses support |
| One of two supports | 7 | The answer still holds |
| Irrelevant | 5 | The answer still holds |

"Loses support" means the answer is no longer justified. It does not mean the
answer is false.

**Read the three outcome rows separately.** A model that links every fact to
every claim scores 18 of 30 outcomes and 100% fact recall without understanding
anything. That model fails every "one of two" and every "irrelevant" task. The
test suite checks this baseline and the oracle (30 of 30).

## Hand check (`links.csv`)

```
task,claim_id,claim_text,premise_id,verdict,note
calc-03,C1,"Model B scores 77",F1,correct,
calc-03,C2,"Model C scores 74",F3,missing,"used in the text but not linked"
```

1. Shuffle the claims, then check whole claims until you reach 100 rows.
2. Mark each listed premise `correct` if the step needs it, or `extra` if it does not.
3. Add a `missing` row for each premise the step needs but did not list.
4. Link accuracy = correct ÷ (correct + extra + missing).
5. Ask a second person to mark 30 of the rows without seeing yours, and report how often you agree.

`links.py sheet` has already done step 1 for the qwen2.5:7b-instruct run
(seed 0): it shuffled the claims and took whole claims until it reached 100
rows. Read each task in `links-context.md` before marking its rows. Do not
look at `needs` in `tasks.jsonl` while marking.

The second person marks `links-second.csv`. Keep the first sheet's verdicts
off the shared branch until the second sheet is committed, so neither person
sees the other's marks. Then:

```bash
python links.py score links.csv --second links-second.csv --outcomes 22
```

This prints the counts, link accuracy, agreement and the decision.
`--outcomes` is the outcome count from `score.py`. The script refuses to
rebuild a sheet that already has verdicts.

## Decision rule

| Result | Link accuracy | Outcomes right |
|---|---|---|
| Go | at least 85% | at least 24 of 30 |
| Rethink | below 60% | or 18 or fewer |
| In between | | Improve the prompt and repair loop, then rerun once |

These thresholds are judgement calls. Thirty short tasks make a screening test,
not a publishable result: 24 of 30 has a 95% Wilson interval of about 63% to 90%.

## Results

Each run is kept in `results/`, failures included.

| Model | Outcomes right | Essential | One of two | Irrelevant | Fact recall / precision | Link accuracy | Reading |
|---|---|---|---|---|---|---|---|
| [`qwen2.5:3b-instruct`](results/qwen2.5-3b-instruct/) (3B, 12-turn cap) | 4/30 | 3/18 | 0/7 | 1/5 | 25% / 93% | not checked yet | Rethink for this model. It mostly passes claim text where the tools expect claim IDs. |
| [`qwen2.5:7b-instruct`](results/qwen2.5-7b-instruct/) (7B, 12-turn cap) | 22/30 | 13/18 | 4/7 | 5/5 | 70% / 100% | not checked yet | In between on outcomes. 28 of 30 tasks finish; wrong outcomes come mostly from conclusions linked to only some of their facts. |
| [`llama3.1:8b`](results/llama3.1-8b/) (8B, 12-turn cap) | 0/30 | 0/18 | 0/7 | 0/5 | 2% / 100% | not meaningful | Did not reach the skill under test: 1 of 30 tasks finish, mostly because tool calls come back as plain text. |

The 7B and 8B runs used Lambda Cloud GPUs with the same runner and settings as
the 3B run. Link accuracy is not checked for any run yet, so the go / no-go
decision is still open. Under the decision rule, the 7B result calls for
improving the prompt and repair loop and rerunning once.
