# SPDX-License-Identifier: Apache-2.0
"""Codersforge's workflows, its checks, `codersforge move`, and the generated contract."""

from __future__ import annotations

import itertools
import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from teaimforge.errors import ForgeError
from teaimforge.findings import Findings
from teaimforge.identity import Identity
from teaimforge.items import Item, Items
from teaimforge.paths import Layout
from teaimforge.workflow import ABANDONED, PARKED

from codersforge import _docs, cli
from codersforge.domain import DOMAIN

CONTRACT = Path(__file__).resolve().parent.parent / "docs" / "CONTRACT.md"
OP = Identity("operator", "console")


def run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    code = cli.main(argv)
    out, err = capsys.readouterr()
    return code, out, err


@pytest.fixture
def items(tmp_path: Path) -> Items:
    cli.main(["--quiet", "init", "--root", str(tmp_path)])
    layout = Layout.at(tmp_path, DOMAIN)
    return Items(layout, DOMAIN, OP, {"checks": {"tests": "pytest"}})


def force(items: Items, item: Item, state: str) -> Item:
    items.store.append(
        "state",
        actor="operator",
        session="s",
        data={"from": item.state, "to": state},
        item=item.id,
        title=item.title,
    )
    return items.get(item.id)


def emit(items: Items, item: Item, event_type: str, **data: Any) -> None:
    items.store.append(
        event_type, actor="operator", session="s", data=data, item=item.id, title=item.title
    )


def gate(items: Items, item: Item, kind: str, ruling: str, n: int = 1, **extra: Any) -> None:
    gate_id = f"{item.id}:{kind}:{n}"
    opened = {"gate": gate_id, "kind": kind, "summary": "s", "options": [], "desk_only": False}
    emit(items, item, "gate_opened", **opened)
    emit(items, item, "gate_ruled", gate=gate_id, ruling=ruling, channel="tui", **extra)


def refusal(call: Any) -> ForgeError:
    with pytest.raises(ForgeError) as err:
        call()
    return err.value


# --- the shipped file and the contract ---------------------------------------------


def test_every_item_type_has_a_workflow() -> None:
    assert set(DOMAIN.workflows) == {t.name for t in DOMAIN.item_types}
    assert DOMAIN.workflows["sec"].initial == "OPEN"
    assert DOMAIN.workflows["sec"].park is False


def test_contract_section_6_is_generated_from_workflows_yaml() -> None:
    text = CONTRACT.read_text(encoding="utf-8")
    assert _docs.render(text) == text, "run: python scripts/gen_docs.py"


def test_docs_update_rewrites_only_when_stale(tmp_path: Path) -> None:
    doc = tmp_path / "c.md"
    doc.write_text(f"intro\n{_docs.BEGIN}\nold\n{_docs.END}\nend\n")
    assert _docs.update(doc) is True
    assert _docs.workflows_markdown() in doc.read_text()
    assert _docs.update(doc) is False


def test_every_unlisted_transition_is_refused(items: Items) -> None:
    """CONTRACT §6, exhaustively: every type, every state to every state."""
    for type_name, wf in DOMAIN.workflows.items():
        states = (*wf.states, PARKED, ABANDONED)
        fields = {"severity": "low"} if type_name in {"bug", "sec"} else {}
        for source, target in itertools.product(states, states):
            if source in {target, PARKED}:
                continue
            item = items.create(type_name, f"{source} {target}"[:80], fields)
            if source != wf.initial:
                item = force(items, item, source)
            listed = target in wf.targets(source)
            try:
                items.move(item.id, target, note="n")
            except ForgeError as err:
                not_listed = err.reason in {"transition_not_allowed", "use_command"}
                assert not_listed == (not listed), (type_name, source, target, err.reason)
            else:
                assert listed, (type_name, source, target)


# --- the FEAT-0005 criterion and the CLI -------------------------------------------


@pytest.fixture
def project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Path:
    run(["init", "--root", str(tmp_path)], capsys)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CODERSFORGE_ROLE", "operator")
    monkeypatch.delenv("CODERSFORGE_SESSION", raising=False)
    return tmp_path


