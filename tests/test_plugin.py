# SPDX-License-Identifier: Apache-2.0
"""The Claude Code plugin wiring: hooks and the MCP server run Codersforge."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest
from teaimforge import tools
from teaimforge.paths import Layout
from teaimforge.tools import specs

from codersforge import __version__, cli
from codersforge.cli import APP, command_names
from codersforge.domain import DOMAIN

ROOT = Path(__file__).resolve().parents[1]


def test_every_hook_command_is_wired() -> None:
    """A hook the plugin leaves out is a guard that never runs (walls, identity, keys)."""
    hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
    wired = {h["command"] for groups in hooks.values() for g in groups for h in g["hooks"]}
    assert wired == {f"codersforge {name}" for name in command_names() if name.startswith("hook ")}
    identity = next(g for g in hooks["PreToolUse"] if g["hooks"][0]["command"].endswith("identity"))
    assert "mcp__plugin_codersforge_" in identity["matcher"]  # MCP writes need a signature
    for event in ("SessionStart", "SubagentStart"):  # every agent starts with the charter
        assert any(
            h["command"] == "codersforge hook charter" for g in hooks[event] for h in g["hooks"]
        )


def test_the_plugin_runs_this_package() -> None:
    plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    assert (plugin["name"], plugin["version"]) == ("codersforge", __version__)
    servers = json.loads((ROOT / ".mcp.json").read_text())["mcpServers"]
    assert servers == {"codersforge": {"command": "codersforge-mcp"}}


def test_the_commands_are_mcp_tools() -> None:
    names = {spec.name for spec in specs(APP)}
    assert {"new", "move", "gate_rule", "finding_add", "msg_send"} <= names


@pytest.fixture
def layout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Layout:
    cli.main(["--quiet", "init", "--root", str(tmp_path)])
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CODERSFORGE_ROLE", raising=False)
    capsys.readouterr()
    return Layout.at(tmp_path, DOMAIN)


def hook(
    tool: str,
    args: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> dict[str, Any]:
    """What the identity hook hands the tool, as Claude Code would pass it on."""
    doc = {
        "session_id": "s1",
        "tool_use_id": "toolu_1",
        "tool_name": tool,
        "agent_type": "product-analyst",
        "tool_input": args,
    }
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(doc)))
    assert cli.main(["hook", "identity"]) == 0
    out, _ = capsys.readouterr()
    updated: dict[str, Any] = json.loads(out)["hookSpecificOutput"]["updatedInput"]
    return updated


def test_an_mcp_write_runs_as_the_role_the_hook_signed(
    layout: Layout, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """EPIC-0002: the server takes its caller from the hook's signature, never the caller."""
    args = {"type": "feature", "title": "Login"}
    forged = {**args, "teaim_identity": {"role": "operator"}}
    signed = hook("mcp__plugin_codersforge_codersforge__new", forged, monkeypatch, capsys)
    assert signed["teaim_identity"] != forged["teaim_identity"]
    ok, doc = tools.call(APP, layout, "codersforge", "new", signed)
    assert (ok, doc["id"]) == (True, "FEAT-0001")
    events = layout.events.read_text(encoding="utf-8").splitlines()
    assert json.loads(events[-1])["actor"] == "product-analyst"
    # A signature is used once, and an unsigned write is refused.
    assert tools.call(APP, layout, "codersforge", "new", signed)[0] is False
    ok, doc = tools.call(APP, layout, "codersforge", "new", args)
    assert (ok, doc["error"]["reason"]) == (False, "identity_missing")


def test_agents_start_with_codersforges_rules(
    layout: Layout, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A subagent's context opens with the core's charter, then the team's own rules."""
    doc = {"session_id": "s1", "hook_event_name": "SubagentStart", "agent_type": "developer"}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(doc)))
    assert cli.main(["hook", "charter"]) == 0
    out, _ = capsys.readouterr()
    context = json.loads(out)["hookSpecificOutput"]["additionalContext"]
    assert "Nothing grades its own work" in context
    assert context.index("goes through `codersforge`") < context.index("Every loop is bounded")
