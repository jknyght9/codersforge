# SPDX-License-Identifier: Apache-2.0
"""Codersforge as a teaimforge team: its name, state folder and config keys."""

from __future__ import annotations

from importlib.resources import files
from types import MappingProxyType

from teaimforge.domain import Domain, GateKind, ItemType, MessageRule, Parent, Wall
from teaimforge.schema import Field
from teaimforge.workflow import BUILTIN_CHECKS, load_workflows

from codersforge.checks import CHECKS

#: Team roles (CONTRACT §9). The core adds ``orchestrator`` and ``operator``.
ROLES = (
    "product-analyst",
    "architect",
    "test-engineer",
    "developer",
    "verifier",
    "data-analyst",
    "tech-writer",
    "presenter",
    "security-auditor",
)

PRIORITIES = ("urgent", "high", "normal", "low")
SEVERITIES = ("critical", "high", "medium", "low")
TRUST = ("operator", "trusted", "external")

#: Item types (CONTRACT §3.1, §4). Bugs and security findings carry a severity.
#: Every item but an epic may belong to one (CONTRACT §4).
IN_EPIC = Parent("epic", ("epic",))

ITEM_TYPES = (
    ItemType("epic", "EPIC", path="epics/{id}/epic.md"),
    ItemType("feature", "FEAT", parent=IN_EPIC),
    ItemType("bug", "BUG", parent=IN_EPIC),
    ItemType("chore", "CHORE", parent=IN_EPIC),
    ItemType("refactor", "REFAC", parent=IN_EPIC),
    ItemType("spike", "SPIKE", parent=IN_EPIC),
    ItemType("sec", "SEC", path="active/{id}/finding.md", initial_state="OPEN", parent=IN_EPIC),
)
NEEDS_SEVERITY = frozenset({"bug", "sec"})

#: Front-matter fields after the core's (CONTRACT §4), in file order.
ITEM_SCHEMA = MappingProxyType(
    {
        "epic": Field("str", nullable=True),
        "priority": Field("enum", default="normal", choices=PRIORITIES),
        "severity": Field("enum", nullable=True, choices=SEVERITIES),
        "release": Field("str", nullable=True),
        "depends_on": Field("list", default=[], item=Field("str")),
        "rules": Field("list", default=[], item=Field("str")),
        "tags": Field("list", default=[], item=Field("str")),
        "trust": Field("enum", default="operator", choices=TRUST),
    }
)

REVISE_TARGETS = ("requirements", "implementation")
#: NIST SP 800-39 risk responses.
RISK_RESPONSES = ("accept", "avoid", "mitigate", "share", "transfer")
#: Assessment outcomes that close a finding without a response.
NOT_A_RISK = ("false_positive", "duplicate", "not_applicable")
_DECIDE = ("accept", "revise", "reject")
_YES_NO = ("accept", "reject")

#: Gate kinds (CONTRACT §7.1).
GATE_KINDS = (
    GateKind("CHARTER", _DECIDE, project=True),
    GateKind("ONBOARD", ("accept", "revise"), project=True),
    GateKind("G0", _DECIDE, item_types=("epic",)),
    GateKind("G1", _DECIDE, item_types=("feature", "bug")),
    GateKind("DEP", _YES_NO),
    GateKind("PACK", _YES_NO, project=True),
    GateKind("MCP", _YES_NO, project=True),
    GateKind("WORKFLOW", _YES_NO, project=True),
    GateKind("CONTAINER", _YES_NO),
    # Security findings follow NIST SP 800-39 risk responses (CONTRACT §7.4).
    GateKind(
        "RESPONSE",
        RISK_RESPONSES,
        item_types=("sec",),
        note_required=RISK_RESPONSES,
        review_required=("accept", "share", "transfer"),
        party_required=("share", "transfer"),
    ),
    GateKind("RESIDUAL", _YES_NO, item_types=("sec",), note_required=("accept",)),
    GateKind(
        "NOT_A_RISK",
        (*NOT_A_RISK, "reject"),
        item_types=("sec",),
        passing=NOT_A_RISK,
        note_required=NOT_A_RISK,
    ),
    GateKind("ESC", _YES_NO, note_required=_YES_NO),
    GateKind("RUN", _YES_NO),
    GateKind(
        "G2",
        _DECIDE,
        item_types=("feature", "bug", "chore", "refactor", "spike"),
        revise_targets=REVISE_TARGETS,
    ),
    GateKind("EPIC_REVIEW", ("accept", "revise"), item_types=("epic",)),
)

