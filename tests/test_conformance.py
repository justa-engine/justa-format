"""Run the language-neutral conformance suite in ``conformance/cases``."""

import json
from pathlib import Path

import pytest

from justa_format import Ledger, Status, validate

CASES = Path(__file__).resolve().parents[1] / "conformance" / "cases"
EXPECTED = sorted(CASES.glob("*.expected.json"))


def load(path: Path, policy: str) -> Ledger:
    text = path.read_text(encoding="utf-8")
    return Ledger.from_text(text, policy=policy) if path.suffix == ".justa" else Ledger.from_jsonl(text, policy=policy)


def test_suite_is_not_empty():
    assert len(EXPECTED) >= 14


@pytest.mark.parametrize("expected_path", EXPECTED, ids=lambda p: p.name.split(".")[0])
def test_case(expected_path):
    spec = json.loads(expected_path.read_text(encoding="utf-8"))
    for policy, statuses in spec["status"].items():
        led = load(CASES / spec["input"], policy)
        assert not [i for i in validate(led) if i.level == "error"]
        got = {label: led.status(label).value for label in statuses}
        assert got == statuses, f"policy {policy}"
        # Every statement not listed must still have a status.
        assert all(isinstance(s, Status) for s in led.statuses().values())
