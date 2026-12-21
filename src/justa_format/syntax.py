"""The ``.justa`` text form: a line-oriented view of a ledger for people and diffs.

Grammar (one record-producing line each; ``#`` at the start of a token begins
a comment)::

    %justa 0.1
    agent NAME
    LABEL statement "TEXT"
    LABEL observed  "TEXT" | REF  @AGENT [src=V] [confidence=N] [prev=REF|none]
    LABEL assumed   "TEXT" | REF  @AGENT [confidence=N] [prev=...]
    LABEL derived   "TEXT"        @AGENT from=REF,REF [rule=V] [confidence=N] [prev=...]
    LABEL supports  REF           @AGENT from=REF,REF [rule=V] [confidence=N] [prev=...]
    LABEL rebuts    REF with=REF  @AGENT [prev=...]
    LABEL undercuts REF with=REF  @AGENT [prev=...]
    LABEL retracts  REF           @AGENT [reason="..."] [prev=...]

A label names the act on its line. Where a statement is expected (``from=``,
``with=``, the target of ``rebuts``) a label of an assert or justify denotes
the statement that act supports. ``REF`` is a label or a full ``sha256:`` ID.

Without ``prev=``, an act's ``prev`` is the previous act by the same agent in
the file. Text and JSONL convert both ways without losing any record.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .engine import DEFAULT_POLICY
from .ledger import Ledger
from .model import (
    ASSERT,
    CHALLENGE,
    FORMAT_VERSION,
    JUSTIFY,
    LABEL_PATTERN,
    RETRACT,
    STATEMENT,
    JustaError,
    assertion,
    challenge,
    head_statement,
    is_id,
    justification,
    retraction,
    statement,
)

_TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|[^\s"=]+="(?:[^"\\]|\\.)*"|\S+')
_BARE_VALUE = re.compile(r'^[^\s"#@][^\s"]*$')
_KINDS = ("statement", "observed", "assumed", "derived", "supports", "rebuts", "undercuts", "retracts")


def _unquote(tok: str, lineno: int) -> str:
    try:
        value = json.loads(tok)
    except json.JSONDecodeError:
        raise JustaError(f"line {lineno}: bad string {tok}") from None
    if not isinstance(value, str):
        raise JustaError(f"line {lineno}: expected a string")
    return value


def _tokens(line: str, lineno: int) -> list[str]:
    out = []
    for tok in _TOKEN.findall(line):
        if tok.startswith("#"):
            break
        out.append(tok)
    return out


def _parse_line(led: Ledger, agents: set[str], last_act: dict[str, str], lineno: int, toks: list[str]) -> None:
    """Parse one record-producing line into ``led``."""
    if len(toks) < 3 or toks[1] not in _KINDS:
        raise JustaError(f"line {lineno}: expected 'LABEL KIND ...'")
    label, kind = toks[0], toks[1]
    if not LABEL_PATTERN.match(label) or is_id(label):
        raise JustaError(f"line {lineno}: invalid label {label!r}")
    if label in led.by_label:
        raise JustaError(f"line {lineno}: label {label!r} already used")

    positional: list[tuple[str, str]] = []
    opts: dict[str, str] = {}
    agent: str | None = None
    for tok in toks[2:]:
        if tok.startswith("@"):
            agent = tok[1:]
        elif tok.startswith('"'):
            positional.append(("text", _unquote(tok, lineno)))
        elif "=" in tok:
            key, _, value = tok.partition("=")
            opts[key] = _unquote(value, lineno) if value.startswith('"') else value
        else:
            positional.append(("ref", tok))

    def ref_id(value: str) -> str:
        if is_id(value):
            return value
        if value not in led.by_label:
            raise JustaError(f"line {lineno}: unknown label {value!r}")
        return led.by_label[value]

    def stmt_ref(value: str) -> str:
        rid = ref_id(value)
        rec = led.records.get(rid)
        if rec is None or rec["type"] == STATEMENT:
            return rid
        head = head_statement(rec)
        if head is None:
            raise JustaError(f"line {lineno}: {value!r} is a {rec['type']}, not a claim")
        return head

    def act_ref(value: str) -> str:
        rid = ref_id(value)
        if led.records.get(rid, {}).get("type") == STATEMENT:
            raise JustaError(f"line {lineno}: {value!r} is a statement, not an act")
        return rid

    def one(what: str) -> tuple[str, str]:
        if len(positional) != 1:
            raise JustaError(f"line {lineno}: {kind} takes exactly one {what}")
        return positional[0]

    known = {"src", "confidence", "prev", "from", "rule", "with", "reason"}
    for key in opts:
        if key not in known:
            raise JustaError(f"line {lineno}: unknown option {key!r}")

    if kind == "statement":
        form, value = one("quoted text")
        if form != "text" or agent or opts:
            raise JustaError(f"line {lineno}: expected 'LABEL statement \"TEXT\"'")
        led.add(statement(value), label=label)
        return

    if agent is None:
        raise JustaError(f"line {lineno}: missing @agent")
    if agent not in agents:
        raise JustaError(f"line {lineno}: agent {agent!r} not declared")

    if "prev" in opts:
        prev = None if opts["prev"] == "none" else act_ref(opts["prev"])
    else:
        prev = last_act.get(agent)
    conf: float | None = None
    if "confidence" in opts:
        try:
            conf = float(opts["confidence"])
        except ValueError:
            raise JustaError(f"line {lineno}: confidence must be a number") from None
        if conf.is_integer():
            conf = int(conf)

    def premises() -> list[str]:
        if "from" not in opts or not opts["from"]:
            raise JustaError(f"line {lineno}: {kind} needs from=...")
        return [stmt_ref(p) for p in opts["from"].split(",") if p]

    rec: dict[str, Any]
    if kind in ("observed", "assumed"):
        form, value = one("quoted text or reference")
        stmt = led.add(statement(value)) if form == "text" else stmt_ref(value)
        rec = assertion(stmt, kind, agent, src=opts.get("src"), confidence=conf, prev=prev)
    elif kind in ("derived", "supports"):
        form, value = one("quoted text" if kind == "derived" else "reference")
        if (kind == "derived") != (form == "text"):
            raise JustaError(f"line {lineno}: 'derived' takes text, 'supports' takes a reference")
        stmt = led.add(statement(value)) if form == "text" else stmt_ref(value)
        prem = premises()
        if stmt in prem:
            raise JustaError(f"line {lineno}: a claim cannot be its own premise")
        rec = justification(stmt, prem, agent, rule=opts.get("rule"), confidence=conf, prev=prev)
    elif kind in ("rebuts", "undercuts"):
        form, value = one("reference")
        if form != "ref" or "with" not in opts:
            raise JustaError(f"line {lineno}: expected 'LABEL {kind} REF with=REF @agent'")
        if kind == "rebuts":
            target = stmt_ref(value)
        else:
            target = act_ref(value)
            if led.records.get(target, {}).get("type") not in (None, JUSTIFY):
                raise JustaError(f"line {lineno}: undercuts must target a justification")
        rec = challenge(target, stmt_ref(opts["with"]), "rebut" if kind == "rebuts" else "undercut", agent, prev=prev)
    else:  # retracts
        form, value = one("reference")
        if form != "ref":
            raise JustaError(f"line {lineno}: expected 'LABEL retracts REF @agent'")
        rec = retraction(act_ref(value), agent, reason=opts.get("reason"), prev=prev)

    try:
        rid = led.add(rec, label=label)
    except JustaError as exc:
        raise JustaError(f"line {lineno}: {exc}") from None
    if led.label_of.get(rid) != label:
        raise JustaError(f"line {lineno}: duplicate of {led.label_of.get(rid)}")
    last_act[agent] = rid


def loads(text: str, *, policy: str = DEFAULT_POLICY) -> Ledger:
    """Parse ``.justa`` text into a ledger."""
    led = Ledger(policy=policy)
    agents: set[str] = set()
    last_act: dict[str, str] = {}
    seen_header = False

    for lineno, raw in enumerate(text.splitlines(), 1):
        toks = _tokens(raw, lineno)
        if not toks:
            continue
        if not seen_header:
            if toks[0] != "%justa" or len(toks) != 2:
                raise JustaError(f"line {lineno}: file must start with '%justa {FORMAT_VERSION}'")
            if toks[1] != FORMAT_VERSION:
                raise JustaError(f"line {lineno}: unsupported version {toks[1]}")
            seen_header = True
            continue
        if toks[0] == "agent":
            if len(toks) != 2:
                raise JustaError(f"line {lineno}: expected 'agent NAME'")
            agents.add(toks[1])
            continue
        _parse_line(led, agents, last_act, lineno, toks)

    if not seen_header:
        raise JustaError(f"empty file: expected '%justa {FORMAT_VERSION}'")
    return led


def _value(v: Any) -> str:
    if isinstance(v, float) or isinstance(v, int):
        from .model import canonical_json

        return canonical_json(v)
    s = str(v)
    return s if _BARE_VALUE.match(s) else json.dumps(s, ensure_ascii=False)


def dumps(led: Ledger) -> str:
    """Write a ledger as ``.justa`` text. Loading the result gives the same record set."""
    out = [f"%justa {FORMAT_VERSION}"]
    out += [f"agent {a}" for a in led.agents()]
    out.append("")

    used: set[str] = set()
    names: dict[str, str] = {}  # act or bare-statement ID -> label written
    stmt_name: dict[str, str] = {}  # statement ID -> label that denotes it
    last_act: dict[str, str] = {}
    counters: dict[str, int] = {}

    def fresh(prefix: str, wanted: str | None) -> str:
        if wanted and wanted not in used and not is_id(wanted):
            used.add(wanted)
            return wanted
        n = counters.get(prefix, 0)
        while True:
            n += 1
            cand = f"{prefix}{n}"
            if cand not in used and cand not in led.by_label:
                counters[prefix] = n
                used.add(cand)
                return cand

    def stmt_token(sid: str) -> str:
        if sid in stmt_name:
            return stmt_name[sid]
        rec = led.records.get(sid)
        if rec is None:
            return sid
        label = fresh("s", led.label_of.get(sid))
        out.append(f"{label} statement {json.dumps(rec['text'], ensure_ascii=False)}")
        names[sid] = stmt_name[sid] = label
        return label

    def act_token(aid: str) -> str:
        return names.get(aid, aid)

    for rid, rec in led.records.items():
        rtype = rec["type"]
        if rtype == STATEMENT:
            continue
        agent = rec["agent"]
        # Make sure every statement this line needs is already named.
        if rtype == JUSTIFY:
            prem = ",".join(sorted(stmt_token(p) for p in rec["premises"]))
        if rtype == CHALLENGE:
            with_ = stmt_token(rec["with"])
            target = stmt_token(rec["target"]) if rec["mode"] == "rebut" else act_token(rec["target"])

        prefix = {ASSERT: rec.get("basis", "o")[:1], JUSTIFY: "c", CHALLENGE: "x", RETRACT: "r"}[rtype]
        label = fresh(prefix, led.label_of.get(rid))
        parts = [label]
        if rtype == ASSERT:
            sid = rec["stmt"]
            body = json.dumps(led.records[sid]["text"], ensure_ascii=False) if sid in led.records else sid
            parts += [rec["basis"], body, f"@{agent}"]
            if rec.get("src") is not None:
                parts.append(f"src={_value(rec['src'])}")
        elif rtype == JUSTIFY:
            sid = rec["concl"]
            if sid in stmt_name or sid not in led.records:
                parts += ["supports", stmt_name.get(sid, sid)]
            else:
                parts += ["derived", json.dumps(led.records[sid]["text"], ensure_ascii=False)]
            parts += [f"@{agent}", f"from={prem}"]
            if rec.get("rule") is not None:
                parts.append(f"rule={_value(rec['rule'])}")
        elif rtype == CHALLENGE:
            parts += ["rebuts" if rec["mode"] == "rebut" else "undercuts", target, f"with={with_}", f"@{agent}"]
        else:
            parts += ["retracts", act_token(rec["target"]), f"@{agent}"]
            if rec.get("reason") is not None:
                parts.append(f"reason={json.dumps(rec['reason'], ensure_ascii=False)}")
        if rec.get("confidence") is not None:
            parts.append(f"confidence={_value(rec['confidence'])}")
        prev = rec.get("prev")
        if prev != last_act.get(agent):
            parts.append(f"prev={'none' if prev is None else act_token(prev)}")
        out.append(" ".join(parts))

        names[rid] = label
        head = head_statement(rec)
        if head is not None and head not in stmt_name:
            stmt_name[head] = label
        last_act[agent] = rid

    for sid, rec in led.records.items():
        if rec["type"] == STATEMENT and sid not in stmt_name:
            stmt_token(sid)
    return "\n".join(out) + "\n"
