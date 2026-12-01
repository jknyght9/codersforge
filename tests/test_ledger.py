# SPDX-License-Identifier: Apache-2.0
"""`codersforge ledger` (FEAT-0011)."""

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


def test_check_is_current_until_a_new_state_event(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "new", "feature", "Login")
    code, doc = run(capsys, "ledger", "--check")
    assert (code, doc["error"]["reason"]) == (2, "ledger_stale")
    code, doc = run(capsys, "ledger")
    assert (code, doc["changed"]) == (0, ["LEDGER.md", "insights/INSIGHTS.md"])
    monkeypatch.delenv("CODERSFORGE_ROLE")
    assert run(capsys, "ledger", "--check") == (0, {"stale": []})
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    run(capsys, "move", "FEAT-0001", "SPEC")
    code, doc = run(capsys, "ledger", "--check")
    assert (code, doc["error"]["reason"]) == (2, "ledger_stale")
    assert "LEDGER.md" in doc["error"]["detail"]
    run(capsys, "ledger")
    assert run(capsys, "ledger", "--check")[0] == 0
    assert run(capsys, "ledger")[1]["changed"] == []


def test_the_ledger_reads_well(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(capsys, "new", "epic", "Core")
    run(capsys, "new", "feature", "Login", "--epic", "EPIC-0001")
    run(capsys, "move", "FEAT-0001", "SPEC")
    run(capsys, "gate", "open", "G1", "FEAT-0001", "--summary", "Spec ready")
    run(capsys, "insight", "add", "Never log passwords", "--from", "FEAT-0001", "--tag", "auth")
    run(capsys, "ledger")
    ledger = (project / ".codersforge" / "LEDGER.md").read_text()
    assert ledger.startswith("# Codersforge ledger — demo\n")
    assert "- FEAT-0001:G1:1 — Spec ready — on FEAT-0001 — Login" in ledger
    assert "| FEAT-0001 | Login | feature | SPEC | EPIC-0001 |  |" in ledger
    insights = (project / ".codersforge" / "insights" / "INSIGHTS.md").read_text()
    assert "- **auth**: INSIGHT-0001" in insights


def test_roles_cannot_edit_the_generated_files(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for path in (".codersforge/LEDGER.md", ".codersforge/insights/INSIGHTS.md"):
        doc = {
            "session_id": "s",
            "cwd": str(project),
            "agent_type": "tech-writer",
            "tool_name": "Edit",
            "tool_input": {"file_path": path},
        }
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(doc)))
        cli.main(["hook", "lane-guard"])
        out, _ = capsys.readouterr()
        assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny", path
