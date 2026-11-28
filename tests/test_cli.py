from __future__ import annotations

import json

from banglatau.cli import build_parser, main


def test_parser_oracle():
    p = build_parser()
    args = p.parse_args(["oracle", "--all"])
    assert args.command == "oracle"


def test_main_oracle(capsys):
    rc = main(["oracle", "--all"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["ok"] is True


def test_main_conditions(capsys):
    rc = main(["conditions"])
    assert rc == 0


def test_main_tasks(capsys):
    rc = main(["tasks", "--domain", "mfs"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["mfs"]["total"] == 57


def test_main_run_dry(tmp_path, capsys):
    out = tmp_path / "r.json"
    rc = main(["run", "--domain", "mfs", "--condition", "C2", "--trials", "1", "--dry-run", "--out", str(out)])
    assert rc == 0
    assert out.exists()


def test_main_score(capsys, tmp_path):
    out = tmp_path / "r.json"
    main(["run", "--domain", "mfs", "--trials", "1", "--dry-run", "--out", str(out)])
    capsys.readouterr()
    rc = main(["score", str(out)])
    assert rc == 0


def test_main_export_hf(tmp_path, capsys):
    out = tmp_path / "hf"
    rc = main(["export-hf", "--out", str(out)])
    assert rc == 0
    assert (out / "tasks.jsonl").exists()


def test_main_leaderboard_show(capsys):
    rc = main(["leaderboard", "show"])
    assert rc == 0


def test_main_version(capsys):
    import pytest
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0


def test_main_oracle_single_domain(capsys):
    rc = main(["oracle", "--domain", "mfs"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["domain"] == "mfs"
    assert data["total"] == 57


def test_main_score_missing(capsys, tmp_path):
    rc = main(["score", str(tmp_path / "nope.json")])
    assert rc == 2


def test_main_score_per_task(capsys, tmp_path):
    out = tmp_path / "r.json"
    main(["run", "--domain", "mfs", "--trials", "1", "--dry-run", "--out", str(out)])
    capsys.readouterr()
    rc = main(["score", str(out), "--per-task"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert "tasks" in data


def test_main_leaderboard_build(capsys):
    rc = main(["leaderboard", "build"])
    assert rc == 0
