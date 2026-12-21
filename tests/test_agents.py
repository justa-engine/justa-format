import json

from justa_format import Ledger
from justa_format.agents import TOOLS, AgentSession, feedback


def test_tool_schemas_are_valid_json_schema_shapes():
    names = {t["function"]["name"] for t in TOOLS}
    assert names == {"observe", "assume", "derive", "add_support", "challenge", "retract", "status"}
    json.dumps(TOOLS)


def test_two_agents_and_feedback():
    led = Ledger()
    planner, checker = AgentSession(led, "planner"), AgentSession(led, "checker")
    assert planner.handle("observe", {"text": "accuracy 0.87"}) == {"ok": True, "id": "o1"}
    assert planner.handle("assume", '{"text": "nulls dropped"}')["id"] == "a1"
    assert planner.handle("derive", {"text": "clean accuracy 0.87", "premises": ["o1", "a1"]})["id"] == "c1"
    before = led.statuses()
    checker.handle("observe", {"text": "nulls are imputed"})
    assert checker.handle("challenge", {"target": "a1", "with": "o2", "mode": "rebut"})["ok"]
    msgs = feedback(led, before)
    assert any(m.startswith("c1 no longer holds") for m in msgs)
    assert planner.handle("status", {"claim": "c1"}) == {"ok": True, "claim": "c1", "status": "OUT"}


def test_rejections_are_counted():
    led = Ledger()
    s = AgentSession(led, "a")
    s.handle("observe", {"text": "x"})
    assert not s.handle("derive", {"text": "y", "premises": ["o9"]})["ok"]
    assert not s.handle("add_support", {"claim": "o1", "premises": ["o1"]})["ok"]
    assert not s.handle("derive", {"text": "y"})["ok"]
    assert not s.handle("teleport", {})["ok"]
    assert not s.handle("derive", "{not json")["ok"]
    assert s.rejected == 5 and s.calls == 6


def test_cannot_retract_others():
    led = Ledger()
    AgentSession(led, "a").handle("assume", {"text": "x"})
    result = AgentSession(led, "b").handle("retract", {"target": "a1"})
    assert not result["ok"] and "challenge" in result["error"]
