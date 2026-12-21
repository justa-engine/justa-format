"""Usage: python score.py tasks.jsonl runs.jsonl"""

import json
import sys
from collections import Counter
from itertools import product


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def support_sets(claim, links, seen=frozenset()):
    """Minimal sets of facts that the model's links say support this claim."""
    if claim.startswith("F"):
        return {frozenset([claim])}
    if claim in seen:
        return set()
    found = set()
    for premises in links.get(claim, []):
        if premises:
            options = [support_sets(p, links, seen | {claim}) for p in premises]
            found |= {frozenset().union(*combo) for combo in product(*options)}
    return {s for s in found if not any(t < s for t in found)}


def holds(sets, withdrawn):
    return any(withdrawn not in s for s in sets)


def main(task_path, run_path):
    runs = {r["id"]: r for r in load(run_path)}
    total, right = Counter(), Counter()
    hit = need = made = answers = 0
    for task in load(task_path):
        run = runs.get(task["id"], {})
        gold = {frozenset(s) for s in task["needs"]}
        claim = run.get("claim")
        got = support_sets(claim, run.get("links", {})) if claim else set()
        gold_facts, got_facts = set().union(*gold), set().union(*got)
        hit += len(gold_facts & got_facts)
        need += len(gold_facts)
        made += len(got_facts)
        answers += run.get("answer", "").strip().lower() == task["answer"].lower()

        survives = holds(gold, task["withdraw"])
        if not survives:
            kind = "essential"
        elif task["withdraw"] in gold_facts:
            kind = "one of two"
        else:
            kind = "irrelevant"
        total[kind] += 1
        right[kind] += bool(got) and holds(got, task["withdraw"]) == survives

    for kind in total:
        print(f"{kind:12} {right[kind]}/{total[kind]}")
    print(f"outcomes     {sum(right.values())}/{sum(total.values())}")
    print(f"answers      {answers}/{sum(total.values())}")
    print(f"fact recall  {hit / max(need, 1):.0%}")
    print(f"fact precision {hit / max(made, 1):.0%}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
