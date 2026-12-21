"""The ledger: an append-only set of records keyed by content ID.

Merging is set union, so merge order and duplicates never matter. Labels such
as ``c1`` are presentation only: they are stored next to a record, never
hashed, and renamed on collision when ledgers are merged.
"""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any

from . import engine
from .engine import DEFAULT_POLICY, Status
from .model import (
    ACT_TYPES,
    ASSERT,
    CHALLENGE,
    JUSTIFY,
    LABEL_PATTERN,
    RETRACT,
    STATEMENT,
    JustaError,
    assertion,
    canonical_json,
    challenge,
    check_shape,
    head_statement,
    is_id,
    justification,
    normalise,
    record_id,
    retraction,
    short_id,
    statement,
)


@dataclass(frozen=True)
class Claim:
    """Handle returned when an act is appended.

    ``stmt`` is the statement the act concerns (``None`` for challenges and
    retractions), ``act`` the act itself and ``label`` its display name.
    """

    stmt: str | None
    act: str
    label: str

    def __str__(self) -> str:
        return self.label


Ref = Claim | str

_PREFIX = {"observed": "o", "assumed": "a", JUSTIFY: "c", CHALLENGE: "x", RETRACT: "r", STATEMENT: "s"}


class Ledger:
    """An append-only, mergeable set of Justa records."""

    def __init__(self, records: Iterable[Mapping[str, Any]] = (), *, policy: str = DEFAULT_POLICY) -> None:
        if policy not in engine.POLICIES:
            raise ValueError(f"unknown policy {policy!r}")
        self.policy = policy
        self.records: dict[str, dict[str, Any]] = {}
        self.label_of: dict[str, str] = {}
        self.by_label: dict[str, str] = {}
        self.sigs: dict[str, dict[str, str]] = {}
        self._tips: dict[str, str] = {}
        self._result: engine.Result | None = None
        for rec in records:
            self.add(rec)

    # -- basic set operations ------------------------------------------------

    def __len__(self) -> int:
        return len(self.records)

    def __iter__(self) -> Iterator[str]:
        return iter(self.records)

    def __contains__(self, rid: object) -> bool:
        return rid in self.records

    def ids(self) -> set[str]:
        return set(self.records)

    def add(self, record: Mapping[str, Any], *, label: str | None = None) -> str:
        """Add a complete record (with ``prev`` already set). Idempotent.

        ``record`` may carry ``id``, ``label`` and ``sig`` fields; ``id`` is
        checked against the content hash.
        """
        problems = check_shape(record)
        if problems:
            raise JustaError("; ".join(problems))
        rec = normalise(record)
        rid = record_id(rec)
        if record.get("id") is not None and record["id"] != rid:
            raise JustaError(f"id {record['id']} does not match content hash {rid}")
        label = label or record.get("label")
        if rid not in self.records:
            self.records[rid] = rec
            self._result = None
            if rec["type"] in ACT_TYPES:
                self._tips[rec["agent"]] = rid
            if label:
                self._set_label(rid, label)
        elif label and rid not in self.label_of:
            self._set_label(rid, label)
        if isinstance(record.get("sig"), Mapping) and rid not in self.sigs:
            self.sigs[rid] = dict(record["sig"])
        return rid

    def _set_label(self, rid: str, label: str) -> str:
        if not LABEL_PATTERN.match(label):
            raise JustaError(f"invalid label {label!r}")
        base, n = label, 1
        while label in self.by_label and self.by_label[label] != rid:
            n += 1
            label = f"{base}.{n}"
        self.label_of[rid] = label
        self.by_label[label] = rid
        return label

    def _fresh_label(self, prefix: str) -> str:
        n = 1
        while f"{prefix}{n}" in self.by_label:
            n += 1
        return f"{prefix}{n}"

    def merge(self, *others: Ledger) -> Ledger:
        """Return a new ledger holding the union of this one and ``others``."""
        out = Ledger(policy=self.policy)
        for led in (self, *others):
            for rid, rec in led.records.items():
                out.add({**rec, "sig": led.sigs.get(rid)}, label=led.label_of.get(rid))
        return out

    def __or__(self, other: Ledger) -> Ledger:
        return self.merge(other)

    # -- appending acts ------------------------------------------------------

    def _append(self, rec: dict[str, Any], label: str | None, prefix: str) -> Claim:
        if rec.get("prev") is None and rec["agent"] in self._tips:
            rec = normalise({**rec, "prev": self._tips[rec["agent"]]})
        rid = record_id(rec)
        if rid in self.records:
            return Claim(head_statement(rec), rid, self.name(rid))
        self.add(rec, label=label or self._fresh_label(prefix))
        return Claim(head_statement(rec), rid, self.label_of[rid])

    def _statement(self, text: str) -> str:
        return self.add(statement(text))

    def observe(
        self,
        text: str,
        *,
        agent: str,
        src: str | None = None,
        label: str | None = None,
        confidence: float | None = None,
    ) -> Claim:
        """Record that ``agent`` observed ``text`` (optionally from ``src``)."""
        stmt = self._statement(text)
        return self._append(assertion(stmt, "observed", agent, src=src, confidence=confidence), label, "o")

    def assume(self, text: str, *, agent: str, label: str | None = None, confidence: float | None = None) -> Claim:
        """Record that ``agent`` assumes ``text`` without evidence."""
        stmt = self._statement(text)
        return self._append(assertion(stmt, "assumed", agent, confidence=confidence), label, "a")

    def derive(
        self,
        text: str,
        premises: Iterable[Ref],
        *,
        agent: str,
        rule: str | None = None,
        label: str | None = None,
        confidence: float | None = None,
    ) -> Claim:
        """Record that ``premises`` support the conclusion ``text``."""
        stmt = self._statement(text)
        prem = [self.statement_of(p) for p in premises]
        if stmt in prem:
            raise JustaError("a claim cannot be its own premise")
        return self._append(justification(stmt, prem, agent, rule=rule, confidence=confidence), label, "c")

    def support(
        self,
        claim: Ref,
        premises: Iterable[Ref],
        *,
        agent: str,
        rule: str | None = None,
        label: str | None = None,
        confidence: float | None = None,
    ) -> Claim:
        """Add a further, independent justification for an existing statement."""
        stmt = self.statement_of(claim)
        prem = [self.statement_of(p) for p in premises]
        if stmt in prem:
            raise JustaError("a claim cannot be its own premise")
        return self._append(justification(stmt, prem, agent, rule=rule, confidence=confidence), label, "c")

    def rebut(self, target: Ref, with_: Ref, *, agent: str, label: str | None = None) -> Claim:
        """``with_`` counts against the statement ``target``."""
        rec = challenge(self.statement_of(target), self.statement_of(with_), "rebut", agent)
        return self._append(rec, label, "x")

    def undercut(self, justification_: Ref, with_: Ref, *, agent: str, label: str | None = None) -> Claim:
        """``with_`` counts against one justification (the inference, not its conclusion)."""
        act = self.act_of(justification_)
        if self.records.get(act, {}).get("type") != JUSTIFY:
            raise JustaError("undercut must target a justification")
        rec = challenge(act, self.statement_of(with_), "undercut", agent)
        return self._append(rec, label, "x")

    def retract(self, target: Ref, *, agent: str, reason: str | None = None, label: str | None = None) -> Claim:
        """Withdraw one of ``agent``'s own acts."""
        act = self.act_of(target)
        if act in self.records and self.records[act].get("agent") != agent and self.policy == "author-only":
            raise JustaError(
                f"{agent} cannot retract an act by {self.records[act].get('agent')}; file a challenge instead"
            )
        return self._append(retraction(act, agent, reason=reason), label, "r")

    # -- resolving references ------------------------------------------------

    def resolve(self, ref: Ref) -> str:
        """Turn a Claim, label, full ID or unique short ID prefix into an ID."""
        if isinstance(ref, Claim):
            return ref.act
        if ref in self.by_label:
            return self.by_label[ref]
        if is_id(ref):
            return ref
        hexpart = ref[7:] if ref.startswith("sha256:") else ref
        if re.fullmatch(r"[0-9a-f]{6,64}", hexpart):
            hits = [rid for rid in self.records if rid[7:].startswith(hexpart)]
            if len(hits) == 1:
                return hits[0]
            if len(hits) > 1:
                raise JustaError(f"short ID {ref!r} is ambiguous")
        raise JustaError(f"unknown reference {ref!r}")

    def statement_of(self, ref: Ref) -> str:
        """The statement a reference denotes (an assert or justify maps to its statement)."""
        if isinstance(ref, Claim):
            if ref.stmt is None:
                raise JustaError(f"{ref.label} is not a claim")
            return ref.stmt
        rid = self.resolve(ref)
        rec = self.records.get(rid)
        if rec is None:
            return rid
        if rec["type"] == STATEMENT:
            return rid
        head = head_statement(rec)
        if head is None:
            raise JustaError(f"{ref} is a {rec['type']}, not a claim")
        return head

    def act_of(self, ref: Ref) -> str:
        rid = self.resolve(ref)
        rec = self.records.get(rid)
        if rec is not None and rec["type"] == STATEMENT:
            raise JustaError(f"{ref} is a statement, not an act")
        return rid

    def name(self, rid: str) -> str:
        """Display name: the record's label, else (for statements) the label of
        the first act that introduces it, else a short ID."""
        if rid in self.label_of:
            return self.label_of[rid]
        for aid, rec in self.records.items():
            if head_statement(rec) == rid and aid in self.label_of:
                return self.label_of[aid]
        return short_id(rid)

    def text(self, stmt: str) -> str:
        rec = self.records.get(stmt)
        return rec["text"] if rec and rec["type"] == STATEMENT else f"<missing statement {short_id(stmt)}>"

    def describe_act(self, act: str) -> str:
        rec = self.records.get(act, {})
        if rec.get("type") == ASSERT:
            src = f", src={rec['src']}" if rec.get("src") else ""
            return f"{rec['basis']} by {rec['agent']}{src}"
        if rec.get("type") == JUSTIFY:
            rule = f" ({rec['rule']})" if rec.get("rule") else ""
            return f"{self.name(act)}: derived by {rec['agent']}{rule}"
        return self.name(act)

    # -- status ----------------------------------------------------------------

    def result(self, policy: str | None = None) -> engine.Result:
        policy = policy or self.policy
        if self._result is None or self._result.policy != policy:
            res = engine.compute(self.records, policy)
            if policy != self.policy:
                return res
            self._result = res
        return self._result

    def status(self, ref: Ref, policy: str | None = None) -> Status:
        return self.result(policy)[self.statement_of(ref)]

    def statuses(self, policy: str | None = None) -> dict[str, Status]:
        return dict(self.result(policy).statuses)

    def why(self, ref: Ref, policy: str | None = None) -> str:
        res = self.result(policy)
        tree = engine.explain(self.records, res, self.statement_of(ref), describe_act=self.describe_act)
        return engine.render(tree, self.name, self.text)

    def impact(self, ref: Ref, policy: str | None = None) -> dict[str, tuple[Status, Status]]:
        """What changes if ``ref`` were withdrawn.

        A label or act ID withdraws that act. A statement ID withdraws every act
        that supports it.
        """
        rid = self.resolve(ref)
        rec = self.records.get(rid)
        if rec is not None and rec["type"] == STATEMENT:
            acts = [a for a, r in self.records.items() if head_statement(r) == rid]
        else:
            acts = [rid]
        changes = engine.impact(self.records, acts, policy or self.policy)
        order = {sid: i for i, sid in enumerate(self.records)}
        return dict(sorted(changes.items(), key=lambda kv: order.get(kv[0], len(order))))

    def agents(self) -> list[str]:
        seen: dict[str, None] = {}
        for rec in self.records.values():
            if rec["type"] in ACT_TYPES:
                seen.setdefault(rec["agent"], None)
        return list(seen)

    # -- JSONL -----------------------------------------------------------------

    def to_jsonl(self) -> str:
        """Canonical JSONL: one RFC 8785 record per line, with ``id`` (and ``label``, ``sig``)."""
        lines = []
        for rid, rec in self.records.items():
            line = {**rec, "id": rid}
            if rid in self.label_of:
                line["label"] = self.label_of[rid]
            if rid in self.sigs:
                line["sig"] = self.sigs[rid]
            lines.append(canonical_json(line))
        return "\n".join(lines) + ("\n" if lines else "")

    @classmethod
    def from_jsonl(cls, text: str, *, policy: str = DEFAULT_POLICY) -> Ledger:
        led = cls(policy=policy)
        for n, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise JustaError(f"line {n}: invalid JSON: {exc.msg}") from None
            if not isinstance(obj, dict):
                raise JustaError(f"line {n}: expected a JSON object")
            try:
                led.add(obj)
            except JustaError as exc:
                raise JustaError(f"line {n}: {exc}") from None
        return led

    def to_text(self) -> str:
        from .syntax import dumps

        return dumps(self)

    @classmethod
    def from_text(cls, text: str, *, policy: str = DEFAULT_POLICY) -> Ledger:
        from .syntax import loads

        return loads(text, policy=policy)