#: Gates that are always ruled at the desk. config.yaml notify.desk_only can add more.
DESK_ONLY = ("CHARTER", "WORKFLOW", "MCP", "PACK")
#: Every gate on these items is ruled at the desk, whatever its kind.
DESK_ONLY_ITEM_TYPES = ("sec",)

#: Who may message whom (CONTRACT §8.3); every other pair is denied. In
#: particular nobody messages the Security Auditor or the operator, and the
#: Developer cannot message the Verifier.
MESSAGE_RULES = (
    MessageRule(("product-analyst",), ("architect",)),
    MessageRule(("architect",), ("product-analyst", "developer")),
    MessageRule(("developer",), ("architect",)),
    MessageRule(("developer",), ("test-engineer",), ("question",)),
    MessageRule(("test-engineer",), ("developer",), ("answer",)),
    MessageRule(("data-analyst",), ("architect", "developer")),
    MessageRule(("architect", "developer"), ("data-analyst",)),
    MessageRule(("verifier",), ("developer",), ("finding",)),
    MessageRule(("security-auditor",), ("*",), ("finding",)),
)

#: Walls (CONTRACT §9.1). The test-first wall waits for item branches (EPIC-0003).
WALLS = (
    Wall(
        "verifier",
        ("verifier",),
        read=("{state}/active/{item}/notes/**",),
        write=("{state}/active/{item}/notes/**",),
        while_states=("VERIFY",),
        reason="the Verifier judges the result against the spec, not the Developer's notes",
    ),
    Wall(
        "auditor",
        ("*",),
        exempt=("security-auditor",),
        write=("{state}/security/**", "{state}/active/SEC-*/**"),
        item_types=("sec",),
        reason="only the Security Auditor records security findings",
    ),
    Wall(
        "state",
        ("*",),
        read=("{state}/events.jsonl", "{state}/migrations/**", "{state}/.git/**"),
        write=(
            "{state}/events.jsonl",
            "{state}/.lock",
            "{state}/.index.sqlite",
            "{state}/LEDGER.md",
            "{state}/insights/INSIGHTS.md",
            "{state}/archive/**",
            "{state}/migrations/**",
            "{state}/.git/**",
            "{state}/.gitignore",
            "{state}/config.yaml",
            ".claude/**",
            ".mcp.json",
            "~/.claude/**",
        ),
        reason="change these through codersforge or an operator decision",
    ),
)

#: Section titles for the generated CONTRACT §6.
WORKFLOW_TITLES = {
    "epic": "Epic",
    "feature": "Feature",
    "bug": "Bug",
    "chore": "Chore",
    "refactor": "Refactor",
    "spike": "Spike",
    "sec": "Security finding",
}

WORKFLOWS_FILE = "workflows.yaml"
WORKFLOWS = load_workflows(
    files("codersforge").joinpath(WORKFLOWS_FILE).read_text(encoding="utf-8"),
    WORKFLOWS_FILE,
    {**BUILTIN_CHECKS, **CHECKS},
)

_MCP_SERVER = Field(
    "section",
    children={
        "source": Field("str", required=True),
        "transport": Field("enum", default="stdio", choices=("stdio", "http")),
        "args": Field("list", default=[], item=Field("str")),
        "roles": Field("list", default=[], item=Field("str")),
        "env": Field("list", default=[], item=Field("str")),
        "access": Field("enum", default="read-only", choices=("read-only", "read-write")),
        "target": Field("enum", default="dev", choices=("local", "dev")),
    },
)