def test_spec_to_plan_without_g1_is_refused(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run(["new", "feature", "Login"], capsys)
    code, out, _ = run(["move", "FEAT-0001", "SPEC"], capsys)
    assert (code, out.strip()) == (0, "Moved FEAT-0001 — Login: INTAKE → SPEC")
    code, out, _ = run(["--json", "move", "FEAT-0001", "PLAN"], capsys)
    error = json.loads(out)["error"]
    assert (code, error["reason"]) == (2, "gate_not_ruled")
    assert error["detail"] == (
        "FEAT-0001 — Login: SPEC → PLAN needs G1 accept (no G1 gate has been opened)"
    )


def test_move_json_and_parking(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(["new", "chore", "Tidy"], capsys)
    code, out, _ = run(["--json", "move", "CHORE-0001", "BUILD"], capsys)
    doc = json.loads(out)
    assert (code, doc["state"], doc["from"]) == (0, "BUILD", "INTAKE")
    code, out, _ = run(["--json", "move", "CHORE-0001", "PARKED"], capsys)
    assert (code, json.loads(out)["error"]["reason"]) == (1, "note_required")
    code, _, _ = run(["move", "CHORE-0001", "PARKED", "--note", "after release"], capsys)
    assert code == 0
    code, out, _ = run(["--json", "move", "CHORE-0001", "VERIFY"], capsys)
    assert (code, json.loads(out)["error"]["reason"]) == (2, "transition_not_allowed")


def test_project_overrides_apply_and_bad_ones_fail_verify(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = project / ".codersforge" / "config.yaml"
    base = config.read_text()
    config.write_text(
        base + "workflows:\n  chore:\n    require:\n"
        '      - {from: INTAKE, to: BUILD, requires: ["gate:G1"]}\n'
    )
    assert run(["verify"], capsys)[0] == 0
    run(["new", "chore", "Tidy"], capsys)
    code, out, _ = run(["--json", "move", "CHORE-0001", "BUILD"], capsys)
    assert (code, json.loads(out)["error"]["reason"]) == (2, "gate_not_ruled")
    config.write_text(
        base + "workflows:\n  chore:\n    require:\n"
        "      - {from: INTAKE, to: DONE, requires: [pr_merged]}\n"
    )
    code, out, _ = run(["--json", "verify"], capsys)
    assert (code, json.loads(out)["error"]["reason"]) == (5, "config_invalid")
    assert "workflows.chore.require[0]" in json.loads(out)["error"]["detail"]


# --- checks ------------------------------------------------------------------------


def test_fix_loop_follows_findings(items: Items) -> None:
    item = force(items, items.create("chore", "C", {}), "VERIFY")
    err = refusal(lambda: items.move(item.id, "BUILD"))
    assert (err.reason, "no findings are open" in err.detail) == ("condition_unmet", True)
    emit(items, item, "finding", finding_id="F-1", severity="low", summary="s", source="verifier")
    err = refusal(lambda: items.move(item.id, "PRESENT"))
    assert "open: F-1" in err.detail
    assert items.move(item.id, "BUILD")[0].state == "BUILD"
    item = force(items, items.get(item.id), "VERIFY")
    emit(items, item, "finding_resolved", finding_id="F-1", how="fixed", verified_by="verifier")
    err = refusal(lambda: items.move(item.id, "PRESENT"))
    assert "tests not run" in err.detail
    emit(items, item, "check_run", check="tests", command="pytest", result="fail", duration_ms=1)
    assert "tests fail" in refusal(lambda: items.move(item.id, "PRESENT")).detail
    emit(items, item, "check_run", check="tests", command="pytest", result="pass", duration_ms=1)
    assert items.move(item.id, "PRESENT")[0].state == "PRESENT"


def test_checks_pass_with_no_checks_configured(tmp_path: Path, items: Items) -> None:
    bare = Items(items.layout, DOMAIN, OP, {})
    item = force(bare, bare.create("chore", "C", {}), "VERIFY")
    assert bare.move(item.id, "PRESENT")[0].state == "PRESENT"


def test_merge_waits_for_the_pr(items: Items) -> None:
    item = force(items, items.create("chore", "C", {}), "MERGE")
    assert "no merged PR" in refusal(lambda: items.move(item.id, "DONE")).detail
    emit(items, item, "pr", forge="github", number=1, url="u", action="opened")
    assert "no merged PR" in refusal(lambda: items.move(item.id, "DONE")).detail
    emit(items, item, "pr", forge="github", number=1, url="u", action="merged")
    assert items.move(item.id, "DONE")[0].state == "DONE"


@pytest.mark.parametrize(
    ("severity", "needs_g1"),
    [("critical", False), ("high", False), ("medium", True), ("low", True)],
)
def test_urgent_bugs_skip_g1(items: Items, severity: str, needs_g1: bool) -> None:
    bug = force(items, items.create("bug", "B", {"severity": severity}), "REPRO")
    if needs_g1:
        assert refusal(lambda: items.move(bug.id, "BUILD")).reason == "gate_not_ruled"
        gate(items, bug, "G1", "accept")
    moved, _ = items.move(bug.id, "BUILD")
    assert moved.state == "BUILD"


def test_an_accepted_risk_reopens_when_its_review_date_passes(items: Items) -> None:
    sec = items.create("sec", "Token in logs", {"severity": "high"})
    gate(items, sec, "RESPONSE", "accept", review_by="2026-12-01", note="vendor fix pending")
    items.move(sec.id, "ACCEPTED")
    err = refusal(lambda: items.move(sec.id, "OPEN", today=date(2026, 12, 1)))
    assert "under review until 2026-12-01" in err.detail
    assert items.move(sec.id, "OPEN", today=date(2026, 12, 2))[0].state == "OPEN"


@pytest.mark.parametrize(
    ("ruling", "review_by", "message"),
    [
        (None, None, "has no review date"),
        ("mitigate", None, "has no review date"),
        ("accept", "soon", "is not YYYY-MM-DD"),
    ],
)
def test_review_due_needs_a_dated_response(
    items: Items, ruling: str | None, review_by: str | None, message: str
) -> None:
    sec = force(items, items.create("sec", "S", {"severity": "low"}), "ACCEPTED")
    if ruling:
        extra: dict[str, Any] = {"review_by": review_by} if review_by else {}
        gate(items, sec, "RESPONSE", ruling, **extra)
    assert message in refusal(lambda: items.move(sec.id, "OPEN")).detail


def test_verify_cycles_are_limited(items: Items) -> None:
    """Each pass through VERIFY is one verify/fix cycle (limits.verify_cycles)."""
    limited = Items(
        items.layout, DOMAIN, Identity("developer", "s"), {"limits": {"verify_cycles": 2}}
    )
    verifier = Findings(items.layout, DOMAIN, Identity("verifier", "s"))
    chore = items.create("chore", "Tidy", {})
    limited.move(chore.id, "BUILD")
    for _ in range(2):
        limited.move(chore.id, "VERIFY")
        verifier.add(chore.id, "low", "still untidy")
        limited.move(chore.id, "BUILD")
    with pytest.raises(ForgeError) as caught:
        limited.move(chore.id, "VERIFY")
    assert caught.value.reason == "limit_reached"
    assert "limits.verify_cycles" in caught.value.detail
    assert items.move(chore.id, "VERIFY")[0].state == "VERIFY"  # the operator decides
