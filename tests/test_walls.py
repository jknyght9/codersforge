# SPDX-License-Identifier: Apache-2.0
"""Walls (CONTRACT §9.1, FEAT-0009)."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest

from codersforge import cli
from codersforge._core.events import EventStore
from codersforge._core.paths import Layout
from codersforge.domain import DOMAIN

SESSION = "6f1c2a9e-0b7d-4e55-9a3c-1d2e3f405162"


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, Any]:
    code = cli.main(["--json", *argv])
    out, _ = capsys.readouterr()
    return code, json.loads(out) if out.strip() else None


def violations(root: Path) -> list[dict[str, Any]]:
    events = EventStore(Layout.at(root, DOMAIN), DOMAIN).events()
    return [e for e in events if e["type"] == "wall_violation"]


@pytest.fixture
def project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Path:
    cli.main(["--quiet", "init", "--root", str(tmp_path)])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    monkeypatch.delenv("CODERSFORGE_SESSION", raising=False)
    capsys.readouterr()
    return tmp_path


def lane_guard(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    root: Path,
    agent_type: str,
    tool: str,
    **tool_input: Any,
) -> Any:
    doc = {
        "session_id": SESSION,
        "cwd": str(root),
        "agent_type": agent_type,
        "tool_name": tool,
        "tool_input": tool_input,
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(doc)))
    code = cli.main(["hook", "lane-guard"])
    out, err = capsys.readouterr()
    assert (code, err) == (0, "")
    return json.loads(out)["hookSpecificOutput"] if out.strip() else None


def to_verify(capsys: pytest.CaptureFixture[str]) -> None:
    """A feature in VERIFY, put there through the log as a test fixture."""
    run(capsys, "new", "feature", "Login form")
    root = Path.cwd()
    store = EventStore(Layout.at(root, DOMAIN), DOMAIN)
    store.append(
        "state",
        actor="operator",
        session="s",
        data={"from": "INTAKE", "to": "VERIFY"},
        item="FEAT-0001",
        title="Login form",
    )


def test_the_verifier_cannot_read_the_developers_notes_under_verification(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    to_verify(capsys)
    notes = ".codersforge/active/FEAT-0001/notes/approach.md"
    decision = lane_guard(capsys, monkeypatch, project, "verifier", "Read", file_path=notes)
    assert decision["permissionDecision"] == "deny"
    assert "wall verifier" in decision["permissionDecisionReason"]
    (event,) = violations(project)
    assert (event["actor"], event["data"]["wall"], event["data"]["attempted"]) == (
        "verifier",
        "verifier",
        notes,
    )
    assert event["data"]["denied"] is True
    assert lane_guard(capsys, monkeypatch, project, "developer", "Read", file_path=notes) is None


def test_the_verifier_may_read_notes_outside_verification(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "new", "feature", "Login form")
    notes = ".codersforge/active/FEAT-0001/notes/approach.md"
    assert lane_guard(capsys, monkeypatch, project, "verifier", "Read", file_path=notes) is None


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Read", {"file_path": ".codersforge/events.jsonl"}),
        ("Edit", {"file_path": ".codersforge/config.yaml"}),
        ("Write", {"file_path": ".claude/agents/verifier.md"}),
        ("Write", {"file_path": ".mcp.json"}),
        ("Bash", {"command": "rm .codersforge/events.jsonl"}),
    ],
)
@pytest.mark.parametrize("agent_type", ["developer", "codersforge:security-auditor", "Explore"])
def test_state_and_agent_files_are_protected_from_every_role(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tool: str,
    tool_input: dict[str, Any],
    agent_type: str,
) -> None:
    decision = lane_guard(capsys, monkeypatch, project, agent_type, tool, **tool_input)
    assert decision["permissionDecision"] == "deny"
    inside = ".codersforge/" in json.dumps(tool_input)
    wall = "wall team" if agent_type == "Explore" and inside else "wall state"
    assert wall in decision["permissionDecisionReason"]


def test_only_the_auditor_records_security_findings(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for role in ("verifier", "developer", "orchestrator"):
        monkeypatch.setenv("CODERSFORGE_ROLE", role)
        code, doc = run(capsys, "new", "sec", "Token in logs", "--severity", "high")
        assert (code, doc["error"]["reason"]) == (2, "wall")
    monkeypatch.setenv("CODERSFORGE_ROLE", "security-auditor")
    code, doc = run(capsys, "new", "sec", "Token in logs", "--severity", "high")
    assert (code, doc["id"]) == (0, "SEC-0001")
    code, doc = run(capsys, "finding", "add", "SEC-0001", "Also in traces", "--severity", "high")
    assert code == 0
    monkeypatch.setenv("CODERSFORGE_ROLE", "verifier")
    code, doc = run(capsys, "finding", "add", "SEC-0001", "x", "--severity", "low")
    assert (code, doc["error"]["reason"]) == (2, "wall")
    code, doc = run(capsys, "rename", "SEC-0001", "Nothing to see")
    assert (code, doc["error"]["reason"]) == (2, "wall")
    assert len(violations(project)) == 5
    finding = ".codersforge/active/SEC-0001/finding.md"
    decision = lane_guard(capsys, monkeypatch, project, "developer", "Edit", file_path=finding)
    assert "wall auditor" in decision["permissionDecisionReason"]
    assert (
        lane_guard(capsys, monkeypatch, project, "security-auditor", "Edit", file_path=finding)
        is None
    )


def test_the_operator_is_never_walled(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, doc = run(capsys, "new", "sec", "Found by hand", "--severity", "low")
    assert (code, doc["id"]) == (0, "SEC-0001")
    assert violations(project) == []


def test_ordinary_work_passes(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for tool, tool_input in (
        ("Write", {"file_path": "src/app/login.py"}),
        ("Read", {"file_path": ".codersforge/active/FEAT-0001/spec.md"}),
        ("Bash", {"command": "pytest -q tests/test_login.py"}),
    ):
        assert lane_guard(capsys, monkeypatch, project, "developer", tool, **tool_input) is None
    assert violations(project) == []


@pytest.mark.parametrize("agent_type", ["courseforge:lesson-developer", "Explore"])
@pytest.mark.parametrize(
    ("tool", "path"),
    [("Read", ".codersforge/active/FEAT-0001/spec.md"), ("Write", ".codersforge/active/x.md")],
)
def test_agents_from_outside_the_team_stay_out_of_its_state(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    agent_type: str,
    tool: str,
    path: str,
) -> None:
    cli.main(["--quiet", "init", "--root", str(tmp_path)])
    capsys.readouterr()
    doc = {
        "session_id": "s",
        "cwd": str(tmp_path),
        "agent_type": agent_type,
        "tool_name": tool,
        "tool_input": {"file_path": path},
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(doc)))
    assert cli.main(["hook", "lane-guard"]) == 0
    decision = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "wall team" in decision["permissionDecisionReason"]
    assert "belongs to Codersforge's own roles" in decision["permissionDecisionReason"]
