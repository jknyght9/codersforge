# SPDX-License-Identifier: Apache-2.0
"""Regenerate the generated parts of docs/CONTRACT.md."""

from __future__ import annotations

from pathlib import Path

from codersforge._docs import update

CONTRACT = Path(__file__).resolve().parent.parent / "docs" / "CONTRACT.md"

if __name__ == "__main__":
    print("updated" if update(CONTRACT) else "already current", CONTRACT.name)
