# SPDX-License-Identifier: Apache-2.0
"""`codersforge backup` and `codersforge restore`, and the private state repo (FEAT-0015)."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from codersforge import cli

needs_age = pytest.mark.skipif(shutil.which("age") is None, reason="age is not installed")


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, Any]:
    code = cli.main(["--json", *argv])
    out, _ = capsys.readouterr()
    return code, json.loads(out)


@pytest.fixture
def project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Path:
    root = tmp_path / "app"
    root.mkdir()
    cli.main(["--quiet", "init", "--root", str(root), "--project", "demo"])
    monkeypatch.chdir(root)
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    monkeypatch.delenv("CODERSFORGE_SESSION", raising=False)
    capsys.readouterr()
    return root


@pytest.fixture
def key(tmp_path: Path) -> tuple[Path, str]:
    if shutil.which("age-keygen") is None:
        pytest.skip("age-keygen is not installed")
    path = tmp_path / "backup.key"
    subprocess.run(["age-keygen", "-o", str(path)], check=True, capture_output=True)
    public = next(
        line.split(": ", 1)[1]
        for line in path.read_text().splitlines()
        if line.startswith("# public key: ")
    )
    return path, public


def test_init_makes_a_private_repository(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    code, doc = run(capsys, "init", "--root", str(tmp_path))
    assert (code, doc["git"]) == (0, True)
    assert "/.codersforge/" in (tmp_path / ".gitignore").read_text().splitlines()
    state = tmp_path / ".codersforge"
    top = subprocess.run(
        ["git", "-C", str(state), "rev-parse", "--show-toplevel"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert Path(top).resolve() == state.resolve()
    ignored = subprocess.run(
        ["git", "-C", str(tmp_path), "check-ignore", ".codersforge/events.jsonl"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert ignored.returncode == 0


def test_init_says_so_when_git_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("shutil.which", lambda name: None)
    assert cli.main(["init", "--root", str(tmp_path)]) == 0
    out, _ = capsys.readouterr()
    assert "WARNING: git was not found, so it has no history" in out


@needs_age
def test_backup_then_restore_matches_the_original(
    project: Path,
    tmp_path: Path,
    key: tuple[Path, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    run(capsys, "new", "epic", "Core")
    run(capsys, "new", "feature", "Login", "--epic", "EPIC-0001")
    run(capsys, "move", "FEAT-0001", "SPEC")
    run(capsys, "new", "feature", "Old idea")
    run(capsys, "move", "FEAT-0002", "ABANDONED", "--note", "dropped")
    code, doc = run(capsys, "archive", "FEAT-0002")
    assert code == 0, doc
    run(capsys, "insight", "add", "Never log passwords", "--tag", "auth")
    before = run(capsys, "list")[1]
    vault = tmp_path / "vault"
    vault.mkdir()
    code, made = run(capsys, "backup", "--to", str(vault), "--recipient", key[1])
    assert code == 0, made
    assert made["chain_ok"]

    other = tmp_path / "elsewhere"
    other.mkdir()
    monkeypatch.chdir(other)
    code, done = run(capsys, "restore", made["path"], "--identity", str(key[0]))
    assert code == 0, done
    assert run(capsys, "list")[1] == before
    assert run(capsys, "verify")[0] == 0
    assert (other / ".codersforge" / "archive" / "FEAT-0002.md").is_file()
    shown = run(capsys, "show", "INSIGHT-0001")[1]
    assert shown["summary"] == "Never log passwords"


@needs_age
def test_backup_uses_config_settings_and_reads_well(
    project: Path, tmp_path: Path, key: tuple[Path, str], capsys: pytest.CaptureFixture[str]
) -> None:
    vault = tmp_path / "vault"
    vault.mkdir()
    config = project / ".codersforge" / "config.yaml"
    config.write_text(
        config.read_text() + f'backup:\n  recipients: ["{key[1]}"]\n  dir: "{vault}"\n'
    )
    assert cli.main(["backup"]) == 0
    out, _ = capsys.readouterr()
    assert out.startswith("Backed up .codersforge/ (0 events, ")
    assert f"→ {vault}/demo-" in out
    assert out.endswith(".tar.gz.age, encrypted to 1 recipient\n")
    [archive] = vault.iterdir()
    assert cli.main(["restore", str(archive), "--identity", str(key[0])]) == 2
    _, err = capsys.readouterr()
    assert "move it aside before restoring over it" in err


@needs_age
def test_a_broken_chain_is_flagged(
    project: Path, tmp_path: Path, key: tuple[Path, str], capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "new", "feature", "Login")
    run(capsys, "new", "feature", "Logout")
    log = project / ".codersforge" / "events.jsonl"
    lines = log.read_bytes().splitlines()
    log.write_bytes(lines[1] + b"\n" + lines[0] + b"\n")
    vault = tmp_path / "vault"
    vault.mkdir()
    assert cli.main(["backup", "--to", str(vault), "--recipient", key[1]]) == 0
    out, _ = capsys.readouterr()
    assert "\nWARNING: the event log's hash chain is broken; run `codersforge verify`\n" in out


def test_backup_needs_a_folder(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, doc = run(capsys, "backup", "--recipient", "age1x")
    assert (code, doc["error"]["reason"]) == (1, "no_backup_dir")


def test_only_the_operator_backs_up(
    project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("CODERSFORGE_ROLE", "orchestrator")
    code, doc = run(capsys, "backup", "--to", str(tmp_path), "--recipient", "age1x")
    assert (code, doc["error"]["reason"]) == (2, "role_not_allowed")


@pytest.mark.parametrize(
    ("tool", "path"),
    [
        ("Read", ".codersforge/.git/objects/ab/cdef"),
        ("Write", ".codersforge/.git/config"),
        ("Edit", ".codersforge/.gitignore"),
    ],
)
def test_agents_cannot_touch_the_state_repository(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tool: str,
    path: str,
) -> None:
    doc = {
        "session_id": "s",
        "cwd": str(project),
        "agent_type": "developer",
        "tool_name": tool,
        "tool_input": {"file_path": path},
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(doc)))
    assert cli.main(["hook", "lane-guard"]) == 0
    out, _ = capsys.readouterr()
    decision = json.loads(out)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "wall state" in decision["permissionDecisionReason"]
