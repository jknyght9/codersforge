# SPDX-License-Identifier: Apache-2.0
"""`codersforge list` and `codersforge reindex` (FEAT-0010)."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest

from codersforge import cli
from codersforge._core.events import EventStore
from codersforge._core.index import replay
from codersforge._core.paths import Layout
from codersforge.domain import DOMAIN


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, Any]:
    code = cli.main(["--json", *argv])
    out, _ = capsys.readouterr()
    return code, json.loads(out)


def human(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    cli.main(list(argv))
    out, _ = capsys.readouterr()
    return out.strip()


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


def busy(capsys: pytest.CaptureFixture[str]) -> None:
    run(capsys, "new", "epic", "Core state")
    for title in ("Login", "Logout", "Profile"):
        run(capsys, "new", "feature", title, "--epic", "EPIC-0001")
    run(capsys, "new", "feature", "Search")
    run(capsys, "new", "bug", "Crash", "--severity", "high")
    run(capsys, "new", "sec", "Token in logs", "--severity", "low")
    run(capsys, "move", "FEAT-0001", "SPEC")
    run(capsys, "move", "FEAT-0002", "ABANDONED", "--note", "merged into Login")
    run(capsys, "rename", "FEAT-0003", "Profile page")
    run(capsys, "assign", "BUG-0001", "developer")


def test_list_json_equals_a_replay_of_the_log(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    busy(capsys)
    code, doc = run(capsys, "reindex")
    assert (code, doc["items"]) == (0, 7)
    code, doc = run(capsys, "list")
    assert code == 0
    events = EventStore(Layout.at(project, DOMAIN), DOMAIN).events()
    assert doc["items"] == [i.as_dict() for i in replay(events, DOMAIN)]
    assert [i["id"] for i in doc["items"]] == [
        "BUG-0001",
        "EPIC-0001",
        "FEAT-0001",
        "FEAT-0002",
        "FEAT-0003",
        "FEAT-0004",
        "SEC-0001",
    ]


def ids(doc: dict[str, Any]) -> list[str]:
    return [i["id"] for i in doc["items"]]


def test_list_filters_and_human_output(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert human(capsys, "list") == "No items."
    busy(capsys)
    monkeypatch.delenv("CODERSFORGE_ROLE")
    assert human(capsys, "list", "--state", "SPEC") == "FEAT-0001 — Login — SPEC — feature"
    assert ids(run(capsys, "list", "--epic", "EPIC-0001")[1]) == [
        "FEAT-0001",
        "FEAT-0002",
        "FEAT-0003",
    ]
    assert "FEAT-0002" not in ids(run(capsys, "list", "--open")[1])
    assert ids(run(capsys, "list", "--type", "sec")[1]) == ["SEC-0001"]
    assert run(capsys, "list", "--type", "bug", "--state", "INTAKE")[1]["items"][0]["assignee"] == (
        "developer"
    )


def test_reindex_repairs_item_files(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(capsys, "new", "feature", "Login")
    run(capsys, "new", "feature", "Search")
    run(capsys, "move", "FEAT-0001", "SPEC")
    spec = project / ".codersforge" / "active" / "FEAT-0001" / "spec.md"
    spec.write_text(spec.read_text().replace('state: "SPEC"', 'state: "DONE"'))
    (project / ".codersforge" / "active" / "FEAT-0002" / "spec.md").unlink()
    out = human(capsys, "reindex")
    assert out.splitlines() == [
        "Rebuilt the index: 2 items.",
        "Front-matter corrected from the log: FEAT-0001",
        "Item files recreated from the log: FEAT-0002",
    ]
    assert 'state: "SPEC"' in spec.read_text()


def test_reindex_needs_an_identity(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("CODERSFORGE_ROLE")
    code, doc = run(capsys, "reindex")
    assert (code, doc["error"]["reason"]) == (2, "missing_identity")


def test_list_rejects_an_unknown_type(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["list", "--type", "sprocket"]) == 1


@pytest.mark.parametrize("name", [".index.sqlite", ".lock"])
def test_roles_cannot_write_the_index_or_the_lock(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    doc = {
        "session_id": "s",
        "cwd": str(project),
        "agent_type": "developer",
        "tool_name": "Write",
        "tool_input": {"file_path": f".codersforge/{name}", "content": ""},
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(doc)))
    cli.main(["hook", "lane-guard"])
    out, _ = capsys.readouterr()
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"
