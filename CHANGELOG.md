# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[semantic versioning](https://semver.org/). Until 1.0, the file format may
change between minor versions.

## [Unreleased]

First public iteration.

### Added

- `justa_format.model`: the five record types, Unicode and whitespace
  normalisation, RFC 8785 canonical JSON, and SHA-256 content IDs.
- `justa_format.engine`: well-founded status with an indexed worklist, `why`
  explanation trees, `impact` analysis, and the `author-only` and `any`
  retraction policies.
- `justa_format.ledger`: append, merge (set union), labels, automatic `prev`
  chains, canonical JSONL, and optional Ed25519 signatures.
- `justa_format.syntax`: `.justa` text parser and writer that round-trip
  losslessly with JSONL.
- `justa_format.validate`: reference, chain (gap, fork, wrong agent) and policy
  checks.
- `justa_format.convert`: ATIF import (observations and embedded records), plus
  PROV-JSON and AIF export.
- `justa_format.agents`: tool schemas, `AgentSession` with rejection counting,
  and status-change feedback.
- `justa_format.bench`: go / no-go scoring with an engine cross-check, and
  withdrawal metrics.
- `justa` command-line tool: `validate`, `status`, `why`, `impact`, `merge`,
  `convert`.
- Format specification (`docs/spec.md`) and design note 0001.
- Conformance suite with 14 cases.
- Go / no-go kit: 30 tasks, prompt, tool schemas, scorer, hand-check sheet, and
  a runner for any OpenAI-compatible server.
- Go / no-go runner options: `--resume`, and one retry when a request times out.
- First go / no-go result: `qwen2.5:3b-instruct` with a 12-turn cap got 4 of 30
  outcomes right. Transcripts are in
  `benchmarks/gonogo/results/qwen2.5-3b-instruct/`. Link accuracy is not checked
  yet, and the planned 8B model has not been run.
- Go / no-go runs on `qwen2.5:7b-instruct` (22 of 30 outcomes right, In between)
  and `llama3.1:8b` (0 of 30; it rarely calls the tools), with transcripts in
  `benchmarks/gonogo/results/`. Link accuracy is not checked yet.
- Tests: unit tests, Hypothesis property tests (merge laws, order independence,
  round trips), and a cross-check against the reference algorithm.

### Not yet done

- OpenTelemetry import.
- The three-agent withdrawal benchmark.
- Cross-check against an answer-set solver.
- Docs site.
- No go / no-go results yet.
