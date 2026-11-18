# SPDX-License-Identifier: Apache-2.0
"""Codersforge as a Pluginforge domain: its name, state folder and config keys."""

from __future__ import annotations

from types import MappingProxyType

from codersforge._core.domain import Domain
from codersforge._core.schema import Field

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
    config_schema=CONFIG_SCHEMA,
    default_config=DEFAULT_CONFIG,
)
