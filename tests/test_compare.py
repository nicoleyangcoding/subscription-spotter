from __future__ import annotations

import json
from pathlib import Path

import pytest

from subspot.cli import main
from subspot.compare import read_previous
from subspot.load import LoadError

SAMPLE = Path(__file__).parent.parent / "examples" / "sample-statement.csv"


def saved_run(capsys, *extra: str) -> list[dict]:
    assert main([str(SAMPLE), "--format", "json", *extra]) == 0
    return json.loads(capsys.readouterr().out)


def test_new_gone_and_repriced(tmp_path: Path, capsys):
    rows = [r for r in saved_run(capsys) if r["name"] != "Cloudbox Storage"]
    for row in rows:
        if row["name"] == "Streamflix":
            row["amount"] = "15.49"
        if row["name"] == "Gamehub Plus":
            row["active"] = True
    old = tmp_path / "old.json"
    old.write_text(json.dumps(rows))

    assert main([str(SAMPLE), "--compare", str(old)]) == 0
    out = capsys.readouterr().out
    assert "new      Cloudbox Storage, $2.99 every month" in out
    assert "gone     Gamehub Plus" in out
    assert "price    Streamflix, $15.49 -> $17.99" in out
    assert "Newsdaily" not in out.split(f"Since {old}:")[1]


def test_same_run_has_no_changes_and_keeps_json_clean(tmp_path: Path, capsys):
    old = tmp_path / "old.json"
    old.write_text(json.dumps(saved_run(capsys, "--include-income")))
    assert main([str(SAMPLE), "--compare", str(old), "--format", "json"]) == 0
    captured = capsys.readouterr()
    json.loads(captured.out)
    assert f"No changes since {old}." in captured.err


def test_names_match_ignoring_case(tmp_path: Path, capsys):
    rows = saved_run(capsys)
    for row in rows:
        row["name"] = row["name"].upper()
    old = tmp_path / "old.json"
    old.write_text(json.dumps(rows))
    assert main([str(SAMPLE), "--compare", str(old)]) == 0
    assert "No changes since" in capsys.readouterr().out


def test_income_rows_are_ignored(tmp_path: Path):
    old = tmp_path / "old.json"
    old.write_text(json.dumps([{"kind": "income", "name": "Payroll", "amount": "2000", "active": True}]))
    assert read_previous(old) == {}


@pytest.mark.parametrize("text", ["not json", '{"name": "x"}', '[{"active": true}]'])
def test_bad_previous_file(tmp_path: Path, capsys, text: str):
    old = tmp_path / "old.json"
    old.write_text(text)
    with pytest.raises(LoadError):
        read_previous(old)
    assert main([str(SAMPLE), "--compare", str(old)]) == 2
    assert "subspot --format json" in capsys.readouterr().err


def test_missing_previous_file(tmp_path: Path, capsys):
    assert main([str(SAMPLE), "--compare", str(tmp_path / "nope.json")]) == 2
    assert "file not found" in capsys.readouterr().err
