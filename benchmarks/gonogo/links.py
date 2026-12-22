"""Hand-check sheets for model links. Has no dependencies.

Build the sheets from one run (verdicts are left blank for people to fill in):

    python links.py sheet tasks.jsonl results/<model>/runs.jsonl

Score them once marked:

    python links.py score links.csv --second links-second.csv --outcomes 22
"""

import argparse
import csv
import json
import random
import sys
from pathlib import Path

FIELDS = ["task", "claim_id", "claim_text", "premise_id", "verdict", "note"]
VERDICTS = {"correct", "extra", "missing"}


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def premises(supports):
    """Each premise once, in the order the model first listed it."""
    seen = []
    for support in supports:
        for p in support:
            if p not in seen:
                seen.append(p)
    return seen


def claim_rows(run, claim):
    text = run.get("texts", {}).get(claim, "")
    return [
        {"task": run["id"], "claim_id": claim, "claim_text": text, "premise_id": p, "verdict": "", "note": ""}
        for p in premises(run["links"][claim])
    ]


def take_claims(claims, rows_of, target):
    """Whole claims, in order, until at least `target` rows."""
    picked, count = [], 0
    for claim in claims:
        if count >= target:
            break
        picked.append(claim)
        count += len(rows_of[claim])
    return picked


def build(runs, rows=100, second=30, seed=0):
    """Return (main rows, second-person rows). Claims are shuffled with a fixed seed."""
    by_id = {r["id"]: r for r in runs}
    claims = sorted((r["id"], c) for r in runs for c in r.get("links") or {})
    rows_of = {(t, c): claim_rows(by_id[t], c) for t, c in claims}
    rng = random.Random(seed)
    rng.shuffle(claims)
    main = take_claims(claims, rows_of, rows)
    subset = main[:]
    rng.shuffle(subset)
    sub = take_claims(subset, rows_of, second)
    flat = lambda picked: [row for key in picked for row in rows_of[key]]  # noqa: E731
    return flat(main), flat(sub)


def context(tasks, runs, keys):
    """Markdown with each task's facts, question and the model's claims. No gold labels."""
    by_id = {r["id"]: r for r in runs}
    out = [
        "# Hand-check context",
        "",
        "For each task in the sheets: the facts and question the model saw, and every claim it made.",
        "Gold labels are left out on purpose. Judge each premise from the facts alone.",
        "",
    ]
    for task in tasks:
        if task["id"] not in keys:
            continue
        run = by_id[task["id"]]
        out += [f"## {task['id']}", "", f"**Question:** {task['q']}", ""]
        out += [f"- `{k}` {v}" for k, v in task["facts"].items()]
        out += ["", f"Model's final claim: `{run.get('claim') or 'none (did not finish)'}`", ""]
        for claim, supports in run["links"].items():
            text = run.get("texts", {}).get(claim, "")
            groups = " or ".join("(" + ", ".join(s) + ")" for s in supports)
            out.append(f"- `{claim}` {text}  \n  premises: {groups}")
        out.append("")
    return "\n".join(out)


def cmd_sheet(args):
    out = Path(args.out_dir)
    main_path, second_path = out / "links.csv", out / "links-second.csv"
    for path in (main_path, second_path):
        if path.exists() and any(r.get("verdict") for r in read_rows(path)):
            sys.exit(f"{path} already has verdicts; refusing to overwrite hand-checked work")
    tasks, runs = load(args.tasks), load(args.runs)
    main, sub = build(runs, args.rows, args.second, args.seed)
    write_rows(main_path, main)
    write_rows(second_path, sub)
    keys = {r["task"] for r in main}
    (out / "links-context.md").write_text(context(tasks, runs, keys), encoding="utf-8")
    claims = len({(r["task"], r["claim_id"]) for r in main})
    print(f"links.csv         {len(main)} rows from {claims} claims")
    print(f"links-second.csv  {len(sub)} rows")


def tally(rows):
    counts = dict.fromkeys(sorted(VERDICTS), 0)
    blank = 0
    for i, row in enumerate(rows, start=2):
        verdict = (row.get("verdict") or "").strip().lower()
        if not verdict:
            blank += 1
        elif verdict in VERDICTS:
            counts[verdict] += 1
        else:
            raise ValueError(f"line {i}: unknown verdict {row['verdict']!r}")
    return counts, blank


def accuracy(counts):
    total = sum(counts.values())
    return counts["correct"] / total if total else None


def agreement(first, second):
    """Share of rows, over the second sheet's claims, where both people gave the same verdict.

    A `missing` row one person added and the other did not counts as a disagreement.
    """
    claims = {(r["task"], r["claim_id"]) for r in second}

    def verdicts(rows):
        return {
            (r["task"], r["claim_id"], r["premise_id"]): (r.get("verdict") or "").strip().lower()
            for r in rows
            if (r["task"], r["claim_id"]) in claims
        }

    a, b = verdicts(first), verdicts(second)
    keys = set(a) | set(b)
    same = sum(a.get(k) == b.get(k) and a.get(k) != "" for k in keys)
    return same, len(keys)


def unmarked_note(first_blank, second_blank):
    parts = [
        f"{n} unmarked rows in the {name} sheet" for n, name in ((first_blank, "first"), (second_blank, "second")) if n
    ]
    return "; ".join(parts)


def decide(acc, outcomes):
    if acc < 0.60 or (outcomes is not None and outcomes <= 18):
        return "rethink"
    if outcomes is None:
        return "go on links" if acc >= 0.85 else "in between on links"
    if acc >= 0.85 and outcomes >= 24:
        return "go"
    return "in between: improve the prompt and repair loop, then rerun once"


def cmd_score(args):
    rows = read_rows(args.sheet)
    counts, blank = tally(rows)
    for verdict, n in counts.items():
        print(f"{verdict:12} {n}")
    print(f"unmarked     {blank}")
    acc = accuracy(counts)
    if acc is None:
        print("link accuracy  no marked rows yet")
        return
    print(f"link accuracy  {acc:.0%}")
    if args.second:
        second = read_rows(args.second)
        _, second_blank = tally(second)
        if second_blank or blank:
            # A blank verdict on either side would count as a disagreement.
            print("agreement      not yet: " + unmarked_note(blank, second_blank))
        else:
            same, total = agreement(rows, second)
            print(f"agreement      {same}/{total}" + (f" ({same / total:.0%})" if total else ""))
    if blank:
        print("decision       not yet: some rows are unmarked")
    else:
        print(f"decision       {decide(acc, args.outcomes)}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet", help="build blank sheets from a run")
    s.add_argument("tasks")
    s.add_argument("runs")
    s.add_argument("--out-dir", default=str(Path(__file__).resolve().parent))
    s.add_argument("--rows", type=int, default=100)
    s.add_argument("--second", type=int, default=30)
    s.add_argument("--seed", type=int, default=0)
    s.set_defaults(func=cmd_sheet)
    c = sub.add_parser("score", help="link accuracy, agreement and decision")
    c.add_argument("sheet")
    c.add_argument("--second", help="the second person's sheet")
    c.add_argument("--outcomes", type=int, help="outcomes right out of 30, from score.py")
    c.set_defaults(func=cmd_score)
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except ValueError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
