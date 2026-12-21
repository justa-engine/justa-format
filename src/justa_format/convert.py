"""Importers and exporters.

Import
    ATIF trajectories. Each tool observation becomes an ``observed`` statement
    anchored with ``src=atif:<session>#<step>``. Justa records carried in an
    ``extra.justa`` list (at the top level or on any step) are imported as is.

Export
    W3C PROV-JSON and AIF (Argument Interchange Format, AIFdb JSON flavour).

The ATIF reader is tolerant: it reads the fields named below and ignores the
rest, so it keeps working as the ATIF RFC evolves.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from .engine import Status
from .ledger import Ledger
from .model import ASSERT, CHALLENGE, JUSTIFY, RETRACT, STATEMENT, fold, short_id

MAX_OBSERVATION_CHARS = 500

# ---------------------------------------------------------------------------
# ATIF
# ---------------------------------------------------------------------------


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [c.get("text", "") if isinstance(c, Mapping) else str(c) for c in content]
        return " ".join(p for p in parts if p)
    if content is None:
        return ""
    return json.dumps(content, ensure_ascii=False, sort_keys=True)


def from_atif(trajectory: Mapping[str, Any], *, agent: str | None = None, ledger: Ledger | None = None) -> Ledger:
    """Build a ledger from one ATIF trajectory.

    Fields read: ``session_id``, ``agent.name``, ``extra.justa``, and per step
    ``step_id``, ``source``, ``observation.results[].content`` and
    ``extra.justa``.
    """
    led = ledger if ledger is not None else Ledger()
    session = str(trajectory.get("session_id") or "session")
    agent_info = trajectory.get("agent") or {}
    name = agent or (agent_info.get("name") if isinstance(agent_info, Mapping) else None) or "agent"
    name = fold(str(name)).replace(" ", "_")

    def carried(obj: Mapping[str, Any]) -> None:
        extra = obj.get("extra")
        if isinstance(extra, Mapping) and isinstance(extra.get("justa"), list):
            for rec in extra["justa"]:
                led.add(rec)

    carried(trajectory)
    for idx, step in enumerate(trajectory.get("steps") or []):
        if not isinstance(step, Mapping):
            continue
        step_id = step.get("step_id", idx + 1)
        obs = step.get("observation")
        results = obs.get("results") if isinstance(obs, Mapping) else None
        for k, res in enumerate(results or []):
            text = fold(_content_text(res.get("content") if isinstance(res, Mapping) else res))
            if not text:
                continue
            if len(text) > MAX_OBSERVATION_CHARS:
                text = text[: MAX_OBSERVATION_CHARS - 1] + "…"
            src = f"atif:{session}#{step_id}" + (f".{k + 1}" if len(results) > 1 else "")
            led.observe(text, agent=name, src=src)
        carried(step)
    return led


def to_atif_extra(led: Ledger) -> dict[str, Any]:
    """The ``extra`` payload that carries a ledger inside an ATIF file."""
    return {"justa": [json.loads(line) for line in led.to_jsonl().splitlines()]}


# ---------------------------------------------------------------------------
# PROV-JSON
# ---------------------------------------------------------------------------


def to_prov(led: Ledger) -> dict[str, Any]:
    """Export as W3C PROV-JSON.

    Statements are entities carrying their status, agents are agents, and each
    act is an activity. Justifications use their premises and generate their
    conclusion.
    """
    status = led.statuses()
    doc: dict[str, Any] = {
        "prefix": {"justa": "https://github.com/justa-engine/justa-format#", "j": "urn:justa:"},
        "entity": {},
        "agent": {},
        "activity": {},
        "used": {},
        "wasGeneratedBy": {},
        "wasAssociatedWith": {},
        "wasInvalidatedBy": {},
    }
    q = lambda rid: "j:" + rid.replace(":", "_")  # noqa: E731
    n = 0

    def rel(kind: str, body: dict[str, Any]) -> None:
        nonlocal n
        n += 1
        doc[kind][f"_:r{n}"] = body

    for rid, rec in led.records.items():
        if rec["type"] == STATEMENT:
            doc["entity"][q(rid)] = {
                "prov:label": rec["text"],
                "justa:status": status.get(rid, Status.OUT).value,
                "justa:label": led.name(rid),
            }
            continue
        agent = "j:agent_" + rec["agent"]
        doc["agent"].setdefault(agent, {"prov:label": rec["agent"]})
        act = {"prov:type": f"justa:{rec['type']}", "justa:label": led.name(rid)}
        for key in ("basis", "src", "rule", "mode", "reason", "confidence"):
            if key in rec:
                act[f"justa:{key}"] = rec[key]
        if rid in led.result().retracted:
            act["justa:retracted"] = True
        doc["activity"][q(rid)] = act
        rel("wasAssociatedWith", {"prov:activity": q(rid), "prov:agent": agent})
        if rec["type"] == ASSERT:
            rel("wasGeneratedBy", {"prov:entity": q(rec["stmt"]), "prov:activity": q(rid)})
        elif rec["type"] == JUSTIFY:
            rel("wasGeneratedBy", {"prov:entity": q(rec["concl"]), "prov:activity": q(rid)})
            for p in rec["premises"]:
                rel("used", {"prov:activity": q(rid), "prov:entity": q(p)})
        elif rec["type"] == CHALLENGE:
            rel("used", {"prov:activity": q(rid), "prov:entity": q(rec["with"])})
            if rec["mode"] == "rebut":
                rel("wasInvalidatedBy", {"prov:entity": q(rec["target"]), "prov:activity": q(rid)})
        elif rec["type"] == RETRACT:
            act["justa:target"] = q(rec["target"])
    return {k: v for k, v in doc.items() if v}


# ---------------------------------------------------------------------------
# AIF
# ---------------------------------------------------------------------------


def to_aif(led: Ledger) -> dict[str, Any]:
    """Export as AIF JSON: I-nodes for statements, RA-nodes for live
    justifications and CA-nodes for live challenges. Retracted acts and
    assertions are omitted; statuses go in a ``justa`` side table."""
    res = led.result()
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    node_id: dict[str, str] = {}

    def node(rid: str, text: str, ntype: str) -> str:
        if rid not in node_id:
            node_id[rid] = str(len(nodes) + 1)
            nodes.append({"nodeID": node_id[rid], "text": text, "type": ntype})
        return node_id[rid]

    def edge(a: str, b: str) -> None:
        edges.append({"edgeID": str(len(edges) + 1), "fromID": a, "toID": b})

    for rid, rec in led.records.items():
        if rec["type"] == STATEMENT:
            node(rid, rec["text"], "I")
    for rid, rec in led.records.items():
        if rid in res.retracted or rec["type"] not in (JUSTIFY, CHALLENGE):
            continue
        if rec["type"] == JUSTIFY:
            ra = node(rid, rec.get("rule") or "Default Inference", "RA")
            for p in rec["premises"]:
                edge(node(p, led.text(p), "I"), ra)
            edge(ra, node(rec["concl"], led.text(rec["concl"]), "I"))
    for rid, rec in led.records.items():
        if rid in res.retracted or rec["type"] != CHALLENGE:
            continue
        ca = node(rid, "Default Conflict", "CA")
        edge(node(rec["with"], led.text(rec["with"]), "I"), ca)
        target = rec["target"]
        if target not in node_id:
            target_rec = led.records.get(target)
            if target_rec is not None and target_rec["type"] == JUSTIFY:
                continue  # undercut of a retracted justification
            node(target, led.text(target), "I")
        edge(ca, node_id[target])
    return {
        "nodes": nodes,
        "edges": edges,
        "locutions": [],
        "justa": {
            "policy": res.policy,
            "status": {node_id[s]: st.value for s, st in res.statuses.items() if s in node_id},
            "ids": {v: short_id(k) for k, v in node_id.items()},
        },
    }
