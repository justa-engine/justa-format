import json

from justa_format import Ledger, Status
from justa_format.convert import from_atif, to_aif, to_atif_extra, to_prov

from .test_engine import example

TRAJECTORY = {
    "schema_version": "ATIF-v1.2",
    "session_id": "run42",
    "agent": {"name": "planner", "version": "0.1", "model_name": "local-8b"},
    "steps": [
        {"step_id": 1, "source": "user", "message": "Evaluate the model."},
        {
            "step_id": 7,
            "source": "agent",
            "tool_calls": [{"tool_call_id": "t1", "function_name": "run_eval", "arguments": {}}],
            "observation": {"results": [{"source_call_id": "t1", "content": "accuracy   0.87"}]},
        },
        {
            "step_id": 9,
            "source": "agent",
            "observation": {"results": [{"content": [{"type": "text", "text": "baseline 0.81"}]}, {"content": ""}]},
        },
    ],
}


def test_atif_observations_become_anchored_records():
    led = from_atif(TRAJECTORY)
    asserts = [r for r in led.records.values() if r["type"] == "assert"]
    assert [(led.text(r["stmt"]), r["src"], r["agent"]) for r in asserts] == [
        ("accuracy 0.87", "atif:run42#7", "planner"),
        ("baseline 0.81", "atif:run42#9.1", "planner"),
    ]


def test_justa_records_travel_inside_atif():
    led, h = example()
    traj = dict(TRAJECTORY, extra=to_atif_extra(led))
    imported = from_atif(traj)
    assert led.ids() <= imported.ids()
    assert imported.status(h["c2"].stmt) is Status.OUT


def test_prov_export():
    led, h = example()
    doc = to_prov(led)
    ent = doc["entity"]["j:" + h["c2"].stmt.replace(":", "_")]
    assert ent["justa:status"] == "OUT"
    assert "j:agent_checker" in doc["agent"]
    assert any(r["prov:entity"].endswith(h["a1"].stmt[7:]) for r in doc["wasInvalidatedBy"].values())
    json.dumps(doc)


def test_aif_export():
    led, h = example()
    doc = to_aif(led)
    types = [n["type"] for n in doc["nodes"]]
    assert types.count("RA") == 2 and types.count("CA") == 1 and types.count("I") == 6
    ids = {n["nodeID"] for n in doc["nodes"]}
    assert all(e["fromID"] in ids and e["toID"] in ids for e in doc["edges"])
    assert sorted(doc["justa"]["status"].values()).count("OUT") == 3


def test_aif_skips_retracted():
    led = Ledger()
    o = led.observe("x", agent="a")
    c = led.derive("y", [o], agent="a")
    led.retract(c, agent="a")
    assert [n["type"] for n in to_aif(led)["nodes"]] == ["I", "I"]
