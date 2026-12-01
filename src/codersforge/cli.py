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
from codersforge._core.archive import Archiver
from codersforge._core.backup import Backups
from codersforge._core.config import init_project, load_config
from codersforge._core.errors import ExitCode, ForgeError
from codersforge._core.events import EventStore
from codersforge._core.findings import RESOLUTIONS, Findings
from codersforge._core.gates import CHANNELS, Gate, Gates
from codersforge._core.identity import Identity, resolve, run_hook
from codersforge._core.index import Index, require_type
from codersforge._core.items import Item, Items, parse_id
from codersforge._core.ledger import Ledger
from codersforge._core.lessons import Lessons
from codersforge._core.messages import KINDS as MSG_KINDS
from codersforge._core.messages import PRIORITIES as MSG_PRIORITIES
from codersforge._core.messages import STATES as MSG_STATES
from codersforge._core.messages import Messages
from codersforge._core.migrate import Migrator, Plan
from codersforge._core.output import Output
from codersforge._core.paths import Layout, find_root
from codersforge._core.views import describe_item
from codersforge._core.walls import lane_guard_hook
from codersforge.domain import DOMAIN, NEEDS_SEVERITY, PRIORITIES, REVISE_TARGETS, SEVERITIES

PROG = "codersforge"

ITEM_TYPES = tuple(t.name for t in DOMAIN.item_types)
GATE_KINDS = tuple(k.name for k in DOMAIN.gate_kinds)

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
    p.add_argument("kind", choices=GATE_KINDS, metavar="KIND", help="gate kind (CONTRACT §7.1)")
    p.add_argument("id", nargs="?", metavar="ID", help="item ID; omit for a project gate")
    p.add_argument("--summary", required=True, help="what is being decided, 1-200 characters")
    p.add_argument("--option", action="append", default=[], help="an answer offered; repeatable")


def _build_gate_rule(p: argparse.ArgumentParser) -> None:
    _id(p, "gate", "gate ID, e.g. FEAT-0123:G2:1")
    p.add_argument(
        "ruling", metavar="RULING", help="one of the gate kind's rulings (CONTRACT §7.1)"
    )
    p.add_argument("--target", choices=REVISE_TARGETS, help="required with revise on G2")
    p.add_argument("--note", help="required by some rulings, e.g. every risk response")
    p.add_argument(
        "--review-by",
        metavar="YYYY-MM-DD",
        help="when an accepted, shared or transferred risk is reviewed",
    )
    p.add_argument("--party", help="who a risk is shared with or transferred to")
    p.add_argument(
        "--channel", choices=CHANNELS, help="where the ruling was made (default: tui or console)"
    )


def _build_gate_list(p: argparse.ArgumentParser) -> None:
    p.add_argument("--open", action="store_true", help="only gates awaiting a ruling")
    p.add_argument("--item", metavar="ID", help="only gates on this item")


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
    p.add_argument("body", help="the message, at most 8 KiB; put larger content in a file")
    p.add_argument("--from", dest="sender", required=True, metavar="ROLE", help="who said it")
    p.add_argument("--to", required=True, metavar="ROLE", help="who it is for")
    p.add_argument("--kind", choices=MSG_KINDS, required=True)
    p.add_argument("--priority", choices=MSG_PRIORITIES, default="normal")
    p.add_argument("--reply-to", metavar="MSG-ID")


def _build_msg_state(p: argparse.ArgumentParser) -> None:
    _id(p, "msg", "message ID")
    p.add_argument("state", choices=MSG_STATES)
    p.add_argument(
        "--until", metavar="TIMESTAMP", help="required with snoozed, e.g. 2026-11-20T09:00Z"
    )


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


def _build_migrate(p: argparse.ArgumentParser) -> None:
    p.add_argument("--check", action="store_true", help="only report what is out of date")


def _build_backup(p: argparse.ArgumentParser) -> None:
    p.add_argument("--to", metavar="DIR", help="folder outside the project (default: backup.dir)")
    p.add_argument(
        "--recipient",
        action="append",
        default=[],
        metavar="KEY",
        help="age or SSH public key that can decrypt it; repeatable (default: backup.recipients)",
    )


def _build_restore(p: argparse.ArgumentParser) -> None:
    p.add_argument("archive", metavar="ARCHIVE")
    p.add_argument(
        "--identity", required=True, metavar="FILE", help="age identity (private key) file"
    )


