"""Tool schemas and a session object that lets an LLM agent write Justa records.

Agents never write ``.justa`` text or JSONL. They call tools with JSON
arguments; :class:`AgentSession` checks each call, appends the records and
returns a short result. A rejected call gets an error message the model can
act on, and the session counts rejections so link quality can be reported.

The schemas follow the OpenAI / Ollama / vLLM ``tools`` format.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .engine import Status
from .ledger import Claim, Ledger
from .model import JustaError

_ID = {"type": "string", "description": "A label such as o1, a2 or c3"}
_IDS = {"type": "array", "minItems": 1, "uniqueItems": True, "items": _ID}


def _tool(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": properties,
                "required": required,
            },
        },
    }


TOOLS: list[dict[str, Any]] = [
    _tool(
        "observe",
        "Record something you saw directly (a tool result, a document). Returns its label.",
        {"text": {"type": "string"}, "src": {"type": "string", "description": "Where it was seen"}},
        ["text"],
    ),
    _tool(
        "assume",
        "Record something you take as given without evidence. Returns its label.",
        {"text": {"type": "string"}},
        ["text"],
    ),
    _tool(
        "derive",
        "Record a conclusion and every claim it rests on, and nothing else. Returns its label.",
        {"text": {"type": "string"}, "premises": _IDS, "rule": {"type": "string"}},
        ["text", "premises"],
    ),
    _tool(
        "add_support",
        "Record a second, independent way to reach an existing claim.",
        {"claim": _ID, "premises": _IDS, "rule": {"type": "string"}},
        ["claim", "premises"],
    ),
    _tool(
        "challenge",
        "Say that a claim (rebut) or one inference (undercut) is wrong, because of another claim.",
        {"target": _ID, "with": _ID, "mode": {"type": "string", "enum": ["rebut", "undercut"]}},
        ["target", "with", "mode"],
    ),
    _tool(
        "retract",
        "Withdraw one of your own earlier records.",
        {"target": _ID, "reason": {"type": "string"}},
        ["target"],
    ),
    _tool("status", "Ask whether a claim still holds.", {"claim": _ID}, ["claim"]),
]


@dataclass
class AgentSession:
    """Executes tool calls for one named agent against a shared ledger."""

    ledger: Ledger
    agent: str
    calls: int = 0
    rejected: int = 0
    errors: list[str] = field(default_factory=list)

    def handle(self, name: str, arguments: Mapping[str, Any] | str) -> dict[str, Any]:
        """Run one tool call. Returns ``{"ok": True, ...}`` or ``{"ok": False, "error": ...}``."""
        self.calls += 1
        try:
            args = json.loads(arguments) if isinstance(arguments, str) else dict(arguments)
            if not isinstance(args, dict):
                raise JustaError("arguments must be a JSON object")
            return {"ok": True, **self._dispatch(name, args)}
        except (JustaError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self.rejected += 1
            msg = str(exc) if not isinstance(exc, KeyError) else f"missing argument {exc}"
            self.errors.append(f"{name}: {msg}")
            return {"ok": False, "error": msg}

    def _check_ids(self, *refs: str) -> None:
        for ref in refs:
            if not isinstance(ref, str) or ref not in self.ledger.by_label:
                raise JustaError(f"unknown ID {ref!r}")

    def _dispatch(self, name: str, a: dict[str, Any]) -> dict[str, Any]:
        led, agent = self.ledger, self.agent
        claim: Claim
        if name == "observe":
            claim = led.observe(a["text"], agent=agent, src=a.get("src"))
        elif name == "assume":
            claim = led.assume(a["text"], agent=agent)
        elif name == "derive":
            self._check_ids(*a["premises"])
            claim = led.derive(a["text"], a["premises"], agent=agent, rule=a.get("rule"))
        elif name == "add_support":
            self._check_ids(a["claim"], *a["premises"])
            if a["claim"] in a["premises"]:
                raise JustaError("a claim cannot be its own premise")
            claim = led.support(a["claim"], a["premises"], agent=agent, rule=a.get("rule"))
        elif name == "challenge":
            self._check_ids(a["target"], a["with"])
            if a["mode"] == "rebut":
                claim = led.rebut(a["target"], a["with"], agent=agent)
            elif a["mode"] == "undercut":
                claim = led.undercut(a["target"], a["with"], agent=agent)
            else:
                raise JustaError("mode must be rebut or undercut")
        elif name == "retract":
            self._check_ids(a["target"])
            claim = led.retract(a["target"], agent=agent, reason=a.get("reason"))
        elif name == "status":
            self._check_ids(a["claim"])
            return {"claim": a["claim"], "status": led.status(a["claim"]).value}
        else:
            raise JustaError(f"unknown tool {name!r}")
        return {"id": claim.label}


def snapshot(led: Ledger) -> dict[str, Status]:
    return led.statuses()


def feedback(led: Ledger, before: Mapping[str, Status]) -> list[str]:
    """Messages for an agent about claims whose status changed since ``before``."""
    after = led.statuses()
    msgs = []
    for sid, old in before.items():
        new = after.get(sid, Status.OUT)
        if old is new:
            continue
        label, text = led.name(sid), led.text(sid)
        if old is Status.IN:
            msgs.append(f'{label} no longer holds (now {new.value}): "{text}"')
        elif new is Status.IN:
            msgs.append(f'{label} holds again: "{text}"')
        else:
            msgs.append(f'{label} changed from {old.value} to {new.value}: "{text}"')
    return msgs
