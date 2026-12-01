# SPDX-License-Identifier: Apache-2.0
"""The ``codersforge`` command line (CONTRACT §10).

Every generic command comes from the shared core (``codersforge._core.cli``,
vendored from teaimforge). Codersforge adds what is its own: the options on
``new`` (epic, priority, severity, dependencies) and the rules that check them,
filtering ``list`` by epic, and the fields ``show`` prints.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from typing import Any

from codersforge import __version__
from codersforge._core.cli import NO_IDENTITY, App, Context
from codersforge._core.errors import ExitCode, ForgeError
from codersforge._core.identity import Identity
from codersforge._core.items import Items, parse_id
from codersforge.domain import DOMAIN, NEEDS_SEVERITY, PRIORITIES, SEVERITIES

__all__ = [
    "APP",
    "HANDLERS",
    "NO_IDENTITY",
    "PROG",
    "Context",
    "build_parser",
    "command_names",
    "main",
    "needs_identity",
]

PROG = DOMAIN.name


def _new_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--epic", metavar="ID")
    p.add_argument("--priority", choices=PRIORITIES, default="normal")
    p.add_argument("--severity", choices=SEVERITIES)
    p.add_argument("--depends-on", metavar="ID", nargs="+", default=[])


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


APP = App(
    DOMAIN,
    version=__version__,
    description="Codersforge: a gated, multi-agent product team for Claude Code.",
    new_options=_new_options,
    new_fields=_new_fields,
    list_filters=("epic",),
    show_fields=("priority", "severity", "epic"),
)

HANDLERS = APP.handlers
build_parser = APP.build_parser
command_names = APP.command_names
needs_identity = APP.needs_identity


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. Returns the process exit code."""
    return APP.main(argv)
