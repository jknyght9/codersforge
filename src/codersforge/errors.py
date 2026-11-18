# SPDX-License-Identifier: Apache-2.0
"""Exit codes and the error type every command raises (CONTRACT §10.3)."""

from __future__ import annotations

from enum import IntEnum


class ExitCode(IntEnum):
    """Process exit codes. Stable: see CONTRACT §10.3."""

    OK = 0
    USAGE = 1
    REFUSED = 2
    NOT_FOUND = 3
    CONFLICT = 4
    DATA = 5
    INTERNAL = 10


class CodersforgeError(Exception):
    """An error that ends a command with a specific exit code.

    ``reason`` is a short, stable, machine-readable word (for example
    ``missing_identity``); ``detail`` is a human-readable sentence.
    """

    def __init__(self, code: ExitCode, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.reason = reason
        self.detail = detail

    def envelope(self) -> dict[str, dict[str, int | str]]:
        """The ``--json`` error document (CONTRACT §10.3)."""
        return {"error": {"code": int(self.code), "reason": self.reason, "detail": self.detail}}
