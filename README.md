<p align="center"><img src="docs/assets/logo.jpg" alt="Justa logo" width="260"></p>

# Justa

[![CI](https://github.com/justa-engine/justa-format/actions/workflows/ci.yml/badge.svg)](https://github.com/justa-engine/justa-format/actions/workflows/ci.yml)

**Justa is a file format and engine for reasoning that can be withdrawn.** Each
claim records what it rests on. When a premise fails, every conclusion that
depended on it loses its status, including conclusions in other agents' files.

> **Status: early development (0.1.0.dev0).** The format may still change before
> 1.0. See the [roadmap](#roadmap) and the [changelog](CHANGELOG.md).

## Why

Agents usually pass conclusions to each other as prose, so nothing tracks what
depends on what. In the NAQD-Env benchmark, models with 3B to 8B parameters
caught at most 6% of the actions they should have withdrawn after a premise was
withdrawn. Justa takes that bookkeeping away from the model. Agents state their
premises when they make a claim. A small, deterministic engine then works out
what still holds.

Justa is stored as JSON. What it adds over plain JSON is an agreed meaning for
the records: any two programs that read the same file reach the same status for
every claim. The [specification](docs/spec.md) and the
[conformance suite](conformance/) make that testable.

## Example

```
%justa 0.1
agent planner
agent checker

o1  observed "eval script printed accuracy 0.87"           @planner src=atif:run42#7
o2  observed "baseline accuracy is 0.81"                   @planner src=atif:run42#9
a1  assumed  "rows with null labels were dropped"          @planner
c1  derived  "accuracy on clean rows is 0.87"              @planner from=o1,a1 rule=compute
c2  derived  "the model beats the baseline"                @planner from=c1,o2 rule=compare
o3  observed "commit 3f9c fills null labels with the mode" @checker src=git:3f9c
x1  rebuts a1 with=o3                                      @checker
```

```console
$ justa why examples/eval-check.justa c2
c2  OUT  "the model beats the baseline"
└─ needs c1  OUT  "accuracy on clean rows is 0.87"
   └─ needs a1  OUT  "rows with null labels were dropped"
      └─ rebutted by o3  IN  "commit 3f9c fills null labels with the mode"
```

The checker never mentioned `c1` or `c2`, but both fall. If another agent adds
a second, independent justification for `c2`, it returns to IN.

## Install

```bash
pip install git+https://github.com/justa-engine/justa-format   # until the first PyPI release
pip install "justa-format[sign] @ git+https://github.com/justa-engine/justa-format"  # with Ed25519 signatures
```

The distribution is called `justa-format` because the name `justa` is already
taken on PyPI. The import name is `justa_format`. The command-line tool is
called `justa`. You can also run it as `python -m justa_format`. Python 3.10 or
newer is required. The core has no runtime dependencies.

## Command line

```bash
justa validate run.justa                   # references, prev chains, policy warnings
justa status run.justa --policy author-only
justa why run.justa c2                     # why c2 has its status
justa impact run.justa a1                  # what would fall if a1 were withdrawn
justa merge planner.justa checker.justa -o team.justa
justa convert run.justa -o run.jsonl       # .justa <-> canonical JSONL
justa convert trajectory.json --from atif -o run.justa
justa convert run.justa --to prov          # W3C PROV-JSON; --to aif for AIF
```

## Python

```python
import justa_format as justa

led = justa.Ledger()
o1 = led.observe("eval script printed accuracy 0.87", agent="planner", src="atif:run42#7")
a1 = led.assume("rows with null labels were dropped", agent="planner")
c1 = led.derive("accuracy on clean rows is 0.87", premises=[o1, a1], agent="planner")

led.retract(a1, agent="planner", reason="labels were imputed")
led.status(c1)  # Status.OUT
print(led.why(c1))
team = led | other_ledger  # merging is set union
```

LLM agents never write the format themselves. They call JSON tools, and
`justa_format.agents` provides the schemas, an `AgentSession` that checks each
call, and `feedback()` messages such as `c2 no longer holds`. See
[`examples/two_agents.py`](examples/two_agents.py).

## How it works

| Record | Key fields | Meaning |
|---|---|---|
| `statement` | `text` | A sentence, with no author |
| `assert` | `stmt`, `basis` (observed or assumed), `src`, `agent`, `prev` | An agent backs a statement directly |
| `justify` | `concl`, `premises[]`, `rule`, `agent`, `prev` | These premises support this conclusion |
| `challenge` | `target`, `with`, `mode` (rebut or undercut), `agent`, `prev` | A statement counts against a target |
| `retract` | `target`, `reason`, `agent`, `prev` | An agent withdraws its own act |

* **Content addressing.** A record's ID is the SHA-256 of its RFC 8785 canonical
  JSON, computed after Unicode NFC and whitespace normalisation. Premises are
  not part of a statement's ID. Two agents that support the same claim in
  different ways therefore support one statement, and that statement survives
  if either support is lost.
* **Author-only retraction.** An agent may retract only its own acts. To dispute
  someone else's claim, it files a challenge. A reader can choose the looser
  policy `any`, and every output names the policy used.
* **`prev` chains.** Each act points to the same agent's previous act, so a
  deletion in the middle of a chain, or a fork, shows up in `justa validate`.
* **Status** is the well-founded model of the ledger read as a logic program.
  A claim is **IN** when it has a live support whose premises are all IN and no
  undefeated challenge applies to it. It is **UNDECIDED** when it is caught in
  an unresolved conflict, such as mutual rebuttal, and **OUT** otherwise. There
  is always exactly one answer, it is computed in polynomial time, and circular
  support counts as no support.
* **Merging** is set union followed by recomputing status, so order and
  duplicates do not matter.
* `confidence` is stored but never multiplied along a chain, because that
  would assume the premises are independent.

The details are in the [specification](docs/spec.md). The reasons for building
a new format rather than extending an existing tool are in
[design note 0001](docs/design/0001-why-not-an-extension.md).

## Testing and conformance

```bash
pip install -e ".[dev]"
pytest
```

The suite includes Hypothesis property tests:

* Merging is commutative, associative and idempotent.
* Status does not depend on record order.
* Text and JSONL round-trip exactly.
* The indexed engine agrees with the reference algorithm on random rule sets.

[`conformance/`](conformance/) holds language-neutral input files and their
expected statuses. A Justa reader written in any language can test itself
against them.

## Benchmarks

[`benchmarks/gonogo/`](benchmarks/gonogo/) is the go / no-go screening test. It
asks whether a small model can say which facts each conclusion rests on. A
three-agent withdrawal benchmark is planned for v0.4. No results have been
published yet. Results will be published whatever the outcome.

## Related work

| Work | What it covers | What Justa adds |
|---|---|---|
| IETF draft on reasoning artifacts (`draft-das-agent-reasoning-artifact-interchange`) | Typed artifacts, dependency edges, SHA-256 commitments | A single status function and published code |
| MELD | Order-independent claim status across agent memories | Premises behind each claim |
| veritas-tms | Cascading retraction, peer-to-peer sync, signed events | A published format that other tools can implement |
| CHAL | A belief graph whose strengths update through dependencies | Merging several agents' beliefs |
| ATIF | Steps, tool calls and reasoning text | Claims and their dependencies (Justa records can travel inside ATIF `extra` fields) |
| BoardroomAI | Selective propagation through a decision graph | A file format, merging and a conformance suite |

Propagation engines already exist, so the engine alone is not new. As far as
we know, no other project combines an open format, a defined status algorithm,
merging and conformance tests.

## Roadmap

| Release | Scope |
|---|---|
| v0.1 | Model, syntax, engine, `status` and `why` |
| v0.2 | Merge, chains, ATIF import |
| v0.3 | Exporters, conformance suite, docs site |
| v0.4 | Agent adapters, benchmark harness |
| v1.0 | Format frozen |

Parts of later releases are already in this first iteration. The CHANGELOG
lists what exists.

## Getting help

Please ask questions and report bugs in
[GitHub issues](https://github.com/justa-engine/justa-format/issues). The project
is maintained on a best-effort basis. See [CONTRIBUTING.md](CONTRIBUTING.md) for
how to contribute.

## Citing

See [CITATION.cff](CITATION.cff). A JOSS paper is in preparation in
[`paper/`](paper/).

## AI usage

Generative AI was used in developing this project. [AI_USAGE.md](AI_USAGE.md)
records which tools were used, what for, and how their output was reviewed.

## Licence

Apache-2.0. See [LICENSE](LICENSE).
