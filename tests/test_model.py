import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from justa_format.model import (
    JustaError,
    _es6_number,
    canonical_json,
    check_shape,
    justification,
    normalise,
    record_id,
    statement,
)


@pytest.mark.parametrize(
    "x, expected",
    [
        (0.0, "0"),
        (-0.0, "0"),
        (1.0, "1"),
        (0.87, "0.87"),
        (100.0, "100"),
        (1e21, "1e+21"),
        (1e20, "100000000000000000000"),
        (1e-7, "1e-7"),
        (0.000001, "0.000001"),
        (1.5e-7, "1.5e-7"),
        (123456789012.5, "123456789012.5"),
        (-2.5, "-2.5"),
        (4.5e300, "4.5e+300"),
        (5e-324, "5e-324"),
    ],
)
def test_es6_numbers(x, expected):
    assert _es6_number(x) == expected


@given(st.floats(allow_nan=False, allow_infinity=False))
def test_es6_number_round_trips(x):
    assert float(_es6_number(x)) == x or (x == 0 and _es6_number(x) == "0")


def test_nan_rejected():
    with pytest.raises(JustaError):
        canonical_json(math.nan)


def test_rfc8785_key_order_and_escapes():
    # Keys sort by UTF-16 code units; only required characters are escaped.
    value = {"\u20ac": "Euro", "\r": "CR", "1": "One", "\u0080": "ctl", "\U0001f600": "smile", "\u00f6": "o"}
    assert (
        canonical_json(value)
        == '{"\\r":"CR","1":"One","\u0080":"ctl","\u00f6":"o","\u20ac":"Euro","\U0001f600":"smile"}'
    )
    # U+1F600 is D83D DE00 in UTF-16, so it sorts before U+FB33 although its code point is larger.
    assert canonical_json({"\ufb33": 1, "\U0001f600": 2}) == '{"\U0001f600":2,"\ufb33":1}'
    assert canonical_json({"b": [1, True, None], "a": "x\ny"}) == '{"a":"x\\ny","b":[1,true,null]}'


def test_id_ignores_whitespace_nfc_and_unhashed_fields():
    a = record_id({"type": "statement", "text": "caf\u00e9  is   open"})
    b = record_id({"type": "statement", "text": " cafe\u0301 is open\n", "label": "s9", "id": "whatever"})
    assert a == b
    assert a.startswith("sha256:") and len(a) == 7 + 64


def test_premise_order_and_duplicates_do_not_change_id():
    s = record_id(statement("c"))
    p, q = record_id(statement("p")), record_id(statement("q"))
    assert record_id(justification(s, [p, q], "ann")) == record_id(justification(s, [q, p, q], "ann"))


def test_premises_not_part_of_statement_id():
    # Two agents supporting a claim differently refer to the same statement.
    assert record_id(statement("the model beats the baseline")) == record_id(
        normalise({"type": "statement", "text": "the model beats the baseline"})
    )


@pytest.mark.parametrize(
    "rec, fragment",
    [
        ({"type": "nope"}, "unknown record type"),
        ({"type": "statement"}, "missing field 'text'"),
        ({"type": "statement", "text": "   "}, "must not be empty"),
        ({"type": "assert", "stmt": "x", "basis": "guessed", "agent": "a"}, "basis"),
        ({"type": "challenge", "target": "x", "with": "y", "mode": "punch", "agent": "a"}, "mode"),
        ({"type": "justify", "concl": "x", "premises": [], "agent": "a"}, "must not be empty"),
        ({"type": "assert", "stmt": "x", "basis": "observed", "agent": "a", "confidence": 1.5}, "between 0 and 1"),
        ({"type": "assert", "stmt": "x", "basis": "observed", "agent": "a", "colour": "red"}, "unknown field"),
        ({"type": "retract", "target": 3, "agent": "a"}, "wrong type"),
    ],
)
def test_shape_problems(rec, fragment):
    assert any(fragment in p for p in check_shape(rec))
