"""Command line interface: ``justa validate|status|why|impact|merge|convert``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .convert import from_atif, to_aif, to_prov
from .engine import POLICIES, Status
from .ledger import Ledger, merge
from .model import JustaError
from .validate import validate


def read_ledger(path: str, policy: str = "author-only") -> Ledger:
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    if first.startswith("%justa"):
        return Ledger.from_text(text, policy=policy)
    if first.startswith("{") or not first:
        return Ledger.from_jsonl(text, policy=policy)
    raise JustaError(f"{path}: not a .justa or JSONL file")


def write_ledger(led: Ledger, path: str | None, fmt: str | None = None) -> None:
    fmt = fmt or ("jsonl" if path and path.endswith((".jsonl", ".json")) else "justa")
    if fmt == "jsonl":
        text = led.to_jsonl()
    elif fmt == "justa":
        text = led.to_text()
    elif fmt == "prov":
        text = json.dumps(to_prov(led), indent=2, ensure_ascii=False) + "\n"
    elif fmt == "aif":
        text = json.dumps(to_aif(led), indent=2, ensure_ascii=False) + "\n"
    else:
        raise JustaError(f"unknown output format {fmt!r}")
    if path in (None, "-"):
        sys.stdout.write(text)
    else:
        Path(path).write_text(text, encoding="utf-8")


def _status_rows(led: Ledger, policy: str) -> list[tuple[str, Status, str]]:
    res = led.result(policy)
    rows = []
    for sid in led.records:
        if sid in res.statuses:
            rows.append((led.name(sid), res[sid], led.text(sid)))
    return rows


def cmd_validate(args: argparse.Namespace) -> int:
    led = read_ledger(args.file, args.policy)
    issues = validate(led)
    for issue in issues:
        print(f"{args.file}: {issue}")
    errors = sum(i.level == "error" for i in issues)
    print(f"{len(led)} records, {errors} errors, {len(issues) - errors} warnings")
    return 1 if errors or (args.strict and issues) else 0


def cmd_status(args: argparse.Namespace) -> int:
    led = read_ledger(args.file, args.policy)
    rows = _status_rows(led, args.policy)
    if args.json:
        print(json.dumps({"policy": args.policy, "status": {n: s.value for n, s, _ in rows}}, indent=2))
        return 0
    print(f"# policy: {args.policy}")
    width = max((len(n) for n, _, _ in rows), default=0)
    for name, st, text in rows:
        print(f"{name:<{width}}  {st.value:<9}  {json.dumps(text, ensure_ascii=False)}")
    return 0


def cmd_why(args: argparse.Namespace) -> int:
    led = read_ledger(args.file, args.policy)
    print(led.why(args.ref, args.policy))
    return 0


def cmd_impact(args: argparse.Namespace) -> int:
    led = read_ledger(args.file, args.policy)
    changes = led.impact(args.ref, args.policy)
    print(f"# policy: {args.policy}; withdrawing {args.ref}")
    if not changes:
        print("nothing changes")
    for sid, (before, after) in changes.items():
        print(f"{led.name(sid)}  {before.value} -> {after.value}  {json.dumps(led.text(sid), ensure_ascii=False)}")
    return 0


def cmd_merge(args: argparse.Namespace) -> int:
    led = merge(*(read_ledger(f, args.policy) for f in args.files))
    write_ledger(led, args.output, args.to)
    return 0


def cmd_convert(args: argparse.Namespace) -> int:
    if args.source == "atif":
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
        led = from_atif(data, agent=args.agent)
    else:
        led = read_ledger(args.file, args.policy)
    write_ledger(led, args.output, args.to)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="justa", description="Withdrawable reasoning records: status, explanations, merging."
    )
    p.add_argument("--version", action="version", version=f"justa-format {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument(
            "--policy", choices=POLICIES, default="author-only", help="who may retract an act (default: author-only)"
        )

    sp = sub.add_parser("validate", help="check references and prev chains")
    sp.add_argument("file")
    sp.add_argument("--strict", action="store_true", help="fail on warnings too")
    common(sp)
    sp.set_defaults(func=cmd_validate)

    sp = sub.add_parser("status", help="status of every statement")
    sp.add_argument("file")
    sp.add_argument("--json", action="store_true")
    common(sp)
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("why", help="explain the status of one claim")
    sp.add_argument("file")
    sp.add_argument("ref")
    common(sp)
    sp.set_defaults(func=cmd_why)

    sp = sub.add_parser("impact", help="what would change if an act were withdrawn")
    sp.add_argument("file")
    sp.add_argument("ref")
    common(sp)
    sp.set_defaults(func=cmd_impact)

    sp = sub.add_parser("merge", help="union of several ledgers")
    sp.add_argument("files", nargs="+")
    sp.add_argument("-o", "--output")
    sp.add_argument("--to", choices=["justa", "jsonl"])
    common(sp)
    sp.set_defaults(func=cmd_merge)

    sp = sub.add_parser("convert", help="convert between .justa, JSONL, ATIF, PROV and AIF")
    sp.add_argument("file")
    sp.add_argument("--from", dest="source", choices=["justa", "atif"], default="justa")
    sp.add_argument("--to", choices=["justa", "jsonl", "prov", "aif"])
    sp.add_argument("--agent", help="agent name for ATIF import (default: the trajectory's agent.name)")
    sp.add_argument("-o", "--output")
    common(sp)
    sp.set_defaults(func=cmd_convert)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        return args.func(args)
    except (JustaError, OSError) as exc:
        print(f"justa: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
