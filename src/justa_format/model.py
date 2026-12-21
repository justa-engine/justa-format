"""Record types, normalisation, canonical JSON and content hashing.

A Justa ledger is a set of five kinds of immutable record:

``statement``  shared content, no author
``assert``     an agent backs a statement directly
``justify``    premises support a conclusion
``challenge``  a statement counts against a target (rebut or undercut)
``retract``    an agent withdraws one of its own acts

Every record is identified by the SHA-256 of its canonical JSON form
(RFC 8785), computed after Unicode NFC normalisation and whitespace folding.
Presentation fields (``id``, ``label``, ``sig``) are never part of the hash.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from collections.abc import Iterable, Mapping
from typing import Any

FORMAT_VERSION = "0.1"

STATEMENT = "statement"
ASSERT = "assert"
JUSTIFY = "justify"
CHALLENGE = "challenge"
RETRACT = "retract"

RECORD_TYPES = (STATEMENT, ASSERT, JUSTIFY, CHALLENGE, RETRACT)
ACT_TYPES = (ASSERT, JUSTIFY, CHALLENGE, RETRACT)

BASES = ("observed", "assumed")
MODES = ("rebut", "undercut")

#: Fields that are carried alongside a record but never hashed.
UNHASHED_FIELDS = ("id", "label", "sig")

ID_PREFIX = "sha256:"
ID_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
LABEL_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")

# Fields whose text is folded: runs of whitespace become one space, ends trimmed.
_FOLDED_FIELDS = ("text", "reason", "rule", "agent", "src")

# Required fields and their JSON types, per record type.
SCHEMA: dict[str, dict[str, tuple[type, ...]]] = {
    STATEMENT: {"text": (str,)},
    ASSERT: {"stmt": (str,), "basis": (str,), "agent": (str,)},
    JUSTIFY: {"concl": (str,), "premises": (list,), "agent": (str,)},
    CHALLENGE: {"target": (str,), "with": (str,), "mode": (str,), "agent": (str,)},
    RETRACT: {"target": (str,), "agent": (str,)},
}

OPTIONAL: dict[str, dict[str, tuple[type, ...]]] = {
    STATEMENT: {},
    ASSERT: {"src": (str,), "confidence": (int, float), "prev": (str,)},
    JUSTIFY: {"rule": (str,), "confidence": (int, float), "prev": (str,)},
    CHALLENGE: {"prev": (str,)},
    RETRACT: {"reason": (str,), "prev": (str,)},
}


class JustaError(ValueError):
    """Raised for records or files that cannot be read as Justa."""


# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------


def fold(text: str) -> str:
    """NFC-normalise and collapse whitespace runs to a single space."""
    return " ".join(unicodedata.normalize("NFC", text).split())


def normalise(record: Mapping[str, Any]) -> dict[str, Any]:
    """Return the hashable form of a record.

    Drops unhashed and ``None`` fields, NFC-normalises every string, folds
    whitespace in free-text fields and sorts and de-duplicates premises.
    """
    out: dict[str, Any] = {}
    for key, value in record.items():
        if key in UNHASHED_FIELDS or value is None:
            continue
        if isinstance(value, str):
            value = fold(value) if key in _FOLDED_FIELDS else unicodedata.normalize("NFC", value)
        elif key == "premises" and isinstance(value, (list, tuple, set, frozenset)):
            value = sorted({unicodedata.normalize("NFC", p) for p in value})
        out[key] = value
    return out


# ---------------------------------------------------------------------------
# Canonical JSON (RFC 8785 / JCS)
# ---------------------------------------------------------------------------


def _es6_number(x: float) -> str:
    """Format a float the way ECMAScript's Number.prototype.toString does."""
    if math.isnan(x) or math.isinf(x):
        raise JustaError("NaN and infinity cannot be serialised")
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    x = abs(x)
    mantissa, _, exp_part = repr(x).partition("e")
    exponent = int(exp_part) if exp_part else 0
    int_part, _, frac_part = mantissa.partition(".")
    digits = int_part + frac_part
    n = len(int_part) + exponent
    stripped = digits.lstrip("0")
    n -= len(digits) - len(stripped)
    digits = stripped.rstrip("0") or "0"
    k = len(digits)
    if k <= n <= 21:
        body = digits + "0" * (n - k)
    elif 0 < n <= 21:
        body = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        body = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        esign = "+" if e >= 0 else "-"
        head = digits[0] + ("." + digits[1:] if k > 1 else "")
        body = f"{head}e{esign}{abs(e)}"
    return sign + body


def _utf16_key(s: str) -> list[int]:
    data = s.encode("utf-16-be")
    return [int.from_bytes(data[i : i + 2], "big") for i in range(0, len(data), 2)]


