# SPDX-License-Identifier: Apache-2.0
"""Codersforge's workflow checks (CONTRACT §6).

Each is named in ``workflows.yaml``. The core supplies ``gate``,
``gate_revise``, ``gate_if_opened`` and ``field_in``. Conditions that a later
feature will record are ``pending_check``: they refuse, with reason
``condition_unavailable``, until then.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from codersforge._core.workflow import (
    Check,
    CheckContext,
    Outcome,
    gate_history,
    pending_check,
    simple_check,
)


def _for_item(ctx: CheckContext, event_type: str) -> list[Mapping[str, Any]]:
    return [e for e in ctx.events if e["type"] == event_type and e.get("item") == ctx.item.id]


def open_findings(ctx: CheckContext) -> list[str]:
    """IDs of the item's findings that have no ``finding_resolved``."""
    resolved = {e["data"].get("finding_id") for e in _for_item(ctx, "finding_resolved")}
    found = [e["data"].get("finding_id") for e in _for_item(ctx, "finding")]
    return [f for f in dict.fromkeys(found) if f not in resolved]


def _findings_open(ctx: CheckContext) -> Outcome:
    if open_findings(ctx):
        return Outcome(True)
    return Outcome(False, "no findings are open")


def _findings_closed(ctx: CheckContext) -> Outcome:
    still = open_findings(ctx)
    if not still:
        return Outcome(True)
    return Outcome(False, f"open: {', '.join(still)}")


def _checks_pass(ctx: CheckContext) -> Outcome:
    """Every check in ``config.yaml`` has a latest ``check_run`` of ``pass`` for the item."""
    required = list(ctx.config.get("checks") or {})
    latest: dict[str, str] = {}
    for event in _for_item(ctx, "check_run"):
        latest[event["data"].get("check", "")] = event["data"].get("result", "")
    failing = [name for name in required if latest.get(name) != "pass"]
    if not failing:
        return Outcome(True)
    return Outcome(False, ", ".join(f"{n} {latest.get(n, 'not run')}" for n in failing))


def _pr_merged(ctx: CheckContext) -> Outcome:
    if any(e["data"].get("action") == "merged" for e in _for_item(ctx, "pr")):
        return Outcome(True)
    return Outcome(False, "no merged PR recorded")


def _review_due(ctx: CheckContext) -> Outcome:
    """The latest RESPONSE ruling's ``review_by`` date is before today."""
    history = gate_history(ctx.events, ctx.item.id, "RESPONSE")
    ruled = [r for _, r, _ in history if r is not None]
    if not ruled or "review_by" not in ruled[-1]:
        return Outcome(False, "the latest RESPONSE ruling has no review date")
    try:
        until = date.fromisoformat(str(ruled[-1]["review_by"]))
    except ValueError:
        return Outcome(False, f"review date {ruled[-1]['review_by']!r} is not YYYY-MM-DD")
    if until < ctx.today:
        return Outcome(True)
    return Outcome(False, f"under review until {until.isoformat()}")


CHECKS: Mapping[str, Check] = {
    "findings_open": simple_check("findings open", _findings_open),
    "findings_closed": simple_check("no open findings", _findings_closed),
    "checks_pass": simple_check("required checks pass", _checks_pass),
    "pr_merged": simple_check("PR merged", _pr_merged),
    "review_due": simple_check("review date passed", _review_due),
    "criteria_pass": pending_check("all acceptance criteria pass"),
    "integration_failed": pending_check("integration fails"),
    "fix_merged": pending_check("fix or removal merged"),
    "recheck_failed": pending_check("Auditor re-check fails"),
    "recheck_passed": pending_check("Auditor re-check passes"),
}
