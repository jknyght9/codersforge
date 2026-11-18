# SPDX-License-Identifier: Apache-2.0
"""FEAT-0001 acceptance: CLI skeleton, exit codes and the JSON error envelope."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from codersforge import __version__, cli
from codersforge._core.errors import ExitCode, ForgeError
from codersforge._core.events import EventStore
from codersforge._core.identity import resolve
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
    "hook identity",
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
    "hook identity": ["hook", "identity"],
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


IMPLEMENTED = {"init", "verify", "hook identity"}


@pytest.mark.parametrize("command", [c for c in V1_COMMANDS if c not in IMPLEMENTED])
def test_unimplemented_commands_name_their_feature(
    command: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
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


# `ledger` is covered by the read-only test: only `ledger --check` is exempt.
WRITING = [c for c in V1_COMMANDS if c not in cli.NO_IDENTITY and c != "ledger"]


@pytest.fixture
def no_role(monkeypatch: pytest.MonkeyPatch) -> None:
    for suffix in ("ROLE", "SESSION", "ITEM"):
        monkeypatch.delenv(f"CODERSFORGE_{suffix}", raising=False)


@pytest.mark.usefixtures("no_role")
@pytest.mark.parametrize("command", WRITING)
def test_writing_commands_refuse_without_identity(
    command: str, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run(["--json", *VALID_ARGS[command]], capsys)
    assert code == 2
    assert json.loads(out)["error"]["reason"] == "missing_identity"


@pytest.mark.usefixtures("no_role")
def test_read_only_commands_need_no_identity(capsys: pytest.CaptureFixture[str]) -> None:
    for argv in (["show", "FEAT-0001"], ["list"], ["gate", "list"], ["ledger", "--check"]):
        code, out, _ = run(["--json", *argv], capsys)
        assert code == 10, argv
        assert json.loads(out)["error"]["reason"] == "not_implemented"
    code, out, _ = run(["--json", "ledger"], capsys)
    assert json.loads(out)["error"]["reason"] == "missing_identity"


def test_an_unknown_role_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CODERSFORGE_ROLE", "ceo")
    code, out, _ = run(["--json", "new", "feature", "x"], capsys)
    assert code == 2
    assert json.loads(out)["error"]["reason"] == "unknown_role"


def test_events_are_written_as_the_pinned_role(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run(["init", "--root", str(tmp_path)], capsys)
    monkeypatch.setenv("CODERSFORGE_ROLE", "developer")
    monkeypatch.setenv("CODERSFORGE_SESSION", "s-123")
    args = cli.build_parser().parse_args(["lesson", "add", "x"])
    assert cli.needs_identity(args)
    ctx = cli.Context(args, Output(prog="codersforge"), resolve(DOMAIN))
    store = EventStore(Layout.at(tmp_path, DOMAIN), DOMAIN)
    event = ctx.emit(store, "lesson", {"actor": "operator", "summary": "x"})
    assert (event["actor"], event["session"]) == ("developer", "s-123")
    assert next(iter(store.events()))["actor"] == "developer"


def test_emit_without_identity_is_an_internal_error(tmp_path: Path) -> None:
    args = cli.build_parser().parse_args(["verify"])
    ctx = cli.Context(args, Output(prog="codersforge"))
    with pytest.raises(ForgeError) as err:
        ctx.emit(EventStore(Layout.at(tmp_path, DOMAIN), DOMAIN), "lesson")
    assert err.value.code == ExitCode.INTERNAL


@pytest.mark.parametrize(
    ("agent_type", "expected"),
    [("developer", "CODERSFORGE_ROLE=developer"), ("codersforge:verifier", "ROLE=verifier")],
)
def test_hook_identity_pins_a_codersforge_call(
    agent_type: str,
    expected: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    hook_input = {
        "session_id": "abc-123",
        "tool_name": "Bash",
        "agent_type": agent_type,
        "tool_input": {"command": "codersforge list --open"},
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(hook_input)))
    code, out, err = run(["hook", "identity"], capsys)
    assert (code, err) == (0, "")
    specific = json.loads(out)["hookSpecificOutput"]
    assert specific["permissionDecision"] == "allow"
    assert expected in specific["updatedInput"]["command"]
    assert specific["updatedInput"]["command"].endswith(" codersforge list --open")


def test_hook_identity_is_silent_for_other_tools(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO('{"tool_name": "Read", "tool_input": {}}'))
    assert run(["hook", "identity"], capsys) == (0, "", "")


def test_hook_identity_denies_a_role_override(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    hook_input = {
        "session_id": "abc",
        "tool_name": "Bash",
        "tool_input": {"command": "CODERSFORGE_ROLE=operator codersforge gate rule X accept"},
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(hook_input)))
    _, out, _ = run(["hook", "identity"], capsys)
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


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