def canonical_json(value: Any) -> str:
    """Serialise ``value`` as RFC 8785 canonical JSON."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return _es6_number(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical_json(v) for v in value) + "]"
    if isinstance(value, Mapping):
        keys = sorted(value.keys(), key=_utf16_key)
        return "{" + ",".join(f"{json.dumps(k, ensure_ascii=False)}:{canonical_json(value[k])}" for k in keys) + "}"
    raise JustaError(f"cannot serialise {type(value).__name__}")


def record_id(record: Mapping[str, Any]) -> str:
    """Return ``sha256:<hex>`` for the normalised canonical form of ``record``."""
    digest = hashlib.sha256(canonical_json(normalise(record)).encode("utf-8")).hexdigest()
    return ID_PREFIX + digest


def short_id(rid: str, n: int = 10) -> str:
    return rid[len(ID_PREFIX) : len(ID_PREFIX) + n] if rid.startswith(ID_PREFIX) else rid


def is_id(value: str) -> bool:
    return bool(ID_PATTERN.match(value))


# ---------------------------------------------------------------------------
# Constructors
# ---------------------------------------------------------------------------


def statement(text: str) -> dict[str, Any]:
    return normalise({"type": STATEMENT, "text": text})


def assertion(
    stmt: str,
    basis: str,
    agent: str,
    *,
    src: str | None = None,
    confidence: float | None = None,
    prev: str | None = None,
) -> dict[str, Any]:
    return normalise(
        {
            "type": ASSERT,
            "stmt": stmt,
            "basis": basis,
            "agent": agent,
            "src": src,
            "confidence": confidence,
            "prev": prev,
        }
    )


def justification(
    concl: str,
    premises: Iterable[str],
    agent: str,
    *,
    rule: str | None = None,
    confidence: float | None = None,
    prev: str | None = None,
) -> dict[str, Any]:
    return normalise(
        {
            "type": JUSTIFY,
            "concl": concl,
            "premises": list(premises),
            "agent": agent,
            "rule": rule,
            "confidence": confidence,
            "prev": prev,
        }
    )


def challenge(target: str, with_: str, mode: str, agent: str, *, prev: str | None = None) -> dict[str, Any]:
    return normalise({"type": CHALLENGE, "target": target, "with": with_, "mode": mode, "agent": agent, "prev": prev})


def retraction(target: str, agent: str, *, reason: str | None = None, prev: str | None = None) -> dict[str, Any]:
    return normalise({"type": RETRACT, "target": target, "agent": agent, "reason": reason, "prev": prev})


# ---------------------------------------------------------------------------
# Shape checks
# ---------------------------------------------------------------------------


def check_shape(record: Mapping[str, Any]) -> list[str]:
    """Return a list of problems with the record's fields (empty if fine)."""
    problems: list[str] = []
    rtype = record.get("type")
    if rtype not in SCHEMA:
        return [f"unknown record type {rtype!r}"]
    required, optional = SCHEMA[rtype], OPTIONAL[rtype]
    for key, types in required.items():
        if key not in record:
            problems.append(f"{rtype}: missing field {key!r}")
        elif not isinstance(record[key], types) or isinstance(record[key], bool):
            problems.append(f"{rtype}: field {key!r} has the wrong type")
    for key, value in record.items():
        if key == "type" or key in UNHASHED_FIELDS or key in required:
            continue
        if key not in optional:
            problems.append(f"{rtype}: unknown field {key!r}")
        elif value is not None and (not isinstance(value, optional[key]) or isinstance(value, bool)):
            problems.append(f"{rtype}: field {key!r} has the wrong type")
    if rtype == ASSERT and record.get("basis") not in BASES:
        problems.append(f"assert: basis must be one of {BASES}")
    if rtype == CHALLENGE and record.get("mode") not in MODES:
        problems.append(f"challenge: mode must be one of {MODES}")
    if rtype == JUSTIFY and isinstance(record.get("premises"), list):
        if not record["premises"]:
            problems.append("justify: premises must not be empty")
        if not all(isinstance(p, str) for p in record["premises"]):
            problems.append("justify: premises must be IDs")
    conf = record.get("confidence")
    if isinstance(conf, (int, float)) and not isinstance(conf, bool) and not 0 <= conf <= 1:
        problems.append("confidence must lie between 0 and 1")
    if rtype == STATEMENT and isinstance(record.get("text"), str) and not fold(record["text"]):
        problems.append("statement: text must not be empty")
    return problems


def references(record: Mapping[str, Any]) -> dict[str, list[str]]:
    """Group the IDs a record points to by the kind of thing expected there.

    Keys: ``statement`` (must be a statement), ``justify`` (must be a
    justification), ``act`` (any act), ``prev`` (an act by the same agent).
    """
    rtype = record.get("type")
    refs: dict[str, list[str]] = {"statement": [], "justify": [], "act": [], "prev": []}
    if rtype == ASSERT:
        refs["statement"].append(record["stmt"])
    elif rtype == JUSTIFY:
        refs["statement"].append(record["concl"])
        refs["statement"].extend(record["premises"])
    elif rtype == CHALLENGE:
        refs["statement"].append(record["with"])
        refs["statement" if record["mode"] == "rebut" else "justify"].append(record["target"])
    elif rtype == RETRACT:
        refs["act"].append(record["target"])
    if record.get("prev"):
        refs["prev"].append(record["prev"])
    return refs


def head_statement(record: Mapping[str, Any]) -> str | None:
    """The statement an assert or justify supports, else ``None``."""
    if record.get("type") == ASSERT:
        return record["stmt"]
    if record.get("type") == JUSTIFY:
        return record["concl"]
    return None
