"""Hypothesis strategies: random but well-formed ledgers."""

from __future__ import annotations

from hypothesis import strategies as st

from justa_format import Ledger

TEXTS = [f"statement {i}" for i in range(6)]
AGENTS = ["ann", "bo", "cy"]

op = st.one_of(
    st.tuples(st.just("observe"), st.sampled_from(TEXTS), st.sampled_from(AGENTS)),
    st.tuples(st.just("assume"), st.sampled_from(TEXTS), st.sampled_from(AGENTS)),
    st.tuples(
        st.just("derive"),
        st.sampled_from(TEXTS),
        st.sampled_from(AGENTS),
        st.lists(st.sampled_from(TEXTS), min_size=1, max_size=3, unique=True),
    ),
    st.tuples(st.just("rebut"), st.sampled_from(TEXTS), st.sampled_from(AGENTS), st.sampled_from(TEXTS)),
    st.tuples(st.just("undercut"), st.integers(0, 50), st.sampled_from(AGENTS), st.sampled_from(TEXTS)),
    st.tuples(st.just("retract"), st.integers(0, 50), st.sampled_from(AGENTS)),
)

ops = st.lists(op, max_size=25)


def build(operations, policy: str = "any") -> Ledger:
    """Apply operations, skipping any that are invalid in context."""
    led = Ledger(policy=policy)
    stmts: dict[str, str] = {}
    justs: list = []
    acts: list = []

    def stmt(text: str) -> str:
        if text not in stmts:
            stmts[text] = led.add({"type": "statement", "text": text})
        return stmts[text]

    for o in operations:
        kind = o[0]
        if kind in ("observe", "assume"):
            acts.append(getattr(led, kind)(o[1], agent=o[2]))
        elif kind == "derive":
            concl = stmt(o[1])
            prem = [stmt(t) for t in o[3] if t != o[1]]
            if prem:
                c = led.support(concl, prem, agent=o[2])
                acts.append(c)
                justs.append(c)
        elif kind == "rebut":
            acts.append(led.rebut(stmt(o[1]), stmt(o[3]), agent=o[2]))
        elif kind == "undercut" and justs:
            acts.append(led.undercut(justs[o[1] % len(justs)], stmt(o[3]), agent=o[2]))
        elif kind == "retract" and acts:
            acts.append(led.retract(acts[o[1] % len(acts)], agent=o[2]))
    return led
