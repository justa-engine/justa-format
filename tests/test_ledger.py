import pytest
from hypothesis import given, settings

from justa_format import JustaError, Ledger, Status, merge
from justa_format.ledger import sign, verify

from .strategies import build, ops


def test_python_api_from_readme():
    led = Ledger()
    o1 = led.observe("eval script printed accuracy 0.87", agent="planner", src="atif:run42#7")
    a1 = led.assume("rows with null labels were dropped", agent="planner")
    c1 = led.derive("accuracy on clean rows is 0.87", premises=[o1, a1], agent="planner")
    assert led.status(c1) is Status.IN
    led.retract(a1, agent="planner", reason="labels were imputed")
    assert led.status(c1) is Status.OUT
    assert (o1.label, a1.label, c1.label) == ("o1", "a1", "c1")


def test_prev_chain_is_per_agent():
    led = Ledger()
    a = led.observe("x", agent="ann")
    b = led.observe("y", agent="bo")
    c = led.observe("z", agent="ann")
    assert led.records[a.act].get("prev") is None
    assert led.records[b.act].get("prev") is None
    assert led.records[c.act]["prev"] == a.act


def test_author_only_retraction_is_enforced_when_writing():
    led = Ledger()
    a = led.assume("x", agent="ann")
    with pytest.raises(JustaError, match="challenge"):
        led.retract(a, agent="bo")


def test_self_premise_rejected():
    led = Ledger()
    c = led.observe("x", agent="ann")
    with pytest.raises(JustaError):
        led.support(c, [c], agent="ann")


def test_resolve_labels_ids_and_prefixes():
    led = Ledger()
    a = led.observe("x", agent="ann")
    assert led.resolve("o1") == a.act
    assert led.resolve(a.act) == a.act
    assert led.resolve(a.act[7:20]) == a.act
    with pytest.raises(JustaError):
        led.resolve("nope")


def test_label_collision_on_merge_is_renamed():
    one, two = Ledger(), Ledger()
    one.observe("x", agent="ann")
    two.observe("y", agent="bo")
    both = one | two
    assert sorted(both.by_label) == ["o1", "o1.2"]


def test_duplicate_append_is_idempotent():
    led = Ledger()
    s = led.add({"type": "statement", "text": "x"})
    rec = {"type": "assert", "stmt": s, "basis": "observed", "agent": "ann"}
    assert led.add(rec) == led.add(dict(rec))
    assert len(led) == 2


def test_jsonl_id_mismatch_rejected():
    led = Ledger()
    led.observe("x", agent="ann")
    bad = led.to_jsonl().replace('"text":"x"', '"text":"y"')
    with pytest.raises(JustaError, match="does not match"):
        Ledger.from_jsonl(bad)


@settings(max_examples=100)
@given(ops, ops, ops)
def test_merge_is_commutative_associative_idempotent(x, y, z):
    a, b, c = build(x), build(y), build(z)
    assert merge(a, b).ids() == merge(b, a).ids()
    assert merge(merge(a, b), c).ids() == merge(a, merge(b, c)).ids()
    assert merge(a, a).ids() == a.ids()
    assert merge(a, b).statuses() == merge(b, a).statuses()


@settings(max_examples=100)
@given(ops)
def test_jsonl_round_trip(operations):
    led = build(operations)
    again = Ledger.from_jsonl(led.to_jsonl(), policy="any")
    assert again.ids() == led.ids()
    assert again.label_of == led.label_of
    assert again.to_jsonl() == led.to_jsonl()


def test_signatures():
    pytest.importorskip("cryptography")
    led = Ledger()
    a = led.observe("x", agent="ann")
    sign(led, a.act, bytes(range(32)))
    assert verify(led) == {a.act: True}
    again = Ledger.from_jsonl(led.to_jsonl())
    assert verify(again) == {a.act: True}
    again.sigs[a.act] = {**again.sigs[a.act], "value": again.sigs[a.act]["value"][::-1]}
    assert verify(again) == {a.act: False}
