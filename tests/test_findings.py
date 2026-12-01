# SPDX-License-Identifier: Apache-2.0
"""Findings, insights and `codersforge show` (FEAT-0007)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from codersforge import cli


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, Any]:
    code = cli.main(["--json", *argv])
    out, _ = capsys.readouterr()
    return code, json.loads(out)


def human(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str]:
    code = cli.main(list(argv))
    out, _ = capsys.readouterr()
    return code, out.strip()


@pytest.fixture
def project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Path:
    cli.main(["--quiet", "init", "--root", str(tmp_path)])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    monkeypatch.delenv("CODERSFORGE_SESSION", raising=False)
    cli.main(["--quiet", "new", "feature", "Login form"])
    capsys.readouterr()
    return tmp_path


def as_role(monkeypatch: pytest.MonkeyPatch, role: str) -> None:
    monkeypatch.setenv("CODERSFORGE_ROLE", role)


def test_severity_outside_the_scale_exits_1(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    as_role(monkeypatch, "verifier")
    assert cli.main(["finding", "add", "FEAT-0001", "x", "--severity", "severe"]) == 1


def test_a_resolved_finding_shows_how_and_who(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    as_role(monkeypatch, "verifier")
    code, out = human(
        capsys,
        "finding", "add", "FEAT-0001", "Password echoed in logs",
        "--severity", "high", "--at", "src/login.py:42",
    )  # fmt: skip
    assert (code, out) == (
        0,
        "Raised FEAT-0001:F1 — high — Password echoed in logs at src/login.py:42",
    )
    code, out = human(capsys, "finding", "resolve", "FEAT-0001:F1", "--how", "fixed")
    assert (code, out) == (
        0,
        "Resolved FEAT-0001:F1 — Password echoed in logs — fixed (verified by verifier)",
    )
    monkeypatch.delenv("CODERSFORGE_ROLE")
    code, out = human(capsys, "show", "FEAT-0001")
    assert code == 0
    assert (
        "  FEAT-0001:F1 — high — Password echoed in logs — fixed (verified by verifier)"
        in out.splitlines()
    )
    code, doc = run(capsys, "show", "FEAT-0001")
    (finding,) = doc["findings"]
    assert (finding["status"], finding["how"], finding["verified_by"]) == (
        "resolved",
        "fixed",
        "verifier",
    )


def test_who_raises_and_who_resolves(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    as_role(monkeypatch, "developer")
    code, doc = run(capsys, "finding", "add", "FEAT-0001", "x", "--severity", "low")
    assert (code, doc["error"]["reason"]) == (2, "cannot_raise_findings")
    as_role(monkeypatch, "security-auditor")
    run(capsys, "finding", "add", "FEAT-0001", "Weak hash", "--severity", "medium")
    as_role(monkeypatch, "verifier")
    code, doc = run(capsys, "finding", "resolve", "FEAT-0001:F1", "--how", "fixed")
    assert (code, doc["error"]["reason"]) == (2, "not_the_source")
    as_role(monkeypatch, "operator")
    code, doc = run(capsys, "finding", "resolve", "FEAT-0001:F1", "--how", "accepted")
    assert (code, doc["error"]["reason"]) == (2, "accept_not_allowed")
    as_role(monkeypatch, "security-auditor")
    code, doc = run(capsys, "finding", "resolve", "FEAT-0001:F1", "--how", "fixed")
    assert (code, doc["verified_by"]) == (0, "security-auditor")


def test_verifier_findings_are_accepted_only_by_the_operator(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    as_role(monkeypatch, "verifier")
    run(capsys, "finding", "add", "FEAT-0001", "Naming", "--severity", "low")
    code, doc = run(capsys, "finding", "resolve", "FEAT-0001:F1", "--how", "accepted")
    assert (code, doc["error"]["reason"]) == (2, "operator_only")
    as_role(monkeypatch, "operator")
    code, doc = run(capsys, "finding", "resolve", "FEAT-0001:F1", "--how", "accepted")
    assert (code, doc["how"]) == (0, "accepted")


def test_insights_and_show(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    as_role(monkeypatch, "developer")
    code, out = human(
        capsys, "insight", "add", "Never log request bodies", "--from", "FEAT-0001",
        "--tag", "auth", "--tag", "logging",
    )  # fmt: skip
    assert (code, out) == (0, "Recorded INSIGHT-0001 — Never log request bodies")
    code, out = human(capsys, "show", "INSIGHT-0001")
    assert out == "INSIGHT-0001 — Never log request bodies [auth, logging] — from FEAT-0001"
    code, doc = run(capsys, "show", "INSIGHT-0009")
    assert (code, doc["error"]["reason"]) == (3, "insight_not_found")
    as_role(monkeypatch, "operator")
    run(capsys, "move", "FEAT-0001", "SPEC")
    run(capsys, "gate", "open", "G1", "FEAT-0001", "--summary", "Spec ready")
    run(capsys, "assign", "FEAT-0001", "developer")
    code, out = human(capsys, "show", "FEAT-0001")
    lines = out.splitlines()
    assert lines[0] == ("FEAT-0001 — Login form — .codersforge/active/FEAT-0001/spec.md")
    assert lines[1] == "  feature · SPEC · priority normal · assigned developer"
    assert "Gates:" in lines
    assert "  FEAT-0001:G1:1 — Spec ready — open" in lines
    assert "  INSIGHT-0001 — Never log request bodies" in lines
    assert lines[-1].endswith("operator: INTAKE → SPEC")
    code, doc = run(capsys, "show", "FEAT-0404")
    assert (code, doc["error"]["reason"]) == (3, "item_not_found")


def test_show_lists_severity_and_epic(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(capsys, "new", "epic", "Core")
    run(capsys, "new", "bug", "Crash", "--severity", "high", "--epic", "EPIC-0001")
    _, out = human(capsys, "show", "BUG-0001")
    assert out.splitlines()[1] == (
        "  bug · INTAKE · priority normal · severity high · epic EPIC-0001"
    )
