"""Validation of a ledger: references, chains and policy-sensitive warnings.

Record shape is checked when a record enters a ledger, so a ledger always
holds well-formed records. This module checks how records relate:

errors    references to records of the wrong type, self-premises,
          ``prev`` pointing at another agent's act
warnings  dangling references (they may arrive in a later merge), gaps and
          forks in an agent's ``prev`` chain, retractions the policy ignores
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .ledger import Ledger
from .model import ACT_TYPES, CHALLENGE, JUSTIFY, RETRACT, STATEMENT, references


@dataclass(frozen=True)
class Issue:
    level: str  # "error" or "warning"
    code: str
    record: str
    message: str

    def __str__(self) -> str:
        return f"{self.level}: {self.code}: {self.message}"


def validate(led: Ledger, policy: str | None = None) -> list[Issue]:
    policy = policy or led.policy
    issues: list[Issue] = []
    recs = led.records
    name = led.name

    def add(level: str, code: str, rid: str, msg: str) -> None:
        issues.append(Issue(level, code, rid, msg))

    children: dict[tuple[str, str | None], list[str]] = defaultdict(list)
    for rid, rec in recs.items():
        if rec["type"] not in ACT_TYPES:
            continue
        refs = references(rec)
        for sid in refs["statement"]:
            target = recs.get(sid)
            if target is None:
                add("warning", "dangling-statement", rid, f"{name(rid)} refers to unknown statement {name(sid)}")
            elif target["type"] != STATEMENT:
                add("error", "not-a-statement", rid, f"{name(rid)} uses {name(sid)} as a statement")
        for jid in refs["justify"]:
            target = recs.get(jid)
            if target is None:
                add("warning", "dangling-target", rid, f"{name(rid)} undercuts unknown justification {name(jid)}")
            elif target["type"] != JUSTIFY:
                add(
                    "error",
                    "not-a-justification",
                    rid,
                    f"{name(rid)} undercuts {name(jid)}, which is a {target['type']}",
                )
        for aid in refs["act"]:
            target = recs.get(aid)
            if target is None:
                add("warning", "dangling-target", rid, f"{name(rid)} retracts unknown act {name(aid)}")
            elif target["type"] == STATEMENT:
                add("error", "retract-statement", rid, f"{name(rid)} retracts a statement; retract an act instead")
            elif rec["type"] == RETRACT and target["agent"] != rec["agent"]:
                level = "warning"
                msg = f"{name(rid)}: {rec['agent']} retracts an act by {target['agent']}"
                msg += (
                    "; ignored under policy author-only" if policy == "author-only" else "; honoured under policy any"
                )
                add(level, "foreign-retract", rid, msg)
        if rec["type"] == JUSTIFY and rec["concl"] in rec["premises"]:
            add("error", "self-premise", rid, f"{name(rid)} uses its conclusion as a premise")
        if rec["type"] == CHALLENGE and rec["with"] == rec["target"]:
            add("warning", "self-challenge", rid, f"{name(rid)} challenges a statement with itself")
        prev = rec.get("prev")
        children[(rec["agent"], prev)].append(rid)
        if prev is not None:
            target = recs.get(prev)
            if target is None:
                add("warning", "chain-gap", rid, f"{name(rid)}: previous act {name(prev)} of {rec['agent']} is missing")
            elif target["type"] not in ACT_TYPES or target["agent"] != rec["agent"]:
                add("error", "chain-agent", rid, f"{name(rid)}: prev must point to an earlier act by {rec['agent']}")
    for (agent, prev), kids in children.items():
        if len(kids) > 1:
            where = "the start" if prev is None else name(prev)
            add("warning", "chain-fork", kids[1], f"{agent}'s chain forks at {where}: {', '.join(map(name, kids))}")
    return issues
