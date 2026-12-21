# Justa format specification, version 0.1 (draft)

This document defines the Justa record format, its two serialisations and the
status function. The key words MUST, SHOULD and MAY are used as in RFC 2119.
The reference implementation is `justa_format`. Where this document and the
code disagree, the case is a bug: please report it.

## 1. Records

A ledger is a **set** of records. Every record is a JSON object with a `type`
field. There are five types.

| type | required | optional |
|---|---|---|
| `statement` | `text` (string, non-empty after folding) | |
| `assert` | `stmt` (ID), `basis` (`"observed"` or `"assumed"`), `agent` (string) | `src` (string), `confidence` (number in [0,1]), `prev` (ID) |
| `justify` | `concl` (ID), `premises` (non-empty array of IDs), `agent` | `rule` (string), `confidence`, `prev` |
| `challenge` | `target` (ID), `with` (ID), `mode` (`"rebut"` or `"undercut"`), `agent` | `prev` |
| `retract` | `target` (ID), `agent` | `reason` (string), `prev` |

`statement` records are shared content and have no author. The other four types
are **acts** by the named `agent`.

* `assert.stmt`, `justify.concl`, every element of `justify.premises` and
  `challenge.with` MUST refer to statements.
* A `rebut` challenge targets a **statement** and counts against every support
  of that statement. An `undercut` challenge targets one **justify** record and
  counts against that inference only.
* `retract.target` refers to an act.
* `prev` refers to the same agent's previous act. An agent's first act has no
  `prev`.
* A justification MUST NOT list its conclusion among its premises.

Unknown fields MUST be rejected. Readers MUST tolerate references to records
that are not present (a later merge may supply them). Validators SHOULD report
them as warnings.

## 2. Normalisation and IDs

Before hashing, a record is normalised as follows.

1. Drop the fields `id`, `label` and `sig`, and every field whose value is `null`.
2. Apply Unicode NFC normalisation to every string.
3. In `text`, `reason`, `rule`, `agent` and `src`, replace each run of
   whitespace with a single space, then trim both ends.
4. Sort `premises` by code point and remove duplicates.

The record's **ID** is `"sha256:"` followed by the lowercase hex SHA-256 of the
UTF-8 bytes of its RFC 8785 (JCS) canonical JSON serialisation.

Consequences:

* A statement's ID depends only on its text, so premises are not part of it.
  Two agents that support the same sentence in different ways support one
  statement.
* Duplicates are impossible: the same content always has the same ID.
* `id`, `label` and `sig` are presentation and transport fields. They never
  change an ID.

## 3. Canonical storage: JSONL

The canonical file is JSONL. Each line is the RFC 8785 serialisation of one
record, with its `id` field and, optionally, `label` (a display name matching
`[A-Za-z_][A-Za-z0-9_.-]*`) and `sig`. Readers MUST recompute each ID and
reject a line whose `id` does not match. Line order carries no meaning.

`sig`, when present, is `{"alg": "ed25519", "key": <base64 public key>,
"value": <base64 signature over the ASCII bytes of the ID>}`. A signature shows
that the record was signed with that key. It does not show that the key
belongs to the named agent.

## 4. Text form: `.justa`

The text form is for people and diffs. It converts to and from JSONL without
losing records.

```
%justa 0.1
agent NAME
LABEL statement "TEXT"
LABEL observed  "TEXT" | REF  @AGENT [src=V] [confidence=N] [prev=REF|none]
LABEL assumed   "TEXT" | REF  @AGENT [confidence=N] [prev=REF|none]
LABEL derived   "TEXT"        @AGENT from=REF,REF [rule=V] [confidence=N] [prev=REF|none]
LABEL supports  REF           @AGENT from=REF,REF [rule=V] [confidence=N] [prev=REF|none]
LABEL rebuts    REF with=REF  @AGENT [prev=REF|none]
LABEL undercuts REF with=REF  @AGENT [prev=REF|none]
LABEL retracts  REF           @AGENT [reason="TEXT"] [prev=REF|none]
```

* The first non-blank line MUST be `%justa 0.1`. Every agent MUST be declared
  with an `agent` line before its first act.
* A token that starts with `#` begins a comment that runs to the end of the
  line. A `#` inside a token, as in `src=atif:run42#7`, is not a comment.
* Strings use JSON string syntax. Option values with no spaces or quotes may be
  written bare.
* A **label** names the act on its line (or the statement, for `statement`
  lines). Labels MUST be unique in a file and MUST be defined before they are
  used. A `REF` is a label or a full `sha256:` ID.
* Where a statement is expected (`from=`, `with=`, the target of `rebuts`, the
  REF form of `observed`/`assumed`, the REF of `supports`), a label of an
  `assert` or `justify` stands for the statement that act supports.
* `derived "TEXT"` and `supports REF` both produce a `justify` record. Writers
  use `supports` when the statement has already been introduced.
* Without `prev=`, an act's `prev` is the previous act by the same agent in the
  file. Writers emit `prev=` only when the actual `prev` differs: `prev=none`
  for an act with no `prev`, or a label or ID otherwise.

## 5. Status

Given a ledger and a **retraction policy**, every statement mentioned in the
ledger receives exactly one status: `IN`, `OUT` or `UNDECIDED`.

### 5.1 Live acts

An act is **retracted** if some retraction targets it that is effective and is
not itself retracted.

* Under `author-only` (the default), a retraction is effective only when its
  agent is the agent of its target.
* Under `any`, every retraction is effective.

Content addressing makes retraction chains acyclic, so this definition is well
founded. An act is **live** if it is not retracted.

### 5.2 Rules

Build one rule for each live `assert` and live `justify`:

* `assert` of `s` gives the rule `s ← not a₁, …, not aₖ`.
* `justify` of `c` from `p₁…pₙ` gives the rule `c ← p₁, …, pₙ, not a₁, …, not aₖ`.

The `aᵢ` are the `with` statements of the live challenges that apply to the
rule: every `rebut` whose target is the rule's head statement, and, for a
justification, every `undercut` whose target is that justification.

### 5.3 Semantics

Status is the **well-founded model** of this normal logic program (Van Gelder,
Ross and Schlipf, 1991). It is computed by the alternating fixpoint:

```
LM(B)    = least set closed under the live rules whose attackers are disjoint from B
certain  = ∅
repeat:  possible = LM(certain); next = LM(possible)
         if next == certain: stop
         certain = next
IN = certain;  UNDECIDED = possible − certain;  OUT = everything else
```

Properties: there is exactly one answer; it is computed in polynomial time;
circular support gives no support; mutual rebuttal gives UNDECIDED; and a
conclusion that rests on an UNDECIDED premise is at most UNDECIDED.

`confidence` does not affect status.

### 5.4 Merging

The merge of ledgers is the union of their record sets. Status is then
recomputed. Merging is therefore commutative, associative and idempotent.
Paraphrases stay separate statements unless someone links them with
justifications in both directions.

## 6. Conformance

A conforming reader MUST produce the expected statuses for every case in
`conformance/cases`, under each policy listed in the case.
