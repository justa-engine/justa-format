from justa_format import Ledger, validate


def codes(led):
    return {i.code for i in validate(led)}


def test_clean_ledger_has_no_issues():
    led = Ledger()
    o = led.observe("x", agent="ann")
    led.derive("y", [o], agent="ann")
    assert validate(led) == []


def test_dangling_and_wrong_type_references():
    led = Ledger()
    o = led.observe("x", agent="ann")
    led.add({"type": "justify", "concl": o.act, "premises": [o.stmt], "agent": "ann"})
    led.add({"type": "retract", "target": "sha256:" + "1" * 64, "agent": "ann"})
    led.add({"type": "retract", "target": o.stmt, "agent": "ann"})
    found = codes(led)
    assert {"not-a-statement", "dangling-target", "retract-statement"} <= found


def test_chain_issues():
    led = Ledger()
    s = led.add({"type": "statement", "text": "x"})
    first = led.add({"type": "assert", "stmt": s, "basis": "observed", "agent": "ann"})
    led.add({"type": "assert", "stmt": s, "basis": "assumed", "agent": "ann"})
    led.add({"type": "assert", "stmt": s, "basis": "observed", "agent": "bo", "prev": first})
    led.add({"type": "assert", "stmt": s, "basis": "assumed", "agent": "bo", "prev": "sha256:" + "2" * 64})
    assert {"chain-fork", "chain-agent", "chain-gap"} <= codes(led)


def test_foreign_retract_warning_mentions_policy():
    led = Ledger(policy="any")
    a = led.assume("x", agent="ann")
    led.retract(a, agent="bo")
    (issue,) = validate(led, policy="author-only")
    assert issue.code == "foreign-retract" and "ignored" in issue.message
    (issue,) = validate(led, policy="any")
    assert "honoured" in issue.message


def test_self_premise_error():
    led = Ledger()
    s = led.add({"type": "statement", "text": "x"})
    led.add({"type": "justify", "concl": s, "premises": [s], "agent": "ann"})
    assert "self-premise" in codes(led)
