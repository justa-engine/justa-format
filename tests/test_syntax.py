from pathlib import Path

import pytest
from hypothesis import given, settings

from justa_format import JustaError, Ledger, loads

from .strategies import build, ops

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = (ROOT / "examples" / "eval-check.justa").read_text(encoding="utf-8")


def test_example_parses_and_round_trips():
    led = loads(EXAMPLE)
    assert len(led) == 13
    text = led.to_text()
    again = loads(text)
    assert again.ids() == led.ids()
    assert again.to_text() == text
    assert Ledger.from_jsonl(led.to_jsonl()).to_text() == text


def test_text_matches_api():
    from .test_engine import example

    api, _ = example()
    assert loads(EXAMPLE).ids() == api.ids()


@settings(max_examples=150)
@given(ops)
def test_text_round_trip_preserves_records(operations):
    led = build(operations)
    text = led.to_text()
    again = loads(text, policy="any")
    assert again.ids() == led.ids()
    assert again.statuses() == led.statuses()
    assert loads(again.to_text(), policy="any").ids() == led.ids()


def test_forks_and_gaps_survive_text():
    led = Ledger()
    s = led.add({"type": "statement", "text": "x"})
    led.add({"type": "assert", "stmt": s, "basis": "observed", "agent": "ann"})
    led.add({"type": "assert", "stmt": s, "basis": "assumed", "agent": "ann"})  # second chain start: a fork
    led.add({"type": "assert", "stmt": s, "basis": "assumed", "agent": "ann", "prev": "sha256:" + "0" * 64})
    text = led.to_text()
    assert "prev=none" in text and "prev=sha256:" in text
    assert loads(text).ids() == led.ids()


def test_quoting_and_comments():
    led = loads(
        '%justa 0.1\nagent a\n# comment\no1 observed "say \\"hi\\"" @a src="two words" # trailing\n'
        'r1 retracts o1 @a reason="a = b"\n'
    )
    rec = next(r for r in led.records.values() if r["type"] == "assert")
    assert rec["src"] == "two words"
    assert led.text(rec["stmt"]) == 'say "hi"'
    assert loads(led.to_text()).ids() == led.ids()


@pytest.mark.parametrize(
    "body, message",
    [
        ('o1 observed "x" @a\n', "file must start"),
        ("%justa 9.9\n", "unsupported version"),
        ('%justa 0.1\no1 observed "x" @a\n', "not declared"),
        ('%justa 0.1\nagent a\no1 observed "x"\n', "missing @agent"),
        ('%justa 0.1\nagent a\nc1 derived "x" @a from=o9\n', "unknown label"),
        ('%justa 0.1\nagent a\no1 observed "x" @a\no1 observed "y" @a\n', "already used"),
        ('%justa 0.1\nagent a\no1 observed "x" @a\nc1 derived "x" @a from=o1\n', "own premise"),
        ('%justa 0.1\nagent a\no1 observed "x" @a colour=red\n', "unknown option"),
        ('%justa 0.1\nagent a\no1 observed "x" @a\nx1 undercuts o1 with=o1 @a\n', "justification"),
        ('%justa 0.1\nagent a\no1 frobs "x" @a\n', "LABEL KIND"),
        ("", "empty file"),
    ],
)
def test_parse_errors(body, message):
    with pytest.raises(JustaError, match=message):
        loads(body)