CONFIG_SCHEMA = MappingProxyType(
    {
        "packs": Field("map", default={}, item=Field("str")),
        "checks": Field("map", default={}, item=Field("str")),
        "coverage_min_changed_lines": Field("int", default=80, minimum=0),
        "mcp": Field("map", default={}, item=_MCP_SERVER),
        # Ignored: a role's model is the `model:` line of its agent file. Kept so
        # configs copied from the 0.1 and 0.2 docs still load; removed by a migration
        # once a team can version its own config.
        "models": Field("map", default={}, item=Field("str")),
        # Where the team's work is published (DESIGN §14).
        "publish": Field(
            "section",
            children={
                "kind": Field("enum", default="none", choices=("none", "github", "forgejo")),
                "repo": Field("str", default=None),
                "mode": Field("enum", default="push", choices=("push", "push+intake")),
                "sanitize": Field("str", default="none"),
            },
        ),
        "security": Field(
            "section",
            children={
                "schedule": Field("str", default="weekly"),
                "severity_scale": Field("enum", default="cvss-4.0", choices=("cvss-4.0",)),
                "kev_is_critical": Field("bool", default=True),
                "deadlines": Field(
                    "section",
                    children={
                        "critical": Field("duration", default="immediate"),
                        "high": Field("duration", default="immediate"),
                        "medium": Field("duration", default="15d"),
                        "low": Field("duration", default="30d"),
                    },
                ),
                "cooldown_days": Field("int", default=7, minimum=0),
                "licenses_allowed": Field(
                    "list",
                    default=["MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC"],
                    item=Field("str"),
                ),
                "framework": Field("str", default="nist-ssdf-1.1"),
            },
        ),
        "quality": Field(
            "section",
            children={
                "schedule": Field("str", default="monthly"),
                "max_cyclomatic_complexity": Field("int", default=10, minimum=1),
                "max_duplication_pct": Field("int", default=3, minimum=0),
            },
        ),
    }
)

#: Codersforge's rules for its agents, given after the core's charter (DESIGN §2).
RULES = (
    "Nothing grades its own work: acceptance tests are written blind to the"
    " implementation, and verification and security auditing are done by other roles.",
    "Every loop is bounded: past its limit, stop and escalate to the operator.",
    "Merge and release are the operator's; no role merges to main, tags or publishes.",
    "Name things in full: every reference is `ID — title — path`, never a bare ID.",
)

#: Codersforge's own limits; they join the ``limits`` section of config.yaml.
LIMITS = MappingProxyType(
    {
        # Developer and checks, per task.
        "build_attempts": Field("int", default=5, minimum=1),
        # Passes through VERIFY per item (entry_limits below).
        "verify_cycles": Field("int", default=3, minimum=1),
    }
)

DEFAULT_CONFIG = """\
packs: {}                         # approved at the PACK gate, name: version
checks: {}                        # name: command; must match CI exactly
coverage_min_changed_lines: 80
security:
  deadlines: {critical: immediate, high: immediate, medium: 15d, low: 30d}
  cooldown_days: 7
"""

DOMAIN = Domain(
    name="codersforge",
    title="Codersforge",
    state_dir=".codersforge",
    env_prefix="CODERSFORGE",
    event_types=("commit", "pr"),
    roles=ROLES,
    item_types=ITEM_TYPES,
    item_schema=ITEM_SCHEMA,
    workflows=WORKFLOWS,
    checks=CHECKS,
    gate_kinds=GATE_KINDS,
    desk_only=DESK_ONLY,
    desk_only_item_types=DESK_ONLY_ITEM_TYPES,
    severities=SEVERITIES,
    # Security Auditor findings are never accepted as a finding: they become SEC
    # items with a risk response (CONTRACT §7.4).
    finding_sources=("verifier", "security-auditor"),
    no_accept_sources=("security-auditor",),
    message_rules=MESSAGE_RULES,
    walls=WALLS,
    archivers=("presenter",),
    # Each pass through VERIFY is one verify/fix cycle; past limits.verify_cycles the
    # move is refused and escalated (the operator is never refused).
    rules=RULES,
    limits=LIMITS,
    entry_limits={"VERIFY": "verify_cycles"},
    # Rulings made on the git host (DESIGN §14).
    channels=("forge",),
    config_schema=CONFIG_SCHEMA,
    default_config=DEFAULT_CONFIG,
)
