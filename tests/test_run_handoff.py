"""The runner's read-only handoff distinguishes a saved state from the next real decision."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ROOT

SCRIPT = ROOT / "plugins/workflows/skills/run/scripts/handoff.py"
EXAMPLE = ROOT / "tests/data/runs/2026-11-29-1015-architecture-assessment"


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return Path(shutil.copytree(EXAMPLE, tmp_path / "run"))


def read_handoff(folder: Path, *args: str) -> str:
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(folder), *args], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, result.stderr or result.stdout
    assert before == {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    payload = json.loads(result.stdout)
    assert "design" not in payload
    assert payload["records"] == ["02-code-audit.json"]
    return str(payload["handoff"])


def set_state(folder: Path, status: str) -> None:
    path = folder / "run.json"
    run = json.loads(path.read_text())
    run["status"] = status
    path.write_text(json.dumps(run))


def write_plan(folder: Path, *, merge: str = "", after: str = "03", gate: str = "", executor: bool = False) -> None:
    path = folder / "records/00-plan.json"
    plan = json.loads(path.read_text())
    if executor:
        plan["steps"][-1]["skill"] = "fix"
    if merge:
        plan["approvals"].append({"point": "merge", "status": merge, "note": f"After step {after}."})
    plan["gates"] = [{"name": "review", "after": after, "check": gate}] if gate else []
    path.write_text(json.dumps(plan))


def record(folder: Path, *, status: str = "done", tone: str = "ok", pr: str = "") -> None:
    path = folder / "records/02-code-audit.json"
    data = json.loads(path.read_text())
    data.update(status=status, verdict={"tone": tone, "text": "Checked."})
    if pr:
        data["work"] = {"branch": f"run/{data['run']}", "files": [], "tests": [], "pull_request": pr}
    path.write_text(json.dumps(data))


def test_blocked_executor_keeps_saved_status_and_future_merge_owner(folder: Path) -> None:
    write_plan(folder, merge="pending", executor=True)
    record(folder, status="blocked")
    line = read_handoff(folder)
    assert "Saved run status: running." in line
    assert "02-code-audit.json (blocked) — next decision: /workflows:plan." in line
    assert "Approval point merge: pending, not yet due." in line
    assert "You authorize the branch push and PR opening, and you perform the merge." in line
    assert "Recorded PR:" not in line


@pytest.mark.parametrize(
    ("after", "check", "blocked"),
    [
        ("02", "the verdict of 02-code-audit.json", True),
        ("03", "the verdict of 02-code-audit.json", False),
        ("02", "the verdict of 01-codebase-map.json", False),
        ("02", "gates.py run: the profile's gates.commands", False),
    ],
)
def test_only_a_due_gate_on_the_named_bad_record_returns_to_planner(
    folder: Path, after: str, check: str, blocked: bool
) -> None:
    write_plan(folder, after=after, gate=check)
    record(folder, tone="bad")
    line = read_handoff(folder)
    assert ("/workflows:plan" in line) is blocked
    assert "merge" not in line


def test_failed_gate_precedes_technically_due_merge(folder: Path) -> None:
    write_plan(folder, merge="pending", after="02", gate="the verdict of 02-code-audit.json", executor=True)
    record(folder, tone="bad")
    assert "Approval point merge: pending, blocked." in read_handoff(folder)


def test_repository_gate_count_must_reach_limit(folder: Path) -> None:
    write_plan(folder, after="02", gate="gates.py run: the profile's gates.commands")
    record(folder)
    for failures in (2, 3, 0):
        (folder / "gates.json").write_text(
            json.dumps({"limit": 3, "gates": {"make test": {"failures": failures, "runs": 4}}})
        )
        line = read_handoff(folder)
        assert ("gates.json (make test, 3/3)" in line) is (failures == 3)
        assert ("/workflows:plan" in line) is (failures == 3)


def test_successful_execution_reports_only_receipted_publication(folder: Path) -> None:
    write_plan(folder, merge="approved", after="02", executor=True)
    record(folder, pr="https://example.com/pull/7")
    set_state(folder, "done")
    line = read_handoff(folder)
    assert "Approval point merge: approved." in line and "Recorded PR: https://example.com/pull/7" in line
    assert "/workflows:plan" not in line and "pushed" not in line and "merged" not in line


def test_complete_read_only_run_has_just_the_saved_status(folder: Path) -> None:
    record(folder)
    write_plan(folder)
    set_state(folder, "done")
    assert read_handoff(folder) == "Saved run status: done."
    assert read_handoff(folder, "--lang", "sr") == "Sačuvani status procesa: done."


def test_due_approval_and_cancelled_run(folder: Path) -> None:
    write_plan(folder, merge="pending", after="02", executor=True)
    record(folder)
    assert "Approval point merge: pending, due." in read_handoff(folder)
    set_state(folder, "cancelled")
    record(folder, status="blocked")
    line = read_handoff(folder)
    assert "pending when cancelled" in line and "/workflows:plan" not in line


def test_invalid_record_refuses_to_infer_a_handoff(folder: Path) -> None:
    path = folder / "records/02-code-audit.json"
    data = json.loads(path.read_text())
    del data["skill"]
    path.write_text(json.dumps(data))
    result = subprocess.run([sys.executable, str(SCRIPT), str(folder)], capture_output=True, text=True, timeout=10)
    assert result.returncode == 1
    assert "handoff" not in json.loads(result.stdout)
    assert any(path.name in problem for problem in json.loads(result.stdout)["problems"])


def test_solution_handoff_preserves_decisions_and_requirements_from_the_validated_records(folder: Path) -> None:
    plan_path = folder / "records/00-plan.json"
    plan = json.loads(plan_path.read_text())
    plan["template"]["name"] = "new-solution"
    plan_path.write_text(json.dumps(plan))
    skills = ROOT / "plugins/solutions-architect/skills"
    for step, skill in (("01", "solution-brief"), ("03", "solution-blueprint")):
        data = json.loads((skills / skill / "references/example-record.json").read_text())
        data.update(run=plan["run"], step=step)
        if skill == "solution-brief":
            data["facts"]["shared"] = ["Keep signed receipts for five years."]
        else:
            data["facts"]["mandatory_requirements"] = [
                {"requirement": "Signed receipts", "decision": "Archive review pending", "owner": "Operations"}
            ]
        (folder / "records" / f"{step}-{skill}.json").write_text(json.dumps(data))
    done = subprocess.run([sys.executable, str(SCRIPT), str(folder)], capture_output=True, text=True, timeout=10)
    assert done.returncode == 0, done.stdout
    evidence = json.loads(done.stdout)["design"]
    assert evidence["brief"]["constraints"] == ["Keep signed receipts for five years."]
    assert evidence["blueprint"]["record"] == "03-solution-blueprint.json"
    assert evidence["blueprint"]["requirements"] == data["facts"]["mandatory_requirements"]
    assert evidence["blueprint"]["findings"] == data["findings"]
    assert evidence["blueprint"]["decisions"] == data["decisions"]
