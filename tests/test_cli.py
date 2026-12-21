import json
from pathlib import Path

from justa_format.cli import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = str(ROOT / "examples" / "eval-check.justa")


def test_status_json(capsys):
    assert main(["status", EXAMPLE, "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["policy"] == "author-only"
    assert out["status"]["c2"] == "OUT"


def test_why_and_impact(capsys):
    main(["why", EXAMPLE, "c2"])
    assert "rebutted by o3" in capsys.readouterr().out
    main(["impact", EXAMPLE, "x1"])
    assert "c2  OUT -> IN" in capsys.readouterr().out


def test_validate_merge_convert(tmp_path, capsys):
    assert main(["validate", EXAMPLE]) == 0
    jsonl = tmp_path / "run.jsonl"
    main(["convert", EXAMPLE, "-o", str(jsonl)])
    merged = tmp_path / "team.justa"
    main(["merge", EXAMPLE, str(jsonl), "-o", str(merged)])
    capsys.readouterr()
    main(["status", str(merged), "--json"])
    assert json.loads(capsys.readouterr().out)["status"]["c1"] == "OUT"
    for fmt in ("prov", "aif"):
        main(["convert", EXAMPLE, "--to", fmt])
        json.loads(capsys.readouterr().out)


def test_atif_convert(tmp_path, capsys):
    from .test_convert import TRAJECTORY

    path = tmp_path / "traj.json"
    path.write_text(json.dumps(TRAJECTORY), encoding="utf-8")
    main(["convert", str(path), "--from", "atif"])
    assert "src=atif:run42#7" in capsys.readouterr().out


def test_errors_exit_2(tmp_path, capsys):
    bad = tmp_path / "bad.justa"
    bad.write_text('%justa 0.1\no1 observed "x" @nobody\n', encoding="utf-8")
    assert main(["status", str(bad)]) == 2
    assert "not declared" in capsys.readouterr().err
