# SPDX-License-Identifier: Apache-2.0
"""FEAT-0001 acceptance: CLI skeleton, exit codes and the JSON error envelope."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from codersforge import __version__, cli
from codersforge._core.errors import ExitCode, ForgeError
from codersforge._core.events import EventStore
from codersforge._core.output import Output
from codersforge._core.paths import Layout
from codersforge.domain import DOMAIN

V1_COMMANDS = [
    "init",
    "new",
    "move",
    "rename",
    "assign",
    "gate open",
    "gate rule",
    "gate list",
    "finding add",
    "finding resolve",
    "msg send",
    "msg state",
    "lesson add",
    "show",
    "list",
    "ledger",
    "reindex",
    "archive",
    "migrate",
    "verify",
    "backup",
    "restore",
]

# Minimal valid arguments for every command, so parsing succeeds.
VALID_ARGS: dict[str, list[str]] = {
    "init": ["init"],
    "new": ["new", "feature", "Cleanup UI panel"],
    "move": ["move", "FEAT-0001", "PLAN"],
    "rename": ["rename", "FEAT-0001", "New title"],
    "assign": ["assign", "FEAT-0001", "developer"],
    "gate open": ["gate", "open", "FEAT-0001", "G1", "--summary", "Spec ready"],
    "gate rule": ["gate", "rule", "FEAT-0001:G1:1", "accept", "--channel", "tui"],
    "gate list": ["gate", "list", "--open"],
    "finding add": ["finding", "add", "FEAT-0001", "XSS in notes", "--severity", "high"],
    "finding resolve": ["finding", "resolve", "F-1", "--how", "fixed"],
    "msg send": ["msg", "send", "Which table?", "--to", "architect", "--kind", "question"],
    "msg state": ["msg", "state", "msg_01", "acked"],
    "lesson add": ["lesson", "add", "Pin base images by digest"],
    "show": ["show", "FEAT-0001"],
    "list": ["list", "--open"],
    "ledger": ["ledger", "--check"],
    "reindex": ["reindex"],
    "archive": ["archive", "FEAT-0001"],
    "migrate": ["migrate"],
    "verify": ["verify"],
    "backup": ["backup"],
    "restore": ["restore", "backup.age"],
}


def run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    code = cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_command_table_matches_contract() -> None:
    assert sorted(cli.command_names()) == sorted(V1_COMMANDS)
    assert set(VALID_ARGS) == set(V1_COMMANDS)


def test_help_lists_every_v1_command(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for name in V1_COMMANDS:
        assert f"  {name}\n" in out


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"codersforge {__version__}"


def test_unknown_command_exits_1(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(["frobnicate"], capsys)
    assert code == 1
    assert int(ExitCode.USAGE) == 1
    assert out == ""
    assert "[usage]" in err


def test_unknown_command_with_json_prints_envelope(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(["--json", "frobnicate"], capsys)
    assert code == 1
    assert err == ""
    doc = json.loads(out)
    assert doc["error"]["code"] == 1
    assert doc["error"]["reason"] == "usage"
    assert doc["error"]["detail"]


def test_no_command_is_a_usage_error(capsys: pytest.CaptureFixture[str]) -> None:
    code, _, _ = run([], capsys)
    assert code == 1


@pytest.mark.parametrize(
    "argv",
    [
        ["new", "widget", "Bad type"],
        ["gate", "rule", "FEAT-0001:G1:1", "accept"],  # --channel required
        ["finding", "add", "FEAT-0001", "x"],  # --severity required
        ["msg", "send", "hi", "--to", "architect"],  # --kind required
        ["gate"],  # subcommand required
    ],
)
def test_invalid_arguments_exit_1(argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    code, _, _ = run(argv, capsys)
    assert code == 1


IMPLEMENTED = {"init", "verify"}


@pytest.mark.parametrize("command", [c for c in V1_COMMANDS if c not in IMPLEMENTED])
def test_unimplemented_commands_name_their_feature(
    command: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(["--json", *VALID_ARGS[command]], capsys)
    assert code == 10
    assert int(ExitCode.INTERNAL) == 10
    doc = json.loads(out)
    assert doc["error"]["reason"] == "not_implemented"
    assert "FEAT-" in doc["error"]["detail"]
    assert command in doc["error"]["detail"]


def test_json_output_is_exactly_one_document(capsys: pytest.CaptureFixture[str]) -> None:
    _, out, _ = run(["--json", "show", "FEAT-0001"], capsys)
    assert len(out.strip().splitlines()) == 1


def test_global_options_after_the_command(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(["verify", "--json", "--root", str(tmp_path)], capsys)
    assert code == 3
    assert json.loads(out)["error"]["reason"] == "not_initialized"


def test_quiet_still_shows_errors(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run(["--quiet", "show", "FEAT-0001"], capsys)
    assert code == 10
    assert out == ""
    assert "not_implemented" in err


def test_unexpected_error_hides_traceback(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(*_: object) -> None:
        raise RuntimeError("kaboom")

    monkeypatch.delenv("CODERSFORGE_DEBUG", raising=False)
    monkeypatch.setattr(cli, "_run", boom)
    code, out, _ = run(["--json", "verify"], capsys)
    assert code == 10
    doc = json.loads(out)
    assert doc["error"]["reason"] == "internal_error"
    assert "kaboom" in doc["error"]["detail"]


def test_debug_mode_reraises(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_: object) -> None:
        raise RuntimeError("kaboom")

    monkeypatch.setenv("CODERSFORGE_DEBUG", "1")
    monkeypatch.setattr(cli, "_run", boom)
    with pytest.raises(RuntimeError):
        cli.main(["verify"])


def test_init_then_verify(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, _ = run(["--json", "init", "--root", str(tmp_path), "--project", "demo"], capsys)
    assert code == 0
    doc = json.loads(out)
    assert doc["ok"] is True
    state = tmp_path / ".codersforge"
    assert (state / "config.yaml").is_file()
    assert "/.codersforge/" in (tmp_path / ".gitignore").read_text()
    code, out, _ = run(["--json", "verify", "--root", str(tmp_path)], capsys)
    assert code == 0
    assert json.loads(out) == {"events": 0, "ok": True}


def test_init_human_output_and_second_init(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    code, out, _ = run(["init"], capsys)
    assert code == 0
    assert "Initialized .codersforge/" in out
    code, _, err = run(["init"], capsys)
    assert code == 2
    assert "already_initialized" in err


def test_verify_finds_root_from_a_subdirectory_and_reports_breaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run(["init", "--root", str(tmp_path)], capsys)
    store = EventStore(Layout.at(tmp_path, DOMAIN), DOMAIN)
    for i in range(3):
        store.append("commit", actor="developer", session="s1", data={"sha": f"{i}"})
    sub = tmp_path / "src" / "deep"
    sub.mkdir(parents=True)
    monkeypatch.chdir(sub)
    code, out, _ = run(["verify"], capsys)
    assert code == 0
    assert "3 events" in out
    events = tmp_path / ".codersforge" / "events.jsonl"
    lines = events.read_bytes().splitlines()
    lines[0] = lines[0].replace(b'"sha":"0"', b'"sha":"9"')
    events.write_bytes(b"\n".join(lines) + b"\n")
    code, out, _ = run(["--json", "verify"], capsys)
    assert code == 5
    doc = json.loads(out)
    assert doc["error"]["reason"] == "chain_broken"
    assert "line 2" in doc["error"]["detail"]


def test_verify_rejects_a_bad_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(["init", "--root", str(tmp_path)], capsys)
    config = tmp_path / ".codersforge" / "config.yaml"
    config.write_text(config.read_text() + "covrage_min_changed_lines: 70\n")
    code, out, _ = run(["--json", "verify", "--root", str(tmp_path)], capsys)
    assert code == 5
    assert "covrage_min_changed_lines" in json.loads(out)["error"]["detail"]


def test_error_envelope_shape() -> None:
    err = ForgeError(ExitCode.REFUSED, "wall", "denied")
    assert err.envelope() == {"error": {"code": 2, "reason": "wall", "detail": "denied"}}


def test_python_dash_m_entry_point() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "codersforge", "--json", "frobnicate"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert json.loads(proc.stdout)["error"]["code"] == 1


def test_successful_command_exits_0(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "_run", lambda *_: None)
    code, _, _ = run(["verify"], capsys)
    assert code == 0


@pytest.mark.parametrize(
    ("json_mode", "quiet", "expected"),
    [
        (True, False, '{"ok": true}\n'),
        (False, False, "done\n"),
        (False, True, ""),
    ],
)
def test_output_result(
    json_mode: bool, quiet: bool, expected: str, capsys: pytest.CaptureFixture[str]
) -> None:
    Output(json_mode=json_mode, quiet=quiet).result({"ok": True}, "done")
    assert capsys.readouterr().out == expected