def merge(*ledgers: Ledger) -> Ledger:
    """Union of ledgers. Commutative, associative and idempotent on record IDs."""
    if not ledgers:
        return Ledger()
    return ledgers[0].merge(*ledgers[1:])


# ---------------------------------------------------------------------------
# Optional Ed25519 signatures (requires the ``cryptography`` package)
# ---------------------------------------------------------------------------


def _ed25519():
    try:
        from cryptography.hazmat.primitives.asymmetric import ed25519
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise JustaError("signing needs the optional dependency: pip install 'justa-format[sign]'") from exc
    return ed25519


def sign(ledger: Ledger, rid: str, private_key: bytes) -> dict[str, str]:
    """Sign the ID of record ``rid`` with a raw 32-byte Ed25519 private key.

    The signature covers the content ID, and therefore the whole record. It
    proves possession of the key, not that the key belongs to the named agent;
    binding keys to agents is left to the deployment.
    """
    ed = _ed25519()
    key = ed.Ed25519PrivateKey.from_private_bytes(private_key)
    pub = key.public_key().public_bytes_raw()
    sig = {
        "alg": "ed25519",
        "key": base64.b64encode(pub).decode(),
        "value": base64.b64encode(key.sign(rid.encode())).decode(),
    }
    ledger.sigs[rid] = sig
    return sig


def verify(ledger: Ledger) -> dict[str, bool]:
    """Check every stored signature. Returns ``{record ID: valid}``."""
    if not ledger.sigs:
        return {}
    ed = _ed25519()
    from cryptography.exceptions import InvalidSignature

    out = {}
    for rid, sig in ledger.sigs.items():
        try:
            pub = ed.Ed25519PublicKey.from_public_bytes(base64.b64decode(sig["key"]))
            pub.verify(base64.b64decode(sig["value"]), rid.encode())
            out[rid] = sig.get("alg") == "ed25519"
        except (InvalidSignature, KeyError, ValueError):
            out[rid] = False
    return out
