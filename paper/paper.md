---
title: 'Justa: a file format and engine for reasoning that can be withdrawn'
tags:
  - Python
  - LLM agents
  - truth maintenance
  - argumentation
  - provenance
  - well-founded semantics
authors:
  - name: TODO Author Name  # add orcid before submission
    affiliation: 1
affiliations:
  - name: TODO Affiliation
    index: 1
date: 21 December 2026
bibliography: paper.bib
---

<!-- DRAFT. Results sections are placeholders until the go / no-go test and the benchmark have run. -->

# Summary

Justa is a file format and engine for reasoning that can be withdrawn. Each
claim records what it rests on. When a premise fails, every conclusion that
depended on it loses its status, including conclusions in other agents' files.
Records are immutable and content-addressed. A ledger is a set of records, so
merging the records of several agents is set union. Status is computed by the
well-founded semantics of logic programming [@vangelder1991], which gives every
claim exactly one status (IN, OUT or UNDECIDED) in polynomial time.

# Statement of need

Multi-agent systems built on large language models pass conclusions between
agents as prose, so nothing records what depends on what. When a premise turns
out to be false, the agents must notice by themselves which of their earlier
conclusions and actions depended on it. They usually do not. In the NAQD-Env
benchmark, three models with 3B to 8B parameters caught at most 6% of the
actions they should have withdrawn [@naqdenv].

Justa moves this bookkeeping out of the model. Agents state their premises
through JSON tool calls when they make a claim. A small, deterministic engine
then decides what still holds and why. The target users are researchers who
build or evaluate multi-agent pipelines and need to audit or test belief
revision across agents.

# State of the field

Dependency tracking with retraction goes back to truth maintenance systems
[@doyle1979]. Recent agent-oriented work covers parts of the problem:

* An IETF draft defines typed reasoning artifacts with dependency edges and
  SHA-256 commitments, but no single status function and no published code
  [@ietfdraft].
* MELD computes order-independent claim status across agent memories, without
  the premises behind each claim [@meld].
* veritas-tms implements cascading retraction with signed events, but its
  format is not published for other implementations [@veritastms].
* CHAL maintains a belief graph whose strengths update through dependencies,
  without merging several agents [@chal].
* ATIF records agent trajectories (steps, tool calls, reasoning), not claims
  and their dependencies [@atif].
* BoardroomAI propagates changes selectively through a decision graph, and
  shows that link quality, not propagation, limits accuracy [@boardroomai].

Propagation engines therefore already exist, and the engine alone is not new.
Justa's contribution is the combination of four things: an open format with
content-addressed records, a single defined status algorithm, order-independent
merging, and a language-neutral conformance suite.

# Software design

* **Records.** There are five record types: `statement`, `assert`, `justify`,
  `challenge` and `retract`. IDs are SHA-256 hashes of RFC 8785 canonical JSON
  [@rfc8785]. Premises are deliberately not part of a statement's ID, so a
  claim supported in two ways by two agents is one statement, and it survives
  the loss of either support.
* **Retraction.** By default, agents may retract only their own acts. To
  dispute another agent's claim, they file a rebuttal or an undercut. Each act
  points to the same agent's previous act, so deletions and forks in a chain
  can be detected.
* **Semantics.** Live assertions and justifications become rules of a normal
  logic program. A challenge contributes a negated condition. The engine
  computes the alternating fixpoint with an indexed worklist. It does no I/O
  and never calls a model, so other implementations can match it exactly.
* **Interfaces.** The package provides a Python API, a `justa` command-line
  tool (`status`, `why`, `impact`, `merge`, `validate`, `convert`), tool schemas
  for LLM agents, an ATIF importer, and PROV-JSON and AIF exporters.
* **Verification.** Property-based tests check that merging is commutative,
  associative and idempotent, that status ignores record order, and that the
  text and JSONL forms round-trip. A further property test checks the indexed
  engine against the reference algorithm. A conformance suite of input files
  with expected statuses allows implementations in other languages.

# Research impact statement

TODO after the experiments: report the go / no-go screening result and the
three-agent withdrawal benchmark. The benchmark has four conditions: prose,
JSON links with model propagation, Justa, and hand-written links. Report the
results whether or not they are favourable.

# AI usage disclosure

Generative AI tools were used to draft the project plan and the first iteration
of the code, tests and documentation. `AI_USAGE.md` in the repository lists the
tools, versions and scope. TODO: state the human review that was carried out
before submission.

# Acknowledgements

TODO.

# References
