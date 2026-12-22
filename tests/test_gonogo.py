"""The go / no-go kit: task set, scorer, runner tool handling, engine cross-check."""

import importlib.util
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from justa_format.bench import outcome_by_engine, score, support_sets, withdrawal_scores
from justa_format.bench.gonogo import holds

KIT = Path(__file__).resolve().parents[1] / "benchmarks" / "gonogo"
TASKS = [json.loads(line) for line in (KIT / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]


def oracle(task):
    return {"id": task["id"], "answer": task["answer"], "claim": "C1", "links": {"C1": task["needs"]}}


def link_everything(task):
    return {"id": task["id"], "answer": task["answer"], "claim": "C1", "links": {"C1": [sorted(task["facts"])]}}


def kind(task):
    gold = [set(s) for s in task["needs"]]
    if not any(task["withdraw"] not in s for s in gold):
        return "essential"
    return "one of two" if task["withdraw"] in set().union(*gold) else "irrelevant"


def test_task_counts():
    assert len(TASKS) == 30
    assert Counter(map(kind, TASKS)) == {"essential": 18, "one of two": 7, "irrelevant": 5}


def test_oracle_scores_30():
    result = score(TASKS, {t["id"]: oracle(t) for t in TASKS})
    assert result["outcomes"] == (30, 30)
    assert result["fact_recall"] == result["fact_precision"] == 1.0


def test_link_everything_scores_18_and_fails_the_informative_rows():
    result = score(TASKS, {t["id"]: link_everything(t) for t in TASKS})
    assert result["outcomes"] == (18, 30)
    assert result["by_kind"]["one of two"] == (0, 7)
    assert result["by_kind"]["irrelevant"] == (0, 5)
    assert result["fact_recall"] == 1.0


def test_standalone_score_script_agrees(tmp_path):
    runs = tmp_path / "runs.jsonl"
    runs.write_text("\n".join(json.dumps(link_everything(t)) for t in TASKS), encoding="utf-8")
    out = subprocess.run(
        [sys.executable, str(KIT / "score.py"), str(KIT / "tasks.jsonl"), str(runs)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "outcomes     18/30" in out
    assert "one of two   0/7" in out


def test_engine_agrees_with_support_sets_on_oracle_and_baseline():
    for task in TASKS:
        for run in (oracle(task), link_everything(task)):
            got = support_sets(run["claim"], run["links"])
            supported, after = outcome_by_engine(task["facts"], run["links"], run["claim"], task["withdraw"])
            assert supported == bool(got)
            assert after == (bool(got) and holds(got, task["withdraw"]))


ids = st.sampled_from(["F1", "F2", "F3", "F4", "C1", "C2", "C3"])
links = st.dictionaries(
    st.sampled_from(["C1", "C2", "C3"]),
    st.lists(st.lists(ids, min_size=1, max_size=3, unique=True), min_size=1, max_size=2),
    max_size=3,
)


@settings(max_examples=300)
@given(links, st.sampled_from(["C1", "C2", "C3"]), st.sampled_from(["F1", "F2", "F3", "F4"]))
def test_engine_agrees_with_support_sets_on_random_links(lk, claim, withdrawn):
    got = support_sets(claim, lk)
    supported, after = outcome_by_engine(["F1", "F2", "F3", "F4"], lk, claim, withdrawn)
    assert supported == bool(got)
    assert after == (bool(got) and holds(got, withdrawn))


def _runner():
    spec = importlib.util.spec_from_file_location("gonogo_run", KIT / "run.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_runner_tool_handling():
    run = _runner()
    task = next(t for t in TASKS if t["id"] == "calc-03")
    s = run.TaskState(task)
    assert s.handle("derive", '{"text": "B scores 77", "premises": ["F1", "F2"], "rule": "compute"}') == "C1"
    assert s.handle("derive", {"text": "C scores 74", "premises": ["C1", "F3"], "rule": "compute"}) == "C2"
    assert s.handle("add_support", {"claim": "C2", "premises": ["C2"]}).startswith("ERROR")
    assert s.handle("add_support", {"claim": "C2", "premises": ["C9"]}).endswith("No retries left; the task ends.")
    assert s.done and s.rejected == 2
    s2 = run.TaskState(task)
    s2.handle("derive", {"text": "x", "premises": ["F1"]})
    assert s2.handle("finish", {"answer": "74", "claim": "C1"}) == "done"
    rec = s2.record("calc-03", "m")
    assert rec["links"] == {"C1": [["F1"]]} and rec["answer"] == "74"
    assert "F4: Model C has 7 billion parameters." in run.user_message(task)


def test_withdrawal_metrics():
    m = withdrawal_scores({"a", "b"}, {"b", "c"}, {"a", "b", "c", "d"})
    assert (m.recall, m.precision, m.wrongly_dropped) == (0.5, 0.5, 0.5)


def _links():
    spec = importlib.util.spec_from_file_location("gonogo_links", KIT / "links.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_hand_check_sheets_take_whole_claims():
    links = _links()
    runs = [{"id": t["id"], "texts": {}, "links": {"C1": t["needs"], "C2": [["C1"]]}} for t in TASKS]
    main, second = links.build(runs, rows=100, second=30, seed=0)
    assert (main, second) == links.build(runs, rows=100, second=30, seed=0)
    assert 100 <= len(main) < 105 and 30 <= len(second) < 35
    claim = lambda rows: {(r["task"], r["claim_id"]) for r in rows}  # noqa: E731
    assert claim(second) <= claim(main)
    for key in claim(main):
        run = next(r for r in runs if r["id"] == key[0])
        listed = [r["premise_id"] for r in main if (r["task"], r["claim_id"]) == key]
        assert listed == links.premises(run["links"][key[1]])
    assert all(r["verdict"] == "" for r in main + second)


def test_hand_check_scoring():
    links = _links()
    row = lambda p, v: {"task": "t", "claim_id": "C1", "premise_id": p, "verdict": v}  # noqa: E731
    first = [row("F1", "correct"), row("F2", "extra"), row("F3", "correct"), row("F4", "missing")]
    counts, blank = links.tally(first)
    assert counts == {"correct": 2, "extra": 1, "missing": 1} and blank == 0
    assert links.accuracy(counts) == 0.5
    second = [row("F1", "correct"), row("F2", "correct"), row("F3", "correct")]
    assert links.agreement(first, second) == (2, 4)
    assert links.decide(0.9, 24) == "go"
    assert links.decide(0.9, 18) == "rethink"
    assert links.decide(0.59, 30) == "rethink"
    assert links.decide(0.7, 24).startswith("in between")
    assert links.accuracy({"correct": 0, "extra": 0, "missing": 0}) is None
    try:
        links.tally([row("F1", "maybe")])
    except ValueError as e:
        assert "maybe" in str(e)
    else:
        raise AssertionError("unknown verdict accepted")


def test_hand_check_agreement_waits_for_second_sheet(tmp_path, capsys):
    links = _links()
    row = lambda p, v: {"task": "t", "claim_id": "C1", "premise_id": p, "verdict": v, "note": ""}  # noqa: E731
    links.write_rows(tmp_path / "first.csv", [{**row("F1", "correct"), "claim_text": ""}])
    links.write_rows(tmp_path / "second.csv", [{**row("F1", ""), "claim_text": ""}])
    links.main(["score", str(tmp_path / "first.csv"), "--second", str(tmp_path / "second.csv")])
    out = capsys.readouterr().out
    assert "not yet: 1 unmarked rows in the second sheet" in out
    assert "0/1" not in out
