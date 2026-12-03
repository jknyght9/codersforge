# SPDX-License-Identifier: Apache-2.0
"""The Codersforge domain definition."""

from __future__ import annotations

from pathlib import Path

import pytest
from teaimforge.config import default_config_text, parse_config
from teaimforge.errors import ForgeError

from codersforge.domain import DOMAIN


def test_domain_identity() -> None:
    assert DOMAIN.name == "codersforge"
    assert DOMAIN.state_dir == ".codersforge"
    assert DOMAIN.env("ROLE") == "CODERSFORGE_ROLE"
    assert set(DOMAIN.event_types) == {"commit", "pr"}


def test_default_config_validates_with_codersforge_defaults() -> None:
    config = parse_config(default_config_text(DOMAIN, "app"), DOMAIN, Path("c.yaml"))
    assert config["coverage_min_changed_lines"] == 80
    assert config["security"]["deadlines"]["medium"] == "15d"
    assert config["security"]["framework"] == "nist-ssdf-1.1"
    assert config["quality"]["max_cyclomatic_complexity"] == 10


def test_mcp_servers_are_validated() -> None:
    text = (
        "schema: 1\nproject: app\nmcp:\n  playwright:\n"
        "    source: npm:@playwright/mcp@0.0.1\n    roles: [verifier]\n"
    )
    config = parse_config(text, DOMAIN, Path("c.yaml"))
    assert config["mcp"]["playwright"]["access"] == "read-only"
    with pytest.raises(ForgeError):
        parse_config(text + "    privileged: true\n", DOMAIN, Path("c.yaml"))
