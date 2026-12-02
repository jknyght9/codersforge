# SPDX-License-Identifier: Apache-2.0
"""`codersforge migrate` (FEAT-0014).

Codersforge has no older schema yet, so the old-data tests give the domain a
synthetic version 0 whose only difference is the version number.
"""

from __future__ import annotations

import io
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from codersforge import cli
from codersforge._core.domain import Migration
from codersforge._core.events import GENESIS_PREV, line_hash, serialize
from codersforge.domain import DOMAIN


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


@pytest.fixture
def old_log(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Path:
    """Two features, then every event rewritten as version 0."""
    run(capsys, "new", "feature", "Login")
    run(capsys, "new", "feature", "Logout")
    run(capsys, "move", "FEAT-0001", "SPEC")
    log = project / ".codersforge" / "events.jsonl"
    prev, lines = GENESIS_PREV, []
    for raw in log.read_bytes().splitlines():
        event = {**json.loads(raw), "v": 0, "prev": prev}
        lines.append(serialize(event))
        prev = line_hash(lines[-1])
    log.write_bytes(b"".join(line + b"\n" for line in lines))
    v0 = (Migration("events", 0, dict, "version number only"),)
    monkeypatch.setattr(cli.APP, "domain", replace(DOMAIN, migrations=v0))
    return log


def test_a_current_project_has_nothing_to_migrate(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "new", "feature", "Login")
    monkeypatch.delenv("CODERSFORGE_ROLE")
    code, doc = run(capsys, "migrate", "--check")
    assert code == 0
    assert doc["current"] == {"events": 2, "front_matter": 1, "config": 2}
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    assert cli.main(["migrate"]) == 0
    out, _ = capsys.readouterr()
    assert out == "Nothing to migrate: every record is current\n"
    assert not (project / ".codersforge" / "migrations").exists()


def test_old_events_are_migrated(old_log: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, doc = run(capsys, "migrate", "--check")
    assert (code, doc["error"]["reason"]) == (2, "migration_needed")
    assert doc["error"]["detail"] == (
        "older than this release: 3 events; run `codersforge migrate` as the operator"
    )
    before = run(capsys, "list")[1]
    assert cli.main(["migrate"]) == 0
    out, _ = capsys.readouterr()
    assert out.startswith("Migrated 3 events. Originals are in .codersforge/migrations/")
    assert run(capsys, "list")[1] == before
    assert run(capsys, "verify")[0] == 0
    assert run(capsys, "migrate", "--check")[0] == 0
    events = [json.loads(line) for line in old_log.read_bytes().splitlines()]
    assert [e["v"] for e in events] == [2, 2, 2, 2]
    assert events[-1]["type"] == "migrated"


def test_only_the_operator_migrates(
    old_log: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CODERSFORGE_ROLE", "orchestrator")
    code, doc = run(capsys, "migrate")
    assert (code, doc["error"]["reason"]) == (2, "role_not_allowed")
    monkeypatch.delenv("CODERSFORGE_ROLE")
    code, doc = run(capsys, "migrate")
    assert (code, doc["error"]["reason"]) == (2, "missing_identity")


@pytest.mark.parametrize("tool", ["Read", "Write"])
def test_agents_cannot_touch_the_backups(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tool: str
) -> None:
    doc = {
        "session_id": "s",
        "cwd": str(project),
        "agent_type": "developer",
        "tool_name": tool,
        "tool_input": {"file_path": ".codersforge/migrations/20261123T230000Z/events.jsonl"},
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(doc)))
    assert cli.main(["hook", "lane-guard"]) == 0
    out, _ = capsys.readouterr()
    decision = json.loads(out)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "wall state" in decision["permissionDecisionReason"]


def test_a_0_1_config_has_its_forge_section_renamed(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import yaml  # noqa: PLC0415 - only this test reads the YAML itself

    config = project / ".codersforge" / "config.yaml"
    old = yaml.safe_load(config.read_text(encoding="utf-8"))
    old = {**{k: v for k, v in old.items() if k != "publish"}, "schema": 1}
    old["forge"] = {"kind": "github", "repo": "me/demo"}
    config.write_text(yaml.safe_dump(old), encoding="utf-8")
    code, doc = run(capsys, "migrate", "--check")
    assert (code, doc["error"]["reason"]) == (2, "migration_needed")
    assert "config.yaml" in doc["error"]["detail"]
    assert cli.main(["--quiet", "migrate"]) == 0
    new = yaml.safe_load(config.read_text(encoding="utf-8"))
    assert new["schema"] == 2
    assert "forge" not in new
    assert new["publish"]["repo"] == "me/demo"
