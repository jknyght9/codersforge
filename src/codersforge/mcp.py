# SPDX-License-Identifier: Apache-2.0
"""The ``codersforge-mcp`` server: Codersforge's commands as typed MCP tools."""

from __future__ import annotations

from teaimforge.mcp_server import serve

from codersforge.cli import APP


def main() -> None:  # pragma: no cover - runs as a stdio server
    serve(APP)
