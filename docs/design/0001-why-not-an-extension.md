# 0001: Why Justa is a new format rather than an extension of an existing tool

* Status: accepted (first draft)
* Date: 2026-12-21

## Context

Several existing projects already propagate changes through dependency graphs.
Before building anything, we must explain why Justa is not a plugin or an
extension of one of them. The two closest are BoardroomAI and veritas-tms.

## BoardroomAI

BoardroomAI propagates changes selectively through a decision graph, and it
handles claims that have several independent supports. As far as we have read,
it does this nearly perfectly when the dependency links are complete. Remove 10%
of the links, though, and it finds the exact affected set only about 60% of the
time.

*Caveat: so far we have read a machine-written review page about BoardroomAI,
not the paper itself. We must read the paper before writing the related-work
section.*

What we take from it: **propagation is not the hard part, and on its own it is
not new. Link quality decides the outcome.** For that reason Justa's first
milestone is a go / no-go test of link quality (`benchmarks/gonogo`), not the
engine.

What it lacks, going by the summary: a file format that other tools can read
and write, a merge operation across agents, and a link from claims to source
anchors such as trajectory steps and commits. Adding those would replace its
data model rather than extend it.

## veritas-tms

veritas-tms provides cascading retraction, peer-to-peer synchronisation and
signed events. It is closer to Justa in scope. However, its records are defined
by its implementation, not by a published format, so a second implementation
cannot check itself against it. Justa's contribution is the opposite emphasis:

* a written specification (`docs/spec.md`);
* content-addressed IDs, defined so that **premises are not part of a
  statement's ID**, which lets a claim survive the loss of one of its supports;
* a single, defined status function (the well-founded semantics) with no
  tunable thresholds;
* a language-neutral conformance suite.

## Decision

Build Justa as an independent format with a small reference engine. Lead with
the specification, the conformance suite and the benchmark rather than with the
schema, because "just another schema" is the main risk to the project's
usefulness.

## Consequences

* We must keep the engine deliberately small (no I/O, no model calls) so that
  others can re-implement it.
* We must provide importers and exporters (ATIF, PROV, AIF) so that Justa
  connects to existing tools rather than competing with them.
* If the go / no-go test fails, the format alone does not justify the project.
  In that case we rethink the approach before building further.

## Notes on independent design

The IETF draft on reasoning-artifact interchange cites a pending patent
application. Justa is designed independently from public, well-established
techniques: truth maintenance, logic programming semantics and content
addressing. Design notes in this folder are dated to keep a record of that.
