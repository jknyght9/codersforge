# SPDX-License-Identifier: Apache-2.0
"""Generated parts of the docs. ``scripts/gen_docs.py`` writes them; a test checks them."""

from __future__ import annotations

from pathlib import Path

from codersforge._core.workflow import to_markdown
from codersforge.domain import DOMAIN, WORKFLOW_TITLES

BEGIN = "<!-- generated:workflows (scripts/gen_docs.py; edit src/codersforge/workflows.yaml) -->"
END = "<!-- /generated:workflows -->"


def workflows_markdown() -> str:
    """CONTRACT §6's diagrams and condition tables, from ``workflows.yaml``."""
    return to_markdown(DOMAIN.workflows, DOMAIN.all_checks, WORKFLOW_TITLES)


def render(contract: str) -> str:
    """``contract`` with its generated block replaced."""
    start = contract.index(BEGIN) + len(BEGIN)
    end = contract.index(END)
    return contract[:start] + "\n\n" + workflows_markdown() + "\n" + contract[end:]


def update(path: Path) -> bool:
    """Rewrite ``path`` if its generated block is stale. Returns whether it changed."""
    old = path.read_text(encoding="utf-8")
    new = render(old)
    if new != old:
        path.write_text(new, encoding="utf-8")
    return new != old