# (name, help, builder, feature that implements it)
COMMANDS: tuple[tuple[str, str, Builder, str], ...] = (
    ("init", "create .codersforge/ for this repository", _build_init, "FEAT-0013"),
    ("new", "create an item", _build_new, "FEAT-0004"),
    ("move", "move an item to another state", _build_move, "FEAT-0005"),
    ("rename", "rename an item", _build_rename, "FEAT-0004"),
    ("assign", "assign an item to a role", _build_assign, "FEAT-0004"),
    ("show", "show an item, its state, gates, findings and history", _id, "FEAT-0007"),
    ("list", "list items in ID order", _build_list, "FEAT-0010"),
    ("ledger", "regenerate LEDGER.md", _build_ledger, "FEAT-0011"),
    ("reindex", "rebuild the index from the event log", _no_args, "FEAT-0010"),
    ("archive", "roll up a closed item", _id, "FEAT-0012"),
    ("verify", "check the event log's hash chain", _no_args, "FEAT-0002"),
    ("migrate", "upgrade schema versions", _build_migrate, "FEAT-0014"),
    ("backup", "write an encrypted archive of .codersforge/", _build_backup, "FEAT-0015"),
    ("restore", "restore an archive and verify it", _build_restore, "FEAT-0015"),
)

# (group, help, ((subcommand, help, builder, feature), ...))
GROUPS: tuple[tuple[str, str, tuple[tuple[str, str, Builder, str], ...]], ...] = (
    (
        "gate",
        "open, rule and list gates",
        (
            ("open", "open a gate on an item or the project", _build_gate_open, "FEAT-0006"),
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
        (
            ("identity", "PreToolUse: pin the caller's role", _no_args, "FEAT-0003"),
            (
                "lane-guard",
                "PreToolUse: deny reads and writes behind a wall",
                _no_args,
                "FEAT-0009",
            ),
        ),
    ),
)

#: Commands that run without a pinned identity (CONTRACT §9): they write no events.
NO_IDENTITY = frozenset(
    {"init", "verify", "show", "list", "gate list", "hook identity", "hook lane-guard"}
)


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

    def who(self) -> Identity:
        """The pinned identity; an internal error if the command was not given one."""
        if self.identity is None:
            raise ForgeError(ExitCode.INTERNAL, "no_identity", f"{self.args.command_name} wrote")
        return self.identity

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
        who = self.who()
        return store.append(
            event_type,
            actor=who.role,
            session=who.session,
            data=data,
            item=item,
            title=title,
        )


def needs_identity(args: argparse.Namespace) -> bool:
    """Whether a parsed command must run under a pinned role."""
    if args.command_name in {"ledger", "migrate"}:
        return not args.check
    return args.command_name not in NO_IDENTITY


def _cmd_init(ctx: Context) -> None:
    args, out = ctx.args, ctx.out
    root = _root_arg(args) or Path.cwd()
    layout = init_project(root, DOMAIN, args.project)
    repo = (layout.state / ".git").is_dir()
    history = (
        "It is a git repository of its own."
        if repo
        else "WARNING: git was not found, so it has no history; install git and run `git init` "
        f"in {DOMAIN.state_dir}/."
    )
    out.result(
        {"ok": True, "root": str(layout.root), "state": str(layout.state), "git": repo},
        f"Initialized {DOMAIN.state_dir}/ in {layout.root}. It is private: "
        f"{DOMAIN.state_dir}/ is in .gitignore and is never committed. {history}",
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
    noun = "event" if result.events == 1 else "events"
    out.result(
        {"ok": True, "events": result.events},
        f"Event log intact: {result.events} {noun}, hash chain verified.",
    )


def _items(ctx: Context) -> Items:
    layout = find_root(DOMAIN, explicit=_root_arg(ctx.args))
    config = load_config(layout, DOMAIN)
    return Items(layout, DOMAIN, ctx.identity, config.data)


def _where(items: Items, item: Item) -> str:
    """``ID — title — path``, the contract's form for an item with a file."""
    path = items.file(item).relative_to(items.layout.root)
    return f"{item.label()} \u2014 {path}"


def _new_fields(args: argparse.Namespace, items: Items, identity: Identity) -> dict[str, Any]:
    """Codersforge's rules for a new item, checked before anything is written."""
    if args.type in NEEDS_SEVERITY and args.severity is None:
        raise ForgeError(
            ExitCode.USAGE, "severity_required", f"a {args.type} needs --severity (CONTRACT §7.3)"
        )
    if args.type not in NEEDS_SEVERITY and args.severity is not None:
        raise ForgeError(
            ExitCode.USAGE,
            "severity_not_allowed",
            f"only {' and '.join(sorted(NEEDS_SEVERITY))} items have a severity",
        )
    known = items.all() if (args.epic or args.depends_on) else {}
    if args.epic:
        if args.type == "epic":
            raise ForgeError(ExitCode.USAGE, "epic_in_epic", "an epic cannot belong to an epic")
        parse_id(args.epic)
        parent = known.get(args.epic)
        if parent is None:
            raise ForgeError(ExitCode.NOT_FOUND, "item_not_found", f"no item {args.epic}")
        if parent.type != "epic":
            raise ForgeError(
                ExitCode.USAGE, "not_an_epic", f"{parent.label()} is a {parent.type}, not an epic"
            )
    depends_on = list(dict.fromkeys(args.depends_on))
    for dep in depends_on:
        parse_id(dep)
        if dep not in known:
            raise ForgeError(ExitCode.NOT_FOUND, "item_not_found", f"no item {dep}")
    # Trust records where the request came from (CONTRACT §4). `new` never makes
    # external items: those arrive through import.
    trust = "operator" if identity.role in {"operator", "orchestrator"} else "trusted"
    return {
        "epic": args.epic,
        "priority": args.priority,
        "severity": args.severity,
        "depends_on": depends_on,
        "trust": trust,
    }


def _cmd_new(ctx: Context) -> None:
    items = _items(ctx)
    fields = _new_fields(ctx.args, items, ctx.who())
    item = items.create(ctx.args.type, ctx.args.title, fields)
    ctx.out.result(item.as_dict(), f"Created {_where(items, item)}")


def _cmd_rename(ctx: Context) -> None:
    items = _items(ctx)
    item, old = items.rename(ctx.args.id, ctx.args.title)
    if old == item.title:
        ctx.out.result(item.as_dict(), f"Unchanged: {item.label()}")
    else:
        ctx.out.result(item.as_dict(), f"Renamed {item.label()} (was: {old})")


def _cmd_archive(ctx: Context) -> None:
    layout, config = _layout_and_config(ctx)
    done = Archiver(layout, DOMAIN, ctx.who(), config).archive(ctx.args.id)
    rollup = (layout.state / done.item.path).relative_to(layout.root)
    removed = f"{DOMAIN.state_dir}/{done.removed}"
    if done.finished:
        message = f"Finished archiving {done.item.label()}: removed {removed}, kept {rollup}"
    else:
        count = len(done.files)
        noun = "file" if count == 1 else "files"
        message = (
            f"Archived {done.item.label()} ({done.previous_state}) \u2192 {rollup}; "
            f"{count} {noun} rolled up, {removed} removed"
        )
    ctx.out.result(done.as_dict(), message)


def _cmd_move(ctx: Context) -> None:
    items = _items(ctx)
    item, old = items.move(ctx.args.id, ctx.args.state, ctx.args.note)
    ctx.out.result(
        {**item.as_dict(), "from": old},
        f"Moved {item.label()}: {old} \u2192 {item.state}",
    )


def _cmd_assign(ctx: Context) -> None:
    items = _items(ctx)
    item = items.assign(ctx.args.id, ctx.args.role, ctx.args.task)
    ctx.out.result(item.as_dict(), f"Assigned {item.label()} to {item.assignee}")


def _gates(ctx: Context) -> Gates:
    layout = find_root(DOMAIN, explicit=_root_arg(ctx.args))
    config = load_config(layout, DOMAIN)
    return Gates(layout, DOMAIN, ctx.identity, config.data)


def _gate_line(gate: Gate, titles: Mapping[str, str]) -> str:
    """``GATE-ID — summary — on ID — title — status``; desk-only is marked."""
    on = f" \u2014 on {gate.item} \u2014 {titles.get(gate.item, '?')}" if gate.item else ""
    desk = " (desk-only)" if gate.desk_only else ""
    return f"{gate.id} \u2014 {gate.summary}{on} \u2014 {gate.status()}{desk}"


def _titles(gates: Gates) -> dict[str, str]:
    return {i.id: i.title for i in Items(gates.layout, DOMAIN).all().values()}


def _cmd_gate_open(ctx: Context) -> None:
    gates = _gates(ctx)
    gate = gates.open(ctx.args.kind, ctx.args.id, ctx.args.summary, ctx.args.option)
    ctx.out.result(gate.as_dict(), f"Opened {_gate_line(gate, _titles(gates))}")


def _cmd_gate_rule(ctx: Context) -> None:
    gates = _gates(ctx)
    who = ctx.who()
    channel = ctx.args.channel or ("tui" if who.session == "tui" else "console")
    gate = gates.rule(
        ctx.args.gate,
        ctx.args.ruling,
        channel=channel,
        target=ctx.args.target,
        note=ctx.args.note,
        review_by=ctx.args.review_by,
        party=ctx.args.party,
    )
    ctx.out.result(gate.as_dict(), f"Ruled {_gate_line(gate, _titles(gates))}")


def _cmd_gate_list(ctx: Context) -> None:
    gates = _gates(ctx)
    found = [
        g
        for g in gates.all().values()
        if (not ctx.args.open or g.is_open) and (ctx.args.item is None or g.item == ctx.args.item)
    ]
    titles = _titles(gates)
    lines = [_gate_line(g, titles) for g in found] or ["No gates."]
    ctx.out.result({"gates": [g.as_dict() for g in found]}, "\n".join(lines))


def _layout_and_config(ctx: Context) -> tuple[Layout, Mapping[str, Any]]:
    layout = find_root(DOMAIN, explicit=_root_arg(ctx.args))
    return layout, load_config(layout, DOMAIN).data


def _cmd_finding_add(ctx: Context) -> None:
    layout, _ = _layout_and_config(ctx)
    found = Findings(layout, DOMAIN, ctx.identity).add(
        ctx.args.id, ctx.args.severity, ctx.args.summary, rule=ctx.args.rule, at=ctx.args.at
    )
    where = f" at {found.at}" if found.at else ""
    ctx.out.result(
        found.as_dict(), f"Raised {found.id} \u2014 {found.severity} \u2014 {found.summary}{where}"
    )


def _cmd_finding_resolve(ctx: Context) -> None:
    layout, _ = _layout_and_config(ctx)
    found = Findings(layout, DOMAIN, ctx.identity).resolve(ctx.args.finding, ctx.args.how)
    ctx.out.result(
        found.as_dict(), f"Resolved {found.id} \u2014 {found.summary} \u2014 {found.status()}"
    )


def _cmd_lesson_add(ctx: Context) -> None:
    layout, _ = _layout_and_config(ctx)
    lesson = Lessons(layout, DOMAIN, ctx.identity).add(
        ctx.args.summary, from_item=ctx.args.from_item, tags=ctx.args.tag
    )
    ctx.out.result(lesson.as_dict(), f"Recorded {lesson.label()}")


def _cmd_msg_send(ctx: Context) -> None:
    layout, config = _layout_and_config(ctx)
    message = Messages(layout, DOMAIN, ctx.identity, config).send(
        ctx.args.sender,
        ctx.args.to,
        ctx.args.kind,
        ctx.args.body,
        priority=ctx.args.priority,
        reply_to=ctx.args.reply_to,
    )
    ctx.out.result(message.as_dict(), f"Relayed {message.label()} \u2014 {message.outcome}")


def _cmd_msg_state(ctx: Context) -> None:
    layout, config = _layout_and_config(ctx)
    message = Messages(layout, DOMAIN, ctx.identity, config).set_state(
        ctx.args.msg, ctx.args.state, until=ctx.args.until
    )
    until = f" until {message.until}" if message.until else ""
    ctx.out.result(message.as_dict(), f"{message.label()} \u2014 {message.state}{until}")


def _cmd_show(ctx: Context) -> None:
    layout, _ = _layout_and_config(ctx)
    events = list(EventStore(layout, DOMAIN).events())
    if ctx.args.id.startswith("LESSON-"):
        lessons = Lessons(layout, DOMAIN)
        lesson = lessons.all().get(ctx.args.id)
        if lesson is None:
            raise ForgeError(ExitCode.NOT_FOUND, "lesson_not_found", f"no lesson {ctx.args.id}")
        tags = f" [{', '.join(lesson.tags)}]" if lesson.tags else ""
        source = f" \u2014 from {lesson.from_item}" if lesson.from_item else ""
        ctx.out.result(lesson.as_dict(), f"{lesson.label()}{tags}{source}")
        return
    view = describe_item(events, DOMAIN, ctx.args.id)
    item = view.item
    path = (layout.state / item.path).relative_to(layout.root)
    facts = [item.type, item.state, f"priority {item.fields.get('priority', 'normal')}"]
    if item.fields.get("severity"):
        facts.append(f"severity {item.fields['severity']}")
    if item.fields.get("epic"):
        facts.append(f"epic {item.fields['epic']}")
    if item.assignee:
        facts.append(f"assigned {item.assignee}")
    lines = [f"{item.label()} \u2014 {path}", "  " + " \u00b7 ".join(facts)]
    sections = (
        ("Gates", [f"{g.id} \u2014 {g.summary} \u2014 {g.status()}" for g in view.gates]),
        (
            "Findings",
            [
                f"{f.id} \u2014 {f.severity} \u2014 {f.summary} \u2014 {f.status()}"
                for f in view.findings
            ],
        ),
        ("Lessons", [x.label() for x in view.lessons]),
        (
            "History",
            [
                f"{h['ts'][:16].replace('T', ' ')} {h['actor']}: {h['from']} \u2192 {h['to']}"
                for h in view.history
            ],
        ),
    )
    for title, rows in sections:
        if rows:
            lines.append(f"{title}:")
            lines.extend(f"  {row}" for row in rows)
    ctx.out.result(view.as_dict(), "\n".join(lines))


def _cmd_list(ctx: Context) -> None:
    layout, _ = _layout_and_config(ctx)
    require_type(DOMAIN, ctx.args.type)
    found = Index(layout, DOMAIN).items(
        type_name=ctx.args.type,
        state=ctx.args.state,
        epic=ctx.args.epic,
        open_only=ctx.args.open,
    )
    dash = " \u2014 "
    lines = [dash.join((i.id, i.title, i.state, i.type)) for i in found] or ["No items."]
    ctx.out.result({"items": [i.as_dict() for i in found]}, "\n".join(lines))


def _cmd_reindex(ctx: Context) -> None:
    layout, _ = _layout_and_config(ctx)
    index = Index(layout, DOMAIN)
    repair = index.reindex()
    count = len(index.items())
    lines = [f"Rebuilt the index: {count} items."]
    if repair.states_fixed:
        lines.append(f"Front-matter corrected from the log: {', '.join(repair.states_fixed)}")
    if repair.files_recreated:
        lines.append(f"Item files recreated from the log: {', '.join(repair.files_recreated)}")
    doc = {
        "items": count,
        "states_fixed": list(repair.states_fixed),
        "files_recreated": list(repair.files_recreated),
        "archives_damaged": list(repair.archives_damaged),
    }
    if repair.archives_damaged:
        # A rollup is the only copy of a closed item's files: never rebuilt, always loud.
        raise ForgeError(
            ExitCode.DATA,
            "archive_damaged",
            "missing or not matching the log: "
            + ", ".join(f"{DOMAIN.state_dir}/archive/{i}.md" for i in repair.archives_damaged)
            + "; restore them from a backup",
        )
    ctx.out.result(doc, "\n".join(lines))


def _cmd_ledger(ctx: Context) -> None:
    layout, config = _layout_and_config(ctx)
    ledger = Ledger(layout, DOMAIN, str(config["project"]))
    events = list(EventStore(layout, DOMAIN).events())
    names = [f"{DOMAIN.state_dir}/{name}" for name in ledger.paths()]
    if ctx.args.check:
        stale = ledger.stale(events)
        if stale:
            raise ForgeError(
                ExitCode.REFUSED,
                "ledger_stale",
                f"out of date: {', '.join(stale)}; run `{DOMAIN.name} ledger`",
            )
        ctx.out.result({"stale": []}, f"Current: {', '.join(names)}")
        return
    changed = ledger.write(events)
    message = f"Wrote {', '.join(changed)}" if changed else f"Already current: {', '.join(names)}"
    ctx.out.result({"changed": changed}, message)


def _cmd_backup(ctx: Context) -> None:
    layout, config = _layout_and_config(ctx)
    settings = config["backup"]
    to = ctx.args.to or settings["dir"]
    if not to:
        raise ForgeError(
            ExitCode.USAGE,
            "no_backup_dir",
            "name a folder outside the project: --to DIR, or backup.dir in config.yaml",
        )
    recipients = ctx.args.recipient or list(settings["recipients"])
    made = Backups(layout, DOMAIN, ctx.who()).create(Path(to), recipients, str(config["project"]))
    noun = "recipient" if made.recipients == 1 else "recipients"
    message = (
        f"Backed up {DOMAIN.state_dir}/ ({made.events} events, {made.files} files) "
        f"\u2192 {made.path}, encrypted to {made.recipients} {noun}"
    )
    if not made.chain_ok:
        message += f"\nWARNING: the event log's hash chain is broken; run `{DOMAIN.name} verify`"
    ctx.out.result(made.as_dict(), message)


def _cmd_restore(ctx: Context) -> None:
    root = _root_arg(ctx.args) or Path.cwd()
    layout = Layout.at(root, DOMAIN)
    done = Backups(layout, DOMAIN, ctx.who()).restore(
        Path(ctx.args.archive), Path(ctx.args.identity)
    )
    ctx.out.result(
        done.as_dict(),
        f"Restored {DOMAIN.state_dir}/ from {done.archive.name} (made {done.created}): "
        f"{done.events} events and {done.files} files verified",
    )


def _describe_plan(plan: Plan) -> str:
    parts = []
    if plan.events:
        parts.append(f"{plan.events} event{'s' if plan.events != 1 else ''}")
    if plan.items:
        ids = ", ".join(i for i, _ in plan.items)
        parts.append(f"{len(plan.items)} item file{'s' if len(plan.items) != 1 else ''} ({ids})")
    if plan.config:
        parts.append("config.yaml")
    return ", ".join(parts)


def _cmd_migrate(ctx: Context) -> None:
    layout, config = _layout_and_config(ctx)
    migrator = Migrator(layout, DOMAIN, ctx.identity, config)
    if ctx.args.check:
        plan = migrator.plan()
        if not plan.empty:
            raise ForgeError(
                ExitCode.REFUSED,
                "migration_needed",
                f"older than this release: {_describe_plan(plan)}; "
                f"run `{DOMAIN.name} migrate` as the operator",
            )
        ctx.out.result(plan.as_dict(), "Nothing to migrate: every record is current")
        return
    done = migrator.run()
    if done.backup is None:
        ctx.out.result(done.as_dict(), "Nothing to migrate: every record is current")
        return
    ctx.out.result(
        done.as_dict(),
        f"Migrated {_describe_plan(done.plan)}. Originals are in {DOMAIN.state_dir}/{done.backup}/",
    )


def _cmd_hook_lane_guard(_: Context) -> None:
    response = run_hook(DOMAIN, sys.stdin.read(), lane_guard_hook)
    if response:
        sys.stdout.write(response + "\n")


def _cmd_hook_identity(_: Context) -> None:
    # Hook output is Claude Code's format, not ours: print it as-is, or nothing.
    response = run_hook(DOMAIN, sys.stdin.read())
    if response:
        sys.stdout.write(response + "\n")


HANDLERS: dict[str, Callable[[Context], None]] = {
    "init": _cmd_init,
    "verify": _cmd_verify,
    "new": _cmd_new,
    "move": _cmd_move,
    "archive": _cmd_archive,
    "rename": _cmd_rename,
    "assign": _cmd_assign,
    "gate open": _cmd_gate_open,
    "gate rule": _cmd_gate_rule,
    "gate list": _cmd_gate_list,
    "finding add": _cmd_finding_add,
    "finding resolve": _cmd_finding_resolve,
    "lesson add": _cmd_lesson_add,
    "show": _cmd_show,
    "list": _cmd_list,
    "reindex": _cmd_reindex,
    "ledger": _cmd_ledger,
    "migrate": _cmd_migrate,
    "backup": _cmd_backup,
    "restore": _cmd_restore,
    "msg send": _cmd_msg_send,
    "msg state": _cmd_msg_state,
    "hook identity": _cmd_hook_identity,
    "hook lane-guard": _cmd_hook_lane_guard,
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
