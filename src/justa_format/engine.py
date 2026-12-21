"""Status computation: records + policy -> IN / OUT / UNDECIDED for every statement.

The semantics is the well-founded model of a normal logic program built from
the ledger:

* each live assertion of ``s`` becomes a rule ``s <- not a1, ..., not ak``
* each live justification becomes ``concl <- p1, ..., pn, not a1, ..., not ak``

where ``a1..ak`` are the statements used by live challenges against that rule:
rebuttals of the head statement, and undercuts of that justification.

It always has exactly one answer, runs in polynomial time and treats circular
support as no support. The engine does no I/O and never calls a model.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .model import ASSERT, CHALLENGE, JUSTIFY, RETRACT, STATEMENT, head_statement

POLICIES = ("author-only", "any")
DEFAULT_POLICY = "author-only"


class Status(str, Enum):
    IN = "IN"
    OUT = "OUT"
    UNDECIDED = "UNDECIDED"

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.value


@dataclass(frozen=True)
class Rule:
    head: str
    premises: frozenset[str]
    attackers: frozenset[str]
    act: str


@dataclass
class Result:
    """The outcome of a status computation."""

    policy: str
    statuses: dict[str, Status]
    rules: list[Rule]
    retracted: set[str]
    ignored_retractions: set[str] = field(default_factory=set)
    attacks: dict[str, list[tuple[str, str]]] = field(default_factory=dict)

    def __getitem__(self, stmt: str) -> Status:
        return self.statuses.get(stmt, Status.OUT)

    @property
    def believed(self) -> set[str]:
        return {s for s, st in self.statuses.items() if st is Status.IN}


# ---------------------------------------------------------------------------
# Fixpoints
# ---------------------------------------------------------------------------


def least_model(rules: Iterable[Rule], believed: set[str]) -> set[str]:
    """Statements derivable when a challenge counts only if its source is believed.

    Indexed worklist: each rule keeps a count of premises not yet derived.
    """
    live = [r for r in rules if not (r.attackers & believed)]
    remaining = [len(r.premises) for r in live]
    watchers: dict[str, list[int]] = defaultdict(list)
    for i, rule in enumerate(live):
        for p in rule.premises:
            watchers[p].append(i)
    queue = [r.head for i, r in enumerate(live) if remaining[i] == 0]
    derived: set[str] = set()
    while queue:
        head = queue.pop()
        if head in derived:
            continue
        derived.add(head)
        for i in watchers.get(head, ()):
            remaining[i] -= 1
            if remaining[i] == 0:
                queue.append(live[i].head)
    return derived


def well_founded(rules: list[Rule]) -> tuple[set[str], set[str]]:
    """Return ``(IN, UNDECIDED)`` by the alternating fixpoint. Everything else is OUT."""
    certain: set[str] = set()
    while True:
        possible = least_model(rules, certain)
        new = least_model(rules, possible)
        if new == certain:
            return certain, possible - certain
        certain = new


# ---------------------------------------------------------------------------
# From records to rules
# ---------------------------------------------------------------------------


def _retracted_acts(
    records: Mapping[str, Mapping[str, Any]], policy: str, extra: Iterable[str] = ()
) -> tuple[set[str], set[str]]:
    """Return (retracted act IDs, retractions ignored by the policy)."""
    if policy not in POLICIES:
        raise ValueError(f"unknown policy {policy!r}; choose one of {POLICIES}")
    by_target: dict[str, list[str]] = defaultdict(list)
    ignored: set[str] = set()
    for rid, rec in records.items():
        if rec.get("type") != RETRACT:
            continue
        target = records.get(rec["target"])
        if target is None or target.get("type") == STATEMENT:
            continue  # dangling (may arrive later) or malformed
        if policy == "author-only" and target.get("agent") != rec.get("agent"):
            ignored.add(rid)
            continue
        by_target[rec["target"]].append(rid)

    memo: dict[str, bool] = {}

    def is_retracted(act: str) -> bool:
        # Content addressing makes retraction chains acyclic, so recursion ends.
        if act not in memo:
            memo[act] = False
            memo[act] = any(not is_retracted(r) for r in by_target.get(act, ()))
        return memo[act]

    retracted = {rid for rid in records if records[rid].get("type") != STATEMENT and is_retracted(rid)}
    retracted |= {e for e in extra if e in records}
    return retracted, ignored


def build_rules(
    records: Mapping[str, Mapping[str, Any]], policy: str = DEFAULT_POLICY, extra_retracted: Iterable[str] = ()
) -> tuple[list[Rule], set[str], set[str], dict[str, list[tuple[str, str]]]]:
    retracted, ignored = _retracted_acts(records, policy, extra_retracted)
    rebuttals: dict[str, set[str]] = defaultdict(set)
    undercuts: dict[str, set[str]] = defaultdict(set)
    attacks: dict[str, list[tuple[str, str]]] = defaultdict(list)  # target -> [(challenge id, mode)]
    for rid, rec in records.items():
        if rec.get("type") != CHALLENGE or rid in retracted:
            continue
        (rebuttals if rec["mode"] == "rebut" else undercuts)[rec["target"]].add(rec["with"])
        attacks[rec["target"]].append((rid, rec["mode"]))
    rules: list[Rule] = []
    for rid, rec in records.items():
        if rid in retracted:
            continue
        if rec.get("type") == ASSERT:
            rules.append(Rule(rec["stmt"], frozenset(), frozenset(rebuttals[rec["stmt"]]), rid))
        elif rec.get("type") == JUSTIFY:
            concl = rec["concl"]
            rules.append(Rule(concl, frozenset(rec["premises"]), frozenset(rebuttals[concl] | undercuts[rid]), rid))
    return rules, retracted, ignored, dict(attacks)


def compute(
    records: Mapping[str, Mapping[str, Any]], policy: str = DEFAULT_POLICY, extra_retracted: Iterable[str] = ()
) -> Result:
    """Compute the status of every statement mentioned in ``records``."""
    rules, retracted, ignored, attacks = build_rules(records, policy, extra_retracted)
    certain, undecided = well_founded(rules)
    mentioned: dict[str, None] = {}  # ordered by first mention
    for rid, rec in records.items():
        rtype = rec.get("type")
        if rtype == STATEMENT:
            refs = [rid]
        elif rtype == JUSTIFY:
            refs = [*rec["premises"], rec["concl"]]
        elif rtype == ASSERT:
            refs = [rec["stmt"]]
        elif rtype == CHALLENGE:
            refs = [rec["with"]] + ([rec["target"]] if rec["mode"] == "rebut" else [])
        else:
            refs = []
        for ref in refs:
            mentioned.setdefault(ref, None)
    statuses = {s: Status.IN if s in certain else Status.UNDECIDED if s in undecided else Status.OUT for s in mentioned}
    return Result(policy, statuses, rules, retracted, ignored, attacks)


# ---------------------------------------------------------------------------
# Explanations
# ---------------------------------------------------------------------------


@dataclass
class Node:
    """One line of a ``why`` tree."""

    relation: str  # "" for the root, else e.g. "needs", "rebutted by"
    ref: str  # statement ID
    status: Status | None
    note: str = ""
    children: list[Node] = field(default_factory=list)


def explain(
    records: Mapping[str, Mapping[str, Any]],
    result: Result,
    stmt: str,
    *,
    describe_act: Callable[[str], str] | None = None,
    max_depth: int = 12,
) -> Node:
    """Build a tree that says why ``stmt`` has its status."""
    by_head: dict[str, list[str]] = defaultdict(list)
    for rid, rec in records.items():
        h = head_statement(rec)
        if h is not None:
            by_head[h].append(rid)
    rule_of = {r.act: r for r in result.rules}
    possible = {s for s, st in result.statuses.items() if st is not Status.OUT}
    describe = describe_act or (lambda a: a)

    def act_reasons(act: str, path: frozenset[str], depth: int) -> list[Node]:
        rec = records[act]
        status = result[rec.get("concl") or rec.get("stmt")]
        if act in result.retracted:
            note = "retracted"
            for rid, r in records.items():
                if r.get("type") == RETRACT and r["target"] == act and rid not in result.retracted:
                    note = f"retracted by {r['agent']}" + (f': "{r["reason"]}"' if r.get("reason") else "")
                    break
            return [Node("", act, None, note)]
        rule = rule_of[act]
        out: list[Node] = []
        if status is Status.IN and rec.get("type") == ASSERT:
            out.append(Node("", act, None, describe(act)))
        for p in sorted(rule.premises):
            if status is Status.IN or result[p] is not Status.IN:
                out.append(walk("needs", p, path, depth + 1))
        # Attacks
        for cid, mode in result.attacks.get(rec.get("concl") or rec.get("stmt"), []) + (
            result.attacks.get(act, []) if rec.get("type") == JUSTIFY else []
        ):
            w = records[cid]["with"]
            if (status is Status.OUT and result[w] is Status.IN) or (
                status is Status.UNDECIDED and result[w] is Status.UNDECIDED
            ):
                out.append(Node("rebutted by" if mode == "rebut" else "undercut by", w, result[w]))
        return out

    def walk(relation: str, s: str, path: frozenset[str], depth: int) -> Node:
        node = Node(relation, s, result[s])
        if s in path:
            node.note = "(cycle)"
            return node
        if depth > max_depth:
            node.note = "..."
            return node
        path = path | {s}
        acts = by_head.get(s, [])
        if not acts:
            node.children.append(Node("", s, None, "no assertion or justification"))
            return node
        st = result[s]
        if st is Status.IN:
            # Show one support that holds: all premises IN and no attacker possible.
            for act in acts:
                rule = rule_of.get(act)
                if rule and rule.premises <= result.believed and not (rule.attackers & possible):
                    acts = [act]
                    break
        groups = [(act, act_reasons(act, path, depth)) for act in acts]
        if len(groups) == 1:
            node.children.extend(groups[0][1])
        else:
            for act, reasons in groups:
                via = Node("via", s, None, describe(act))
                via.children.extend(reasons)
                node.children.append(via)
        return node

    return walk("", stmt, frozenset(), 0)


def render(node: Node, name: Callable[[str], str], text: Callable[[str], str]) -> str:
    """Render a ``why`` tree with box-drawing characters."""
    lines: list[str] = []

    def head(n: Node) -> str:
        if n.status is None:
            return n.note if n.relation == "" else f"{n.relation} {n.note}"
        parts = [f"{n.relation} {name(n.ref)}" if n.relation else name(n.ref), n.status.value, f'"{text(n.ref)}"']
        if n.note:
            parts.append(n.note)
        return "  ".join(parts)

    def emit(n: Node, prefix: str, last: bool, root: bool) -> None:
        if root:
            lines.append(head(n))
            child_prefix = ""
        else:
            lines.append(prefix + ("└─ " if last else "├─ ") + head(n))
            child_prefix = prefix + ("   " if last else "│  ")
        for i, c in enumerate(n.children):
            emit(c, child_prefix, i == len(n.children) - 1, False)

    emit(node, "", True, True)
    return "\n".join(lines)


def impact(
    records: Mapping[str, Mapping[str, Any]], acts: Iterable[str], policy: str = DEFAULT_POLICY
) -> dict[str, tuple[Status, Status]]:
    """Statements whose status changes if ``acts`` were withdrawn: ``{stmt: (before, after)}``."""
    before = compute(records, policy)
    after = compute(records, policy, extra_retracted=acts)
    return {s: (before[s], after[s]) for s in before.statuses if before[s] is not after[s]}
