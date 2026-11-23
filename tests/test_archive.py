# SPDX-License-Identifier: Apache-2.0
"""`codersforge archive` (FEAT-0012)."""

from __future__ import annotations

import io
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
def project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Path:
    cli.main(["--quiet", "init", "--root", str(tmp_path), "--project", "demo"])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    monkeypatch.delenv("CODERSFORGE_SESSION", raising=False)
    capsys.readouterr()
    return tmp_path


def abandoned(capsys: pytest.CaptureFixture[str], title: str = "Old idea") -> None:
    run(capsys, "new", "feature", title)
    run(capsys, "move", "FEAT-0001", "ABANDONED", "--note", "dropped")


def test_an_abandoned_feature_is_archived(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    abandoned(capsys)
    code, doc = run(capsys, "archive", "FEAT-0001")
    assert code == 0, doc
    assert doc["state"] == "ARCHIVED"
    assert doc["path"] == "archive/FEAT-0001.md"
    assert doc["previous_state"] == "ABANDONED"
    assert doc["removed"] == "active/FEAT-0001"
    assert not (project / ".codersforge" / "active" / "FEAT-0001").exists()
    rollup = (project / ".codersforge" / "archive" / "FEAT-0001.md").read_text()
    assert rollup.startswith('---\nschema: 1\nid: "FEAT-0001"\ntitle: "Old idea"')
    code, doc = run(capsys, "show", "FEAT-0001")
    assert doc["path"] == "archive/FEAT-0001.md"
    assert run(capsys, "list", "--open")[1] == {"items": []}


def test_human_output(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    abandoned(capsys)
    assert cli.main(["archive", "FEAT-0001"]) == 0
    out, _ = capsys.readouterr()
    assert out == (
        "Archived FEAT-0001 — Old idea (ABANDONED) → .codersforge/archive/FEAT-0001.md; "
        "1 file rolled up, .codersforge/active/FEAT-0001 removed\n"
    )


def test_an_open_feature_is_refused(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(capsys, "new", "feature", "Login")
    code, doc = run(capsys, "archive", "FEAT-0001")
    assert (code, doc["error"]["reason"]) == (2, "not_archivable")
    assert doc["error"]["detail"] == (
        "FEAT-0001 — Login is INTAKE; a feature is archived from ABANDONED or DONE"
    )


def test_only_the_presenter_and_core_roles_archive(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    abandoned(capsys)
    monkeypatch.setenv("CODERSFORGE_ROLE", "developer")
    code, doc = run(capsys, "archive", "FEAT-0001")
    assert (code, doc["error"]["reason"]) == (2, "role_not_allowed")
    assert "orchestrator, operator, presenter" in doc["error"]["detail"]
    monkeypatch.setenv("CODERSFORGE_ROLE", "presenter")
    assert run(capsys, "archive", "FEAT-0001")[0] == 0


def test_a_closed_security_finding_is_archived_by_the_operator_only(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "new", "sec", "Scanner says XSS", "--severity", "high")
    run(capsys, "gate", "open", "NOT_A_RISK", "SEC-0001", "--summary", "Assessment")
    run(capsys, "gate", "rule", "SEC-0001:NOT_A_RISK:1", "false_positive", "--note", "escaped")
    run(capsys, "move", "SEC-0001", "CLOSED")
    monkeypatch.setenv("CODERSFORGE_ROLE", "orchestrator")
    code, doc = run(capsys, "archive", "SEC-0001")
    assert (code, doc["error"]["reason"]) == (2, "wall")
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    code, doc = run(capsys, "archive", "SEC-0001")
    assert (code, doc["previous_state"]) == (0, "CLOSED")
    rollup = (project / ".codersforge" / "archive" / "SEC-0001.md").read_text()
    assert "SEC-0001:NOT_A_RISK:1" in rollup
    assert "### finding.md" in rollup


def test_an_open_security_finding_is_refused(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "new", "sec", "Old TLS", "--severity", "medium")
    code, doc = run(capsys, "archive", "SEC-0001")
    assert (code, doc["error"]["reason"]) == (2, "not_archivable")
    assert "a sec is archived from CLOSED" in doc["error"]["detail"]


def test_reindex_is_loud_about_a_damaged_rollup(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    abandoned(capsys)
    run(capsys, "archive", "FEAT-0001")
    assert run(capsys, "reindex")[0] == 0
    rollup = project / ".codersforge" / "archive" / "FEAT-0001.md"
    rollup.write_text("edited", encoding="utf-8")
    code, doc = run(capsys, "reindex")
    assert (code, doc["error"]["reason"]) == (5, "archive_damaged")
    assert ".codersforge/archive/FEAT-0001.md" in doc["error"]["detail"]
    assert rollup.read_text() == "edited"


def test_agents_cannot_edit_the_archive(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    doc = {
        "session_id": "s",
        "cwd": str(project),
        "agent_type": "tech-writer",
        "tool_name": "Write",
        "tool_input": {"file_path": ".codersforge/archive/FEAT-0001.md"},
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(doc)))
    assert cli.main(["hook", "lane-guard"]) == 0
    out, _ = capsys.readouterr()
    decision = json.loads(out)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "wall state" in decision["permissionDecisionReason"]
