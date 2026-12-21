"""Scoring for the go / no-go test (``benchmarks/gonogo``).

The test asks one thing: can a small model say which facts each conclusion
rests on? The model never sees the withdrawal. Scoring applies it afterwards,
using only the links the model wrote.

Two independent routes compute the same outcome, and the tests check that
they agree:

* :func:`support_sets` enumerates the minimal fact sets the links imply
  (the method of ``benchmarks/gonogo/score.py``);
* :func:`outcome_by_engine` loads the links into a Justa ledger, retracts the
  withdrawn fact and asks the engine for the answer claim's status.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from itertools import product
from typing import Any

from ..engine import Status
from ..ledger import Ledger

Links = Mapping[str, list[list[str]]]


def support_sets(claim: str, links: Links, seen: frozenset[str] = frozenset()) -> set[frozenset[str]]:
    """Minimal sets of facts that the links say support ``claim``."""
    if claim.startswith("F"):
        return {frozenset([claim])}
    if claim in seen:
        return set()
    found: set[frozenset[str]] = set()
    for premises in links.get(claim, []):
        if premises:
            options = [support_sets(p, links, seen | {claim}) for p in premises]
            found |= {frozenset().union(*combo) for combo in product(*options)}
    return {s for s in found if not any(t < s for t in found)}


def holds(sets: Iterable[frozenset[str]], withdrawn: str) -> bool:
    return any(withdrawn not in s for s in sets)


def ledger_from_links(facts: Iterable[str], links: Links, *, agent: str = "model") -> tuple[Ledger, dict[str, str]]:
    """Build a ledger: one ``observed`` act per fact, one justification per link.

    Returns the ledger and a map from task IDs (F1, C1, ...) to labels: facts
    map to their assertion (so they can be retracted), claims to a statement.
    """
    led = Ledger()
    names: dict[str, str] = {}
    stmt: dict[str, str] = {}

    def fact(f: str) -> None:
        c = led.observe(f"fact {f}", agent="task", label=f)
        names[f], stmt[f] = c.label, c.stmt

    for f in facts:
        fact(f)
    for c in links:
        stmt[c] = led.add({"type": "statement", "text": f"claim {c}"}, label=c)
        names[c] = c
    for c, alternatives in links.items():
        for premises in alternatives:
            prem = []
            for p in premises:
                if p not in stmt:
                    if p.startswith("F"):  # same convention as support_sets
                        fact(p)
                    else:  # unknown claim: a statement nobody supports, so OUT
                        stmt[p] = led.add({"type": "statement", "text": f"unknown {p}"})
                prem.append(stmt[p])
            if prem and stmt[c] not in prem:
                led.add({"type": "justify", "concl": stmt[c], "premises": prem, "agent": agent})
    return led, names


def outcome_by_engine(facts: Iterable[str], links: Links, claim: str, withdrawn: str) -> tuple[bool, bool]:
    """``(supported, holds_after)`` for ``claim`` according to the Justa engine.

    ``supported``: the claim is IN with every fact observed.
    ``holds_after``: it is still IN once ``withdrawn`` is retracted.
    """
    led, names = ledger_from_links(facts, links)
    if claim not in names or claim.startswith("F"):
        return False, False
    supported = led.status(names[claim]) is Status.IN
    if withdrawn in names:
        led.retract(names[withdrawn], agent="task", reason="withdrawn by the test")
    return supported, led.status(names[claim]) is Status.IN


def score(tasks: list[Mapping[str, Any]], runs: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """Score runs against tasks. Mirrors ``benchmarks/gonogo/score.py``."""
    total: Counter[str] = Counter()
    right: Counter[str] = Counter()
    hit = need = made = answers = 0
    for task in tasks:
        run = runs.get(task["id"], {})
        gold = {frozenset(s) for s in task["needs"]}
        claim = run.get("claim")
        got = support_sets(claim, run.get("links", {})) if claim else set()
        gold_facts: set[str] = set().union(*gold)
        got_facts: set[str] = set().union(*got) if got else set()
        hit += len(gold_facts & got_facts)
        need += len(gold_facts)
        made += len(got_facts)
        answers += str(run.get("answer", "")).strip().lower() == task["answer"].lower()
        survives = holds(gold, task["withdraw"])
        kind = "essential" if not survives else "one of two" if task["withdraw"] in gold_facts else "irrelevant"
        total[kind] += 1
        right[kind] += bool(got) and holds(got, task["withdraw"]) == survives
    n = sum(total.values())
    return {
        "by_kind": {k: (right[k], total[k]) for k in total},
        "outcomes": (sum(right.values()), n),
        "answers": (answers, n),
        "fact_recall": hit / max(need, 1),
        "fact_precision": hit / max(made, 1),
    }
