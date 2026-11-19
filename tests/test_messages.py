# SPDX-License-Identifier: Apache-2.0
"""Messages through the CLI (CONTRACT §8, FEAT-0008)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from codersforge import cli
from codersforge._core.messages import pair_allowed
from codersforge.domain import DOMAIN


def run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, Any]:
    code = cli.main(["--json", *argv])
    out, _ = capsys.readouterr()
    return code, json.loads(out)


@pytest.fixture
def project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Path:
    cli.main(["--quiet", "init", "--root", str(tmp_path)])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODERSFORGE_ROLE", "orchestrator")
    monkeypatch.setenv("CODERSFORGE_SESSION", "s-1")
    capsys.readouterr()
    return tmp_path


def send(capsys: pytest.CaptureFixture[str], sender: str, to: str, kind: str) -> tuple[int, Any]:
    return run(capsys, "msg", "send", "Body", "--from", sender, "--to", to, "--kind", kind)


def test_developer_to_verifier_is_recorded_as_blocked(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, doc = send(capsys, "developer", "verifier", "question")
    assert (code, doc["error"]["reason"]) == (2, "pair_denied")
    lines = (project / ".codersforge" / "events.jsonl").read_text().splitlines()
    event = json.loads(lines[-1])
    assert (event["type"], event["data"]["outcome"], event["data"]["reason"]) == (
        "msg",
        "blocked",
        "pair_denied",
    )


@pytest.mark.parametrize("role", ["developer", "verifier", "operator", "security-auditor"])
def test_only_the_orchestrator_sends(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], role: str
) -> None:
    monkeypatch.setenv("CODERSFORGE_ROLE", role)
    code, doc = send(capsys, "verifier", "developer", "finding")
    assert (code, doc["error"]["reason"]) == (2, "orchestrator_only")


def test_relay_deliver_and_ack(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, doc = send(capsys, "verifier", "developer", "finding")
    assert (code, doc["outcome"], doc["state"]) == (0, "relayed", "sent")
    msg_id = doc["id"]
    assert run(capsys, "msg", "state", msg_id, "delivered")[1]["state"] == "delivered"
    monkeypatch.setenv("CODERSFORGE_ROLE", "developer")
    code, doc = run(capsys, "msg", "state", msg_id, "snoozed", "--until", "2099-01-01T09:00Z")
    assert (code, doc["state"], doc["until"]) == (0, "snoozed", "2099-01-01T09:00:00Z")
    monkeypatch.setenv("CODERSFORGE_ROLE", "orchestrator")
    code, doc = run(capsys, "msg", "state", msg_id, "delivered")
    assert (code, doc["error"]["reason"]) == (2, "still_snoozed")


def test_human_output(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = cli.main(["msg", "send", "Which table?", "--from", "developer", "--to", "architect",
                     "--kind", "question"])  # fmt: skip
    out, _ = capsys.readouterr()
    assert code == 0
    assert out.strip().endswith(" — developer → architect — question — relayed")


@pytest.mark.parametrize(
    ("sender", "to", "kind", "allowed"),
    [
        ("product-analyst", "architect", "proposal", True),
        ("architect", "developer", "handoff", True),
        ("developer", "architect", "question", True),
        ("developer", "test-engineer", "question", True),
        ("developer", "test-engineer", "proposal", False),
        ("test-engineer", "developer", "answer", True),
        ("test-engineer", "developer", "question", False),
        ("data-analyst", "developer", "proposal", True),
        ("developer", "data-analyst", "question", True),
        ("verifier", "developer", "finding", True),
        ("verifier", "developer", "question", False),
        ("security-auditor", "architect", "finding", True),
        ("security-auditor", "architect", "question", False),
        ("developer", "verifier", "finding", False),
        ("architect", "security-auditor", "question", False),
        ("verifier", "security-auditor", "finding", False),
        ("developer", "operator", "question", False),
        ("tech-writer", "architect", "question", False),
    ],
)
def test_the_contract_matrix(sender: str, to: str, kind: str, allowed: bool) -> None:
    assert pair_allowed(DOMAIN, sender, to, kind) is allowed


def test_nobody_can_message_the_auditor_or_the_operator() -> None:
    for sender in DOMAIN.roles:
        for kind in ("question", "answer", "finding", "proposal", "handoff"):
            assert not pair_allowed(DOMAIN, sender, "security-auditor", kind)
            assert not pair_allowed(DOMAIN, sender, "operator", kind)
