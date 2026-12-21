from hypothesis import given, settings
from hypothesis import strategies as st

from justa_format import Ledger, Status
from justa_format.engine import Rule, build_rules, well_founded

from .strategies import build, ops

# --- reference implementation, verbatim from the design plan (section 6) ----


def ref_least_model(rules, believed):
    live = [(head, pos) for head, pos, attackers in rules if not attackers & believed]
    derived, changed = set(), True
    while changed:
        changed = False
        for head, pos in live:
            if head not in derived and pos <= derived:
                derived.add(head)
                changed = True
    return derived


def ref_status(rules):
    certain = set()
    while True:
        possible = ref_least_model(rules, certain)
        new = ref_least_model(rules, possible)
        if new == certain:
            return certain, possible - certain
        certain = new


# --- semantic cases from the plan's verification log (section 15) ------------


def example():
    led = Ledger()
    o1 = led.observe("eval script printed accuracy 0.87", agent="planner", src="atif:run42#7")
    o2 = led.observe("baseline accuracy is 0.81", agent="planner", src="atif:run42#9")
    a1 = led.assume("rows with null labels were dropped", agent="planner")
    c1 = led.derive("accuracy on clean rows is 0.87", [o1, a1], agent="planner", rule="compute")
    c2 = led.derive("the model beats the baseline", [c1, o2], agent="planner", rule="compare")
    o3 = led.observe("commit 3f9c fills null labels with the mode", agent="checker", src="git:3f9c")
    led.rebut(a1, o3, agent="checker")
    return led, dict(o1=o1, o2=o2, a1=a1, c1=c1, c2=c2, o3=o3)


def test_example_rebuttal_propagates():
    led, h = example()
    assert [led.status(h[k]) for k in ("c1", "c2")] == [Status.OUT, Status.OUT]
    assert all(led.status(h[k]) is Status.IN for k in ("o1", "o2", "o3"))


def test_second_justification_restores():
    led, h = example()
    led.support(h["c2"], [h["o1"], h["o2"]], agent="analyst", rule="compare")
    assert led.status(h["c2"]) is Status.IN
    assert led.status(h["c1"]) is Status.OUT


def test_mutual_rebuttal_undecided():
    led = Ledger()
    p = led.observe("p", agent="a")
    q = led.observe("q", agent="b")
    led.rebut(p, q, agent="b")
    led.rebut(q, p, agent="a")
    assert led.status(p) is led.status(q) is Status.UNDECIDED


def test_circular_support_is_no_support():
    led = Ledger()
    x = led.add({"type": "statement", "text": "x"})
    y = led.add({"type": "statement", "text": "y"})
    led.support(x, [y], agent="a")
    led.support(y, [x], agent="a")
    assert led.status(x) is led.status(y) is Status.OUT


def test_why_matches_specification():
    led, h = example()
    assert led.why(h["c2"]) == (
        'c2  OUT  "the model beats the baseline"\n'
        '└─ needs c1  OUT  "accuracy on clean rows is 0.87"\n'
        '   └─ needs a1  OUT  "rows with null labels were dropped"\n'
        '      └─ rebutted by o3  IN  "commit 3f9c fills null labels with the mode"'
    )


def test_why_in_and_retracted():
    led, h = example()
    assert "observed by planner, src=atif:run42#7" in led.why(h["o1"])
    led2 = Ledger()
    a = led2.assume("a", agent="p")
    led2.retract(a, agent="p", reason="wrong")
    assert 'retracted by p: "wrong"' in led2.why(a)


def test_impact():
    led, h = example()
    changes = led.impact(h["o3"])  # withdraw the checker's observation
    assert {led.name(s) for s in changes} == {"a1", "c1", "c2", "o3"}
    assert changes[h["c2"].stmt] == (Status.OUT, Status.IN)


def test_policy_any_honours_foreign_retraction():
    led = Ledger(policy="any")
    a = led.assume("a", agent="p")
    led.retract(a, agent="q")
    assert led.status(a, policy="author-only") is Status.IN
    assert led.status(a, policy="any") is Status.OUT


# --- property tests ----------------------------------------------------------

stmts = st.sampled_from("abcdefg")
rules = st.lists(
    st.tuples(stmts, st.frozensets(stmts, max_size=3), st.frozensets(stmts, max_size=2)),
    max_size=14,
)


@settings(max_examples=400)
@given(rules)
def test_indexed_engine_matches_reference(raw):
    ref = ref_status([(h, set(p), set(a)) for h, p, a in raw])
    ours = well_founded([Rule(h, p, a, str(i)) for i, (h, p, a) in enumerate(raw)])
    assert ours == ref


@settings(max_examples=150)
@given(ops, st.randoms(use_true_random=False))
def test_status_ignores_record_order(operations, rnd):
    led = build(operations)
    items = list(led.records.items())
    rnd.shuffle(items)
    shuffled = Ledger(policy="any")
    for _rid, rec in items:
        shuffled.add(rec)
    assert shuffled.statuses() == led.statuses()


@settings(max_examples=150)
@given(ops)
def test_in_statements_have_a_valid_support(operations):
    led = build(operations)
    res = led.result()
    rule_list, *_ = build_rules(led.records, led.policy)
    possible = {s for s, v in res.statuses.items() if v is not Status.OUT}
    for s in res.believed:
        assert any(r.head == s and r.premises <= res.believed and not (r.attackers & possible) for r in rule_list)
