# Vendored from pluginforge. Do not edit here; change pluginforge and re-vendor.
# SPDX-License-Identifier: Apache-2.0
"""Shared fixtures: a throwaway domain and an initialized project."""

from __future__ import annotations

from pathlib import Path

import pytest

from codersforge._core.config import init_project
from codersforge._core.domain import Domain
from codersforge._core.events import EventStore
from codersforge._core.paths import Layout
from codersforge._core.schema import Field

TEST_DOMAIN = Domain(
    name="testforge",
    title="Testforge",
    state_dir=".testforge",
    env_prefix="TESTFORGE",
    event_types=("widget_made",),
    roles=("developer", "verifier"),
    config_schema={
        "widgets": Field(
            "section",
            children={
                "max": Field("int", default=3, minimum=1),
                "colors": Field("list", default=[], item=Field("str")),
            },
        ),
    },
    default_config="widgets:\n  max: 3\n",
)


@pytest.fixture
def domain() -> Domain:
    return TEST_DOMAIN


@pytest.fixture
def layout(tmp_path: Path, domain: Domain) -> Layout:
    return init_project(tmp_path, domain, "demo")


@pytest.fixture
def store(layout: Layout, domain: Domain) -> EventStore:
    return EventStore(layout, domain, lock_timeout=2.0)
