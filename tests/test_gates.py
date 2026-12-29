# SPDX-License-Identifier: Apache-2.0
"""Codersforge gates through the CLI (CONTRACT §7, FEAT-0006)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from teaimforge.workflow import gate_kind_of

from codersforge import cli
from codersforge.domain import DOMAIN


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
    capsys.readouterr()
    return tmp_path


def as_role(monkeypatch: pytest.MonkeyPatch, role: str) -> None:
    monkeypatch.setenv("CODERSFORGE_ROLE", role)


def test_g1_lets_a_feature_leave_spec(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "new", "feature", "Login")
    run(capsys, "move", "FEAT-0001", "SPEC")
    as_role(monkeypatch, "orchestrator")
    code, out = human(capsys, "gate", "open", "G1", "FEAT-0001", "--summary", "Spec ready")
    assert (code, out) == (
        0,
        "Opened FEAT-0001:G1:1 — Spec ready — on FEAT-0001 — Login — open",
    )
    code, doc = run(capsys, "move", "FEAT-0001", "PLAN")
    assert (code, doc["error"]["reason"]) == (2, "gate_not_ruled")
    assert "FEAT-0001:G1:1 has not been ruled" in doc["error"]["detail"]
    as_role(monkeypatch, "operator")
    code, out = human(capsys, "gate", "rule", "FEAT-0001:G1:1", "accept")
    assert (code, out.endswith("— ruled accept")) == (0, True)
    as_role(monkeypatch, "orchestrator")
    code, doc = run(capsys, "move", "FEAT-0001", "PLAN")
    assert (code, doc["state"]) == (0, "PLAN")


def test_only_the_operator_rules(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "new", "feature", "Login")
    run(capsys, "gate", "open", "G1", "FEAT-0001", "--summary", "Spec ready")
    for role in ("developer", "orchestrator", "security-auditor"):
        as_role(monkeypatch, role)
        code, doc = run(capsys, "gate", "rule", "FEAT-0001:G1:1", "accept", "--channel", "tui")
        assert (code, doc["error"]["reason"]) == (2, "operator_only")


def test_desk_only_gates_refuse_remote_channels(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, doc = run(capsys, "gate", "open", "CHARTER", "--summary", "Charter v2")
    assert (code, doc["id"], doc["item"], doc["desk_only"]) == (0, "CHARTER:1", None, True)
    code, doc = run(capsys, "gate", "rule", "CHARTER:1", "accept", "--channel", "ntfy")
    assert (code, doc["error"]["reason"]) == (2, "desk_only")
    code, doc = run(capsys, "gate", "rule", "CHARTER:1", "accept", "--channel", "console")
    assert (code, doc["ruling"]["channel"]) == (0, "console")


def test_g2_revise_needs_a_target(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(capsys, "new", "feature", "Login")
    run(capsys, "gate", "open", "G2", "FEAT-0001", "--summary", "Packet ready")
    code, doc = run(capsys, "gate", "rule", "FEAT-0001:G2:1", "revise")
    assert (code, doc["error"]["reason"]) == (1, "target_required")
    code, doc = run(
        capsys, "gate", "rule", "FEAT-0001:G2:1", "revise", "--target", "implementation"
    )
    assert (code, doc["ruling"]["revise_target"]) == (0, "implementation")


@pytest.mark.parametrize("severity", ["critical", "high", "medium", "low"])
@pytest.mark.parametrize("kind", ["RESPONSE", "DEP", "ESC", "CONTAINER"])
def test_every_gate_on_a_security_finding_is_desk_only(
    project: Path, capsys: pytest.CaptureFixture[str], severity: str, kind: str
) -> None:
    run(capsys, "new", "sec", "Token in logs", "--severity", severity)
    code, doc = run(capsys, "gate", "open", kind, "SEC-0001", "--summary", "Decide")
    assert (code, doc["desk_only"]) == (0, True)


@pytest.mark.parametrize("state", ["ABANDONED", "PARKED"])
def test_security_findings_are_never_abandoned_or_parked(
    project: Path, capsys: pytest.CaptureFixture[str], state: str
) -> None:
    run(capsys, "new", "sec", "Token in logs", "--severity", "low")
    code, doc = run(capsys, "move", "SEC-0001", state, "--note", "go away")
    assert (code, doc["error"]["reason"]) == (2, "transition_not_allowed")
    assert "ABANDON" not in {k.name for k in DOMAIN.gate_kinds}


def respond(capsys: pytest.CaptureFixture[str], ruling: str, *extra: str, n: int = 1) -> Any:
    run(capsys, "gate", "open", "RESPONSE", "SEC-0001", "--summary", "Respond")
    return run(capsys, "gate", "rule", f"SEC-0001:RESPONSE:{n}", ruling, *extra)


def test_mitigating_a_finding(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(capsys, "new", "sec", "SQL injection", "--severity", "critical")
    code, doc = run(capsys, "move", "SEC-0001", "MITIGATING")
    assert (code, doc["error"]["reason"]) == (2, "gate_not_ruled")
    run(capsys, "gate", "open", "RESPONSE", "SEC-0001", "--summary", "Respond")
    gate_id = "SEC-0001:RESPONSE:1"
    code, doc = run(capsys, "gate", "rule", gate_id, "mitigate", "--channel", "slack")
    assert doc["error"]["reason"] == "desk_only"
    code, doc = run(capsys, "gate", "rule", gate_id, "mitigate")
    assert (code, doc["error"]["reason"]) == (1, "note_required")
    run(capsys, "gate", "rule", gate_id, "mitigate", "--note", "parameterize")
    code, doc = run(capsys, "move", "SEC-0001", "MITIGATING")
    assert (code, doc["state"]) == (0, "MITIGATING")
    code, doc = run(capsys, "move", "SEC-0001", "VERIFYING")
    assert (code, doc["error"]["reason"]) == (2, "condition_unavailable")


@pytest.mark.parametrize(
    ("ruling", "extra", "state"),
    [
        ("accept", ["--review-by", "2099-01-01"], "ACCEPTED"),
        ("share", ["--review-by", "2099-01-01", "--party", "Upstream"], "SHARED"),
        ("transfer", ["--review-by", "2099-01-01", "--party", "Insurer"], "TRANSFERRED"),
        ("avoid", [], "AVOIDING"),
    ],
)
def test_each_risk_response_has_its_state(
    project: Path, capsys: pytest.CaptureFixture[str], ruling: str, extra: list[str], state: str
) -> None:
    run(capsys, "new", "sec", "Old TLS", "--severity", "medium")
    code, doc = respond(capsys, ruling, "--note", "decided", *extra)
    assert code == 0, doc
    code, doc = run(capsys, "move", "SEC-0001", state)
    assert (code, doc["state"]) == (0, state)


@pytest.mark.parametrize(
    ("ruling", "extra", "reason"),
    [
        ("accept", [], "review_by_required"),
        ("share", ["--review-by", "2099-01-01"], "party_required"),
        ("avoid", ["--review-by", "2099-01-01"], "review_by_not_allowed"),
        ("mitigate", ["--party", "x"], "party_not_allowed"),
        ("abandon", [], "invalid_ruling"),
    ],
)
def test_risk_responses_need_their_fields(
    project: Path, capsys: pytest.CaptureFixture[str], ruling: str, extra: list[str], reason: str
) -> None:
    run(capsys, "new", "sec", "Old TLS", "--severity", "medium")
    code, doc = respond(capsys, ruling, "--note", "n", *extra)
    assert (code, doc["error"]["reason"]) == (1, reason)


def test_a_response_can_be_reconsidered(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(capsys, "new", "sec", "Old TLS", "--severity", "medium")
    respond(capsys, "accept", "--note", "legacy clients", "--review-by", "2099-01-01")
    run(capsys, "move", "SEC-0001", "ACCEPTED")
    code, doc = run(capsys, "move", "SEC-0001", "OPEN")
    assert (code, doc["error"]["reason"]) == (2, "gate_not_ruled")
    run(capsys, "gate", "open", "RESPONSE", "SEC-0001", "--summary", "Fix it after all")
    code, doc = run(capsys, "move", "SEC-0001", "OPEN")
    assert (code, doc["state"]) == (0, "OPEN")
    run(capsys, "gate", "rule", "SEC-0001:RESPONSE:2", "mitigate", "--note", "upgrade")
    code, doc = run(capsys, "move", "SEC-0001", "MITIGATING")
    assert (code, doc["state"]) == (0, "MITIGATING")


@pytest.mark.parametrize("ruling", ["false_positive", "duplicate", "not_applicable"])
def test_a_finding_that_is_not_a_risk_closes_with_evidence(
    project: Path, capsys: pytest.CaptureFixture[str], ruling: str
) -> None:
    run(capsys, "new", "sec", "Scanner says XSS", "--severity", "high")
    run(capsys, "gate", "open", "NOT_A_RISK", "SEC-0001", "--summary", "Assessment")
    code, doc = run(capsys, "gate", "rule", "SEC-0001:NOT_A_RISK:1", ruling)
    assert (code, doc["error"]["reason"]) == (1, "note_required")
    run(capsys, "gate", "rule", "SEC-0001:NOT_A_RISK:1", ruling, "--note", "output is escaped")
    code, doc = run(capsys, "move", "SEC-0001", "CLOSED")
    assert (code, doc["state"]) == (0, "CLOSED")


def test_features_are_abandoned_without_a_gate(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(capsys, "new", "feature", "Old idea")
    code, doc = run(capsys, "move", "FEAT-0001", "ABANDONED", "--note", "dropped")
    assert (code, doc["state"]) == (0, "ABANDONED")


def test_config_can_add_desk_only_gates(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = project / ".codersforge" / "config.yaml"
    config.write_text(config.read_text() + "notify:\n  desk_only: [G2]\n")
    run(capsys, "new", "feature", "Login")
    code, doc = run(capsys, "gate", "open", "G2", "FEAT-0001", "--summary", "Packet")
    assert (code, doc["desk_only"]) == (0, True)
    config.write_text(config.read_text().replace("[G2]", "[G7]"))
    code, doc = run(capsys, "verify")
    assert (code, doc["error"]["reason"]) == (5, "config_invalid")


def test_gate_list(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert human(capsys, "gate", "list") == (0, "No gates.")
    run(capsys, "new", "feature", "Login")
    run(capsys, "gate", "open", "G1", "FEAT-0001", "--summary", "Spec ready")
    run(capsys, "gate", "open", "PACK", "--summary", "Add the python pack")
    run(capsys, "gate", "rule", "PACK:1", "accept")
    monkeypatch.delenv("CODERSFORGE_ROLE")
    code, out = human(capsys, "gate", "list")
    assert code == 0
    assert out.splitlines() == [
        "FEAT-0001:G1:1 — Spec ready — on FEAT-0001 — Login — open",
        "PACK:1 — Add the python pack — ruled accept (desk-only)",
    ]
    code, doc = run(capsys, "gate", "list", "--open")
    assert [g["id"] for g in doc["gates"]] == ["FEAT-0001:G1:1"]
    code, doc = run(capsys, "gate", "list", "--item", "FEAT-0001")
    assert [g["id"] for g in doc["gates"]] == ["FEAT-0001:G1:1"]


def test_every_workflow_gate_is_a_declared_kind() -> None:
    kinds = {k.name for k in DOMAIN.gate_kinds}
    for wf in DOMAIN.workflows.values():
        for cond in wf.all_conditions():
            if DOMAIN.all_checks[cond.name].is_gate:
                assert gate_kind_of(cond) in kinds


def test_rulings_can_come_from_the_git_host(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`forge` is Codersforge's remote channel: a reviewer rules on GitHub or Forgejo."""
    run(capsys, "new", "feature", "Login")
    run(capsys, "gate", "open", "G1", "FEAT-0001", "--summary", "Spec ready")
    code, doc = run(capsys, "gate", "rule", "FEAT-0001:G1:1", "accept", "--channel", "forge")
    assert (code, doc["ruling"]["channel"]) == (0, "forge")
    code, doc = run(capsys, "gate", "open", "CHARTER", "--summary", "Charter v2")
    code, doc = run(capsys, "gate", "rule", "CHARTER:1", "accept", "--channel", "forge")
    assert (code, doc["error"]["reason"]) == (2, "desk_only")
