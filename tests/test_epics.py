# SPDX-License-Identifier: Apache-2.0
"""An epic and its children: what belongs to it, and when it may integrate."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from codersforge import cli


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, Any]:
    code = cli.main(["--json", *argv])
    out, _ = capsys.readouterr()
    return code, json.loads(out)


@pytest.fixture
def epic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> str:
    """EPIC-0001, ACTIVE, with one feature and one security finding in it."""
    cli.main(["--quiet", "init", "--root", str(tmp_path)])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    monkeypatch.delenv("CODERSFORGE_SESSION", raising=False)
    capsys.readouterr()
    run(capsys, "new", "epic", "Sign-in")
    for state in ("BRIEF", "BREAKDOWN"):
        run(capsys, "move", "EPIC-0001", state)
    run(capsys, "gate", "open", "G0", "EPIC-0001", "--summary", "Breakdown agreed")
    run(capsys, "gate", "rule", "EPIC-0001:G0:1", "accept")
    assert run(capsys, "move", "EPIC-0001", "ACTIVE")[0] == 0
    run(capsys, "new", "feature", "Login form", "--epic", "EPIC-0001")
    monkeypatch.setenv("CODERSFORGE_ROLE", "security-auditor")
    run(capsys, "new", "sec", "Session fixation", "--severity", "high", "--epic", "EPIC-0001")
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    return "EPIC-0001"


def test_children_are_listed_and_shown(epic: str, capsys: pytest.CaptureFixture[str]) -> None:
    found = run(capsys, "list", "--parent", epic)[1]["items"]
    assert [i["id"] for i in found] == ["FEAT-0001", "SEC-0001"]
    assert [c["id"] for c in run(capsys, "show", epic)[1]["children"]] == ["FEAT-0001", "SEC-0001"]


def test_an_epic_integrates_only_when_its_children_are_finished(
    epic: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, doc = run(capsys, "move", epic, "INTEGRATION")
    assert (code, doc["error"]["reason"]) == (2, "condition_unmet")
    assert "FEAT-0001 is INTAKE, SEC-0001 is OPEN" in doc["error"]["detail"]
    run(capsys, "move", "FEAT-0001", "ABANDONED", "--note", "descoped")
    run(capsys, "gate", "open", "NOT_A_RISK", "SEC-0001", "--summary", "Assessment")
    run(capsys, "gate", "rule", "SEC-0001:NOT_A_RISK:1", "false_positive", "--note", "rotated")
    run(capsys, "move", "SEC-0001", "CLOSED")
    assert run(capsys, "move", epic, "INTEGRATION")[0] == 0


def test_an_epic_with_nothing_in_it_cannot_integrate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    cli.main(["--quiet", "init", "--root", str(tmp_path)])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    capsys.readouterr()
    run(capsys, "new", "epic", "Empty")
    for state in ("BRIEF", "BREAKDOWN"):
        run(capsys, "move", "EPIC-0001", state)
    run(capsys, "gate", "open", "G0", "EPIC-0001", "--summary", "x")
    run(capsys, "gate", "rule", "EPIC-0001:G0:1", "accept")
    run(capsys, "move", "EPIC-0001", "ACTIVE")
    code, doc = run(capsys, "move", "EPIC-0001", "INTEGRATION")
    assert code == 2
    assert "EPIC-0001 has no children" in doc["error"]["detail"]


def test_the_ledger_column_is_epic(epic: str, capsys: pytest.CaptureFixture[str]) -> None:
    run(capsys, "ledger")
    text = (Path.cwd() / ".codersforge" / "LEDGER.md").read_text()
    assert "| ID | Title | Type | State | Epic | Assigned |" in text
