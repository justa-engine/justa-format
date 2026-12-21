# Justa conformance suite

Each case in `cases/` is a pair of files:

* an input ledger, in `.justa` text or canonical `.jsonl`;
* `NAME.expected.json`:

```json
{
  "description": "what the case tests",
  "input": "NAME.justa",
  "status": {
    "author-only": {"c1": "OUT", "c2": "IN"},
    "any": {"c1": "OUT"}
  }
}
```

`status` maps each retraction policy to the expected status of some labels.
A label of an `assert` or `justify` stands for the statement that act
supports. A conforming reader must produce exactly these statuses. It must also
load every input without errors.

| Case | Tests |
|---|---|
| 01-eval-check | A rebuttal propagates through two derivations |
| 02-second-support | An independent second justification restores a claim |
| 03-mutual-rebuttal | Mutual rebuttal gives UNDECIDED |
| 04-circular-support | Circular support is no support |
| 05-undercut | An undercut defeats one inference only |
| 06-retract-before-target | Order does not matter: the retraction comes first in the file |
| 07-foreign-retract | Author-only versus any policy |
| 08-retract-retraction | Retracting a retraction restores the act |
| 09-odd-cycle | An odd cycle of rebuttals is UNDECIDED |
| 10-reinstatement | A defeated attacker no longer counts |
| 11-retracted-challenge | A retracted challenge no longer applies |
| 12-undecided-propagates | UNDECIDED premises give UNDECIDED conclusions |
| 13-self-attack | Self-rebuttal is UNDECIDED |
| 14-no-support | A statement nobody asserts is OUT |

Run it with the reference implementation: `pytest tests/test_conformance.py`.
