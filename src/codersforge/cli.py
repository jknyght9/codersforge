# SPDX-License-Identifier: Apache-2.0
"""The ``codersforge`` command line (CONTRACT §10).

Every v1 command is registered here with its arguments. The shared core
(``codersforge._core``, vendored from Pluginforge) supplies errors, output,
config and the event log. Commands whose feature has not landed yet exit with
code 10 and name the feature that implements them.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NoReturn

from codersforge import __version__
from codersforge._core.config import init_project, load_config
from codersforge._core.errors import ExitCode, ForgeError
from codersforge._core.events import EventStore
from codersforge._core.identity import Identity, resolve, run_hook
from codersforge._core.output import Output
from codersforge._core.paths import find_root
from codersforge.domain import DOMAIN

PROG = "codersforge"

ITEM_TYPES = ("epic", "feature", "bug", "chore", "refactor", "spike", "sec")
PRIORITIES = ("urgent", "high", "normal", "low")
SEVERITIES = ("critical", "high", "medium", "low")
GATE_KINDS = (
    "CHARTER",
    "ONBOARD",
    "G0",
    "G1",
    "DEP",
    "PACK",
    "MCP",
    "CONTAINER",
    "RISK",
    "ESC",
    "RUN",
    "G2",
    "EPIC_REVIEW",
)
RULINGS = ("accept", "revise", "reject", "accept_risk")
REVISE_TARGETS = ("requirements", "implementation")
CHANNELS = ("tui", "console", "claude-app", "slack", "ntfy", "forge")
MSG_KINDS = ("question", "answer", "finding", "proposal", "handoff")
MSG_STATES = ("delivered", "acked", "snoozed")
RESOLUTIONS = ("fixed", "accepted", "invalid")

Builder = Callable[[argparse.ArgumentParser], None]


class _Parser(argparse.ArgumentParser):
    """An argparse parser that raises instead of printing and exiting with 2."""

    def error(self, message: str) -> NoReturn:
        raise ForgeError(ExitCode.USAGE, "usage", message)


def _no_args(_: argparse.ArgumentParser) -> None:
    """Command takes no arguments."""


def _id(p: argparse.ArgumentParser, name: str = "id", help_text: str = "item ID") -> None:
    p.add_argument(name, metavar=name.upper(), help=help_text)


def _build_init(p: argparse.ArgumentParser) -> None:
    p.add_argument("--project", metavar="NAME", help="project name (default: the directory name)")


def _build_new(p: argparse.ArgumentParser) -> None:
    p.add_argument("type", choices=ITEM_TYPES, help="item type")
    p.add_argument("title", help="short title, 1-80 characters")
    p.add_argument("--epic", metavar="ID")
    p.add_argument("--priority", choices=PRIORITIES, default="normal")
    p.add_argument("--severity", choices=SEVERITIES)
    p.add_argument("--depends-on", metavar="ID", nargs="+", default=[])


def _build_move(p: argparse.ArgumentParser) -> None:
    _id(p)
    p.add_argument("state", metavar="STATE", help="target state (CONTRACT §6)")
    p.add_argument("--note")


def _build_rename(p: argparse.ArgumentParser) -> None:
    _id(p)
    p.add_argument("title", help="new title")


def _build_assign(p: argparse.ArgumentParser) -> None:
    _id(p)
    p.add_argument("role", help="role name (CONTRACT §9)")
    p.add_argument("--task")


def _build_gate_open(p: argparse.ArgumentParser) -> None:
    _id(p)
    p.add_argument("kind", choices=GATE_KINDS)
    p.add_argument("--summary", required=True)
    p.add_argument("--option", action="append", default=[], help="an answer offered; repeatable")


def _build_gate_rule(p: argparse.ArgumentParser) -> None:
    _id(p, "gate", "gate ID, e.g. FEAT-0123:G2:1")
    p.add_argument("ruling", choices=RULINGS)
    p.add_argument("--target", choices=REVISE_TARGETS, help="required with revise on G2")
    p.add_argument("--note")
    p.add_argument("--expires", metavar="YYYY-MM-DD", help="required with accept_risk")
    p.add_argument("--channel", choices=CHANNELS, required=True)


def _build_gate_list(p: argparse.ArgumentParser) -> None:
    p.add_argument("--open", action="store_true", help="only gates awaiting a ruling")


def _build_finding_add(p: argparse.ArgumentParser) -> None:
    _id(p)
    p.add_argument("summary")
    p.add_argument("--severity", choices=SEVERITIES, required=True)
    p.add_argument("--rule", metavar="RULE-ID")
    p.add_argument("--at", metavar="PATH:LINE")


def _build_finding_resolve(p: argparse.ArgumentParser) -> None:
    _id(p, "finding", "finding ID")
    p.add_argument("--how", choices=RESOLUTIONS, required=True)


def _build_msg_send(p: argparse.ArgumentParser) -> None:
    p.add_argument("body")
    p.add_argument("--to", required=True, metavar="ROLE")
    p.add_argument("--kind", choices=MSG_KINDS, required=True)
    p.add_argument("--priority", choices=("urgent", "normal", "low"), default="normal")
    p.add_argument("--reply-to", metavar="MSG-ID")


def _build_msg_state(p: argparse.ArgumentParser) -> None:
    _id(p, "msg", "message ID")
    p.add_argument("state", choices=MSG_STATES)
    p.add_argument("--until", metavar="TIMESTAMP", help="required with snoozed")


def _build_lesson_add(p: argparse.ArgumentParser) -> None:
    p.add_argument("summary")
    p.add_argument("--from", dest="from_item", metavar="ID")
    p.add_argument("--tag", action="append", default=[])


def _build_list(p: argparse.ArgumentParser) -> None:
    p.add_argument("--type", choices=ITEM_TYPES)
    p.add_argument("--state", metavar="STATE")
    p.add_argument("--epic", metavar="ID")
    p.add_argument("--open", action="store_true", help="only items not DONE, ABANDONED or ARCHIVED")


def _build_ledger(p: argparse.ArgumentParser) -> None:
    p.add_argument("--check", action="store_true", help="fail if LEDGER.md is stale")


def _build_backup(p: argparse.ArgumentParser) -> None:
    p.add_argument("--to", metavar="PATH")


def _build_restore(p: argparse.ArgumentParser) -> None:
    p.add_argument("archive", metavar="ARCHIVE")


# (name, help, builder, feature that implements it)
COMMANDS: tuple[tuple[str, str, Builder, str], ...] = (
    ("init", "create .codersforge/ for this repository", _build_init, "FEAT-0013"),
    ("new", "create an item", _build_new, "FEAT-0004"),
    ("move", "move an item to another state", _build_move, "FEAT-0005"),
    ("rename", "rename an item", _build_rename, "FEAT-0004"),
    ("assign", "assign an item to a role", _build_assign, "FEAT-0004"),
    ("show", "show an item, its state, gates and history", _id, "FEAT-0010"),
    ("list", "list items", _build_list, "FEAT-0010"),
    ("ledger", "regenerate LEDGER.md", _build_ledger, "FEAT-0011"),
    ("reindex", "rebuild the index from the event log", _no_args, "FEAT-0010"),
    ("archive", "roll up a closed item", _id, "FEAT-0012"),
    ("verify", "check the event log's hash chain", _no_args, "FEAT-0002"),
    ("migrate", "upgrade schema versions", _no_args, "FEAT-0014"),
    ("backup", "write an encrypted archive of .codersforge/", _build_backup, "FEAT-0015"),
    ("restore", "restore an archive and verify it", _build_restore, "FEAT-0015"),
)

# (group, help, ((subcommand, help, builder, feature), ...))
GROUPS: tuple[tuple[str, str, tuple[tuple[str, str, Builder, str], ...]], ...] = (
    (
        "gate",
        "open, rule and list gates",
        (
            ("open", "open a gate on an item", _build_gate_open, "FEAT-0006"),
            ("rule", "rule on a gate (operator only)", _build_gate_rule, "FEAT-0006"),
            ("list", "list gates", _build_gate_list, "FEAT-0006"),
        ),
    ),
    (
        "finding",
        "record and resolve findings",
        (
            ("add", "add a finding to an item", _build_finding_add, "FEAT-0007"),
            ("resolve", "resolve a finding", _build_finding_resolve, "FEAT-0007"),
        ),
    ),
    (
        "msg",
        "relay messages between roles (orchestrator only)",
        (
            ("send", "send a message", _build_msg_send, "FEAT-0008"),
            ("state", "record a message state change", _build_msg_state, "FEAT-0008"),
        ),
    ),
    (
        "lesson",
        "record lessons",
        (("add", "add a lesson", _build_lesson_add, "FEAT-0007"),),
    ),
    (
        "hook",
        "Claude Code hook entry points (read hook input on stdin)",
        (("identity", "PreToolUse: pin the caller's role", _no_args, "FEAT-0003"),),
    ),
)

#: Commands that run without a pinned identity (CONTRACT §9): they write no events.
NO_IDENTITY = frozenset({"init", "verify", "show", "list", "gate list", "hook identity"})


def command_names() -> list[str]:
    """Every v1 command as typed, e.g. ``gate rule``."""
    names = [name for name, _, _, _ in COMMANDS]
    for group, _, subs in GROUPS:
        names.extend(f"{group} {sub}" for sub, _, _, _ in subs)
    return names


def _global_options() -> _Parser:
    """Options accepted both before and after the command name."""
    common = _Parser(add_help=False, argument_default=argparse.SUPPRESS)
    common.add_argument("--json", action="store_true", help="one JSON document on stdout")
    common.add_argument(
        "--root", metavar="PATH", help="repository root (default: nearest .codersforge/)"
    )
    common.add_argument("--quiet", action="store_true", help="errors only")
    return common


def build_parser() -> argparse.ArgumentParser:
    """The complete argument parser."""
    common = _global_options()
    epilog = "commands:\n" + "\n".join(f"  {name}" for name in command_names())
    parser = _Parser(
        prog=PROG,
        description="Codersforge: a gated, multi-agent product team for Claude Code.",
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        parents=[common],
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)

    for name, help_text, builder, feature in COMMANDS:
        p = sub.add_parser(name, help=help_text, parents=[common])
        builder(p)
        p.set_defaults(feature=feature, command_name=name)

    for group, help_text, subs in GROUPS:
        g = sub.add_parser(group, help=help_text, parents=[common])
        gsub = g.add_subparsers(dest="subcommand", metavar="SUBCOMMAND", required=True)
        for sub_name, sub_help, builder, feature in subs:
            p = gsub.add_parser(sub_name, help=sub_help, parents=[common])
            builder(p)
            p.set_defaults(feature=feature, command_name=f"{group} {sub_name}")

    return parser


def _wants_json(argv: Sequence[str]) -> bool:
    """Whether ``--json`` was given, known even when parsing fails."""
    return "--json" in argv


def _root_arg(args: argparse.Namespace) -> Path | None:
    root = getattr(args, "root", None)
    return Path(root) if root else None


@dataclass(frozen=True)
class Context:
    """What a command handler gets: its arguments, output, and pinned identity."""

    args: argparse.Namespace
    out: Output
    identity: Identity | None = None

    def emit(
        self,
        store: EventStore,
        event_type: str,
        data: Mapping[str, Any] | None = None,
        *,
        item: str | None = None,
        title: str | None = None,
    ) -> dict[str, Any]:
        """Append an event as the pinned identity. There is no way to name another actor."""
        if self.identity is None:
            raise ForgeError(ExitCode.INTERNAL, "no_identity", f"{self.args.command_name} wrote")
        return store.append(
            event_type,
            actor=self.identity.role,
            session=self.identity.session,
            data=data,
            item=item,
            title=title,
        )


def needs_identity(args: argparse.Namespace) -> bool:
    """Whether a parsed command must run under a pinned role."""
    if args.command_name == "ledger":
        return not args.check
    return args.command_name not in NO_IDENTITY


def _cmd_init(ctx: Context) -> None:
    args, out = ctx.args, ctx.out
    root = _root_arg(args) or Path.cwd()
    layout = init_project(root, DOMAIN, args.project)
    out.result(
        {"ok": True, "root": str(layout.root), "state": str(layout.state)},
        f"Initialized {DOMAIN.state_dir}/ in {layout.root}. It is private: "
        f"{DOMAIN.state_dir}/ is in .gitignore and is never committed.",
    )


def _cmd_verify(ctx: Context) -> None:
    args, out = ctx.args, ctx.out
    layout = find_root(DOMAIN, explicit=_root_arg(args))
    load_config(layout, DOMAIN)
    result = EventStore(layout, DOMAIN).verify()
    if not result.ok:
        raise ForgeError(
            ExitCode.DATA,
            "chain_broken",
            f"{layout.events} line {result.line}: {result.reason} "
            f"({result.events} events before it are intact)",
        )
    out.result(
        {"ok": True, "events": result.events},
        f"Event log intact: {result.events} events, hash chain verified.",
    )


def _cmd_hook_identity(_: Context) -> None:
    # Hook output is Claude Code's format, not ours: print it as-is, or nothing.
    response = run_hook(DOMAIN, sys.stdin.read())
    if response:
        sys.stdout.write(response + "\n")


HANDLERS: dict[str, Callable[[Context], None]] = {
    "init": _cmd_init,
    "verify": _cmd_verify,
    "hook identity": _cmd_hook_identity,
}


def _run(args: argparse.Namespace, out: Output) -> None:
    """Dispatch a parsed command: pin identity first, so a refusal comes before anything."""
    identity = resolve(DOMAIN) if needs_identity(args) else None
    handler = HANDLERS.get(args.command_name)
    if handler is None:
        raise ForgeError(
            ExitCode.INTERNAL,
            "not_implemented",
            f"'{args.command_name}' is not implemented yet; it arrives with {args.feature}",
        )
    handler(Context(args, out, identity))


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. Returns the process exit code."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    out = Output(prog=PROG, json_mode=_wants_json(arguments))
    try:
        args = build_parser().parse_args(arguments)
        out = Output(
            prog=PROG, json_mode=getattr(args, "json", False), quiet=getattr(args, "quiet", False)
        )
        _run(args, out)
    except ForgeError as err:
        out.error(err)
        return int(err.code)
    except Exception as exc:  # last resort: never show a traceback by default
        if os.environ.get(DOMAIN.env("DEBUG")) == "1":
            raise
        detail = f"{type(exc).__name__}: {exc}"
        out.error(ForgeError(ExitCode.INTERNAL, "internal_error", detail))
        return int(ExitCode.INTERNAL)
    return int(ExitCode.OK)
