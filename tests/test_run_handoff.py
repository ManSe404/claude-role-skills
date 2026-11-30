"""The runner's read-only handoff distinguishes a saved state from the next real decision."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ROOT, git, make_repo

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
    assert line.startswith("The run is blocked by 02-code-audit.json (blocked).")
    assert "/workflows:plan is responsible for preparing a revised plan." in line
    assert line.index("you decide whether to approve it") < line.index("Saved run status: running.")
    sr = read_handoff(folder, "--lang", "sr")
    assert "Za pripremu izmenjenog plana sada je zadužen /workflows:plan." in sr
    assert sr.index("vi odlučujete da li ga odobravate") < sr.index("Sačuvani status procesa: running.")
    assert "Approval point merge: pending, not yet due." in line
    assert (
        "The runner may push the branch and open the PR only after your merge approval. You perform the merge." in line
    )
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
    assert "Publication responsibilities" not in markdown(folder)


@pytest.mark.parametrize("state", ["pending", "approved", "declined", ""])
def test_markdown_names_publication_owners_without_guessing_results(folder: Path, state: str) -> None:
    write_plan(folder, executor=True, merge=state)
    pr = "https://example.com/pull/7" if state == "approved" else ""
    record(folder, pr=pr)
    en = markdown(folder)
    assert "- Push the branch — the runner, only after your merge approval." in en
    assert "- Open the pull request — the runner, only after your merge approval." in en
    assert "- Merge the pull request — you decide and perform the merge." in en
    assert ("Recorded PR: https://example.com/pull/7" in en) == bool(pr)
    assert ("The saved plan has no merge approval point." in en) == (not state)
    if state:
        assert f"Approval point merge: {state}" in en
    assert "was pushed" not in en and "was merged" not in en and "was not opened" not in en
    assert "Publication responsibilities" not in read_handoff(folder)
    sr = markdown(folder, "--lang", "sr")
    assert "- Otvaranje PR-a — runner, tek posle vašeg odobrenja na tački merge." in sr
    assert "vi odlučujete i obavljate spajanje" in sr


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
    rendered = markdown(folder)
    assert rendered.index("Mandatory requirements") < rendered.index("**solution-brief**")
    assert "Signed receipts" in rendered and "[03-solution-blueprint.json](" in rendered
    assert data["verdict"]["text"] in rendered
    assert rendered.count("Mandatory requirements") == 1


def markdown(folder: Path, *args: str) -> str:
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(folder), "--markdown", *args], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, result.stdout or result.stderr
    assert before == {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    return result.stdout


def test_markdown_keeps_verdict_evidence_file_and_current_decision_before_future_merge(folder: Path) -> None:
    record(folder)
    write_plan(folder, merge="pending", after="03", executor=True)
    path = folder / "records/00-plan.json"
    plan = json.loads(path.read_text())
    plan["approvals"].append({"point": "level", "status": "pending", "note": "After step 02."})
    path.write_text(json.dumps(plan))
    path = folder / "records/02-code-audit.json"
    data = json.loads(path.read_text())
    data["verdict"]["text"] = "The diagnostic confirms the defect. Restore the missing compatibility check."
    found = data["findings"][0].copy()
    found.update(
        tag="fact", evidence="A stale reader rejects the ledger.", where={"file": "app.py", "line": 16}, severity="high"
    )
    data["findings"] = [found]
    path.write_text(json.dumps(data))
    (folder / "summary.md").write_text("Saved summary.")
    (folder / "report.md").unlink(missing_ok=True)
    rendered = markdown(folder)
    assert rendered.index("Your level approval is due now after step 02.") < rendered.index("Approval point merge:")
    assert "pending, not yet due" in rendered and "only after your merge approval" in rendered
    assert "**code-audit**" in rendered and "[02-code-audit.json](" in rendered
    assert data["verdict"]["text"] in rendered and "(app.py:16): A stale reader rejects the ledger." in rendered
    assert "[summary.md](" in rendered and "[report.md](" not in rendered


def test_markdown_distinguishes_material_in_the_record_from_a_destination_or_an_excerpt(folder: Path) -> None:
    path = folder / "records/02-code-audit.json"
    data = json.loads(path.read_text())
    data["facts"] = {
        "documents": ["docs/feature.md", "docs/proposed.md", "docs/excerpt.md"],
        "diagrams": ["docs/flow.md"],
        "criteria": [{"criterion": "A valid ledger is accepted", "test": "test_ledger"}],
        "online": {"done": False},
    }
    data["section"]["blocks"] = [
        {
            "type": "code",
            "title": "Flow",
            "where": "docs/flow.md",
            "code": "# Flow\n```mermaid\nflowchart LR\nA --> B\n```",
        },
        {"type": "code", "title": "Feature draft", "where": "docs/feature.md", "code": "# Ledger\n\nA retained draft."},
        {
            "type": "code",
            "title": "Existing text",
            "where": "docs/excerpt.md",
            "start": 12,
            "code": "Existing excerpt.",
        },
    ]
    path.write_text(json.dumps(data))
    result = markdown(folder)
    assert "Drew these diagrams in the record: docs/flow.md." in result
    assert "Wrote these drafts into the record: docs/feature.md." in result
    assert "Referenced in the record: docs/excerpt.md, docs/proposed.md." in result
    assert "1/1 acceptance criteria to a named test" in result and "The check ran offline." in result
    assert "Existing excerpt." not in result and "A retained draft." not in result and "A --" not in result
    data["facts"].pop("online")
    path.write_text(json.dumps(data))
    assert "offline" not in markdown(folder)


def test_handoff_separates_test_evidence_from_operational_signoff(folder: Path) -> None:
    path = folder / "records/02-code-audit.json"
    record = json.loads(path.read_bytes())
    record["facts"]["criteria"] = [
        {"criterion": "Reads the ledger", "test": "test_reads"},
        {"criterion": "Rejects doubles", "test": "Manual `dedupe` — import A twice → one row remains"},
        {"criterion": "Survives restart", "test": "command `./check-restart`"},
        {"criterion": "Ready at close", "test": "Finance signs off after reviewing the workbook"},
        {"criterion": "Archive is available", "test": ""},
    ]
    path.write_text(json.dumps(record))
    result = markdown(folder)
    assert "1/5 acceptance criteria to a named test" in result
    assert "Named manual tests: 1" in result and "Declared check commands: 1" in result
    assert "Criteria with unconfirmed test references: 2" in result


def test_markdown_escapes_untrusted_record_text(folder: Path) -> None:
    path = folder / "records/02-code-audit.json"
    data = json.loads(path.read_text())
    data["verdict"]["text"] = "User value ![image](https://example.com/p.png) <details> text"
    path.write_text(json.dumps(data))
    result = markdown(folder)
    assert "![image](" not in result and "<details>" not in result


def test_document_handoff_highlights_authored_files_and_leaves_references_in_the_step(folder: Path) -> None:
    plan_path = folder / "records/00-plan.json"
    plan = json.loads(plan_path.read_text())
    plan["template"]["name"] = "document-repo"
    plan_path.write_text(json.dumps(plan))
    sample = json.loads((folder / "records/02-code-audit.json").read_text())
    sample["input"]["reads"] = ["00-plan.json"]
    diagram, mentioned, excerpt = "docs/views.md", "docs/backlog.md", "docs/prior.md"
    sample.update(step="01", skill="arch-c4", facts={"diagrams": [diagram, mentioned, excerpt]})
    source = {"type": "code", "where": diagram, "code": "flowchart LR\nReader --> Ledger"}
    sample["section"]["blocks"] = [source, dict(source, where=excerpt, start=9)]
    (folder / "records/01-arch-c4.json").write_text(json.dumps(sample))
    drafts = ["docs/ledger.md", "docs/setup.md", "docs/contracts.md", "docs/operations.md"]
    sample.update(step="03", skill="docs-draft", facts={"documents": [*drafts, mentioned, excerpt]})
    sample["section"]["blocks"] = [
        *[{"type": "code", "where": name, "code": "# Ledger\n\nA draft."} for name in drafts],
        dict(source, where=excerpt, start=5),
    ]
    (folder / "records/03-docs-draft.json").write_text(json.dumps(sample))
    sections = markdown(folder).split("\n\n")
    assert sections[1].startswith(f"**arch-c4** — Drew these diagrams in the record (1): {diagram}. [01-arch-c4.json]")
    assert sections[2].startswith("**docs-draft** — Wrote these drafts into the record (4):")
    assert all(path in sections[2] for path in drafts[:3])
    assert "(+1)" in sections[2] and "[03-docs-draft.json]" in sections[2]
    assert all(path not in sections[1] + sections[2] for path in (mentioned, excerpt))
    for name in ("arch-c4", "docs-draft"):
        row = next(s for s in sections if s.startswith(f"- **{name}**"))
        assert mentioned in row and excerpt in row and diagram not in row and drafts[0] not in row


@pytest.mark.parametrize(("lang", "label"), [("en", "Draft saved in the step record"), ("sr", "Nacrt u zapisu")])
def test_feature_spec_draft_and_test_mapping_precede_step_details(folder: Path, lang: str, label: str) -> None:
    path = folder / "records/03-feature-spec.json"
    record = json.loads((folder / "records/02-code-audit.json").read_text())
    draft, target = "docs/ledger.md", "docs/referenced.md"
    record.update(skill="feature-spec", step="03")
    record["facts"] = {
        "documents": [draft, target],
        "criteria": [{"criterion": "Stores totals", "test": "test_totals"}, {"criterion": "Handles refunds"}],
    }
    block = {"type": "code", "where": draft, "code": "# Ledger\n\n## Plan\nA saved draft."}
    record["section"]["blocks"] = [block]
    path.write_text(json.dumps(record))
    paragraphs = markdown(folder, "--lang", lang).split("\n\n")
    assert paragraphs[1].startswith(f"**{label}** — {draft} ([{path.name}](")
    assert "1/2" in paragraphs[1] and target not in paragraphs[1]
    assert paragraphs[2].startswith("- **code-audit**")
    row = next(p for p in paragraphs if p.startswith("- **feature-spec**"))
    assert target in row and draft not in row and "1/2" not in row

    record["section"]["blocks"] = [dict(block, start=4)]
    path.write_text(json.dumps(record))
    rendered = markdown(folder, "--lang", lang)
    assert label not in rendered
    row = next(p for p in rendered.split("\n\n") if p.startswith("- **feature-spec**"))
    assert draft in row and target in row and "1/2" in row


def test_markdown_handoff_exposes_first_logged_failure_separately(folder: Path) -> None:
    source = folder / "records/02-code-audit.json"
    data = json.loads(source.read_text())
    data["skill"] = "incident-triage"
    data["facts"]["first_failure"] = {
        "time": "2030-05-10T06:15:00Z",
        "diagnostic": "TimeoutError",
        "location": "worker.py:9 in refresh",
    }
    target = folder / "records/02-incident-triage.json"
    source.rename(target)
    target.write_text(json.dumps(data))
    for lang, label in (("en", "First logged failure"), ("sr", "Prva zabeležena greška")):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(folder), "--markdown", "--lang", lang],
            capture_output=True,
            text=True,
            timeout=10,
        )
        assert result.returncode == 0, result.stdout
        assert f"**{label}** — 2030-05-10T06:15:00Z · TimeoutError · worker.py:9 in refresh" in result.stdout


def test_only_a_blocked_handoff_includes_the_planner_command_for_this_folder(folder: Path) -> None:
    renamed = folder.rename(folder.with_name('A "quoted" run'))
    command = "/workflows:plan " + json.dumps(str(renamed), ensure_ascii=False)
    assert command not in markdown(renamed)
    record(renamed, status="blocked")
    assert "**Continue with the planner**\n\n    " + command in markdown(renamed)
    assert "**Nastavak kod planera**\n\n    " + command in markdown(renamed, "--lang", "sr")
    set_state(renamed, "cancelled")
    assert command not in markdown(renamed)


def test_checkout_summary_verifies_head_clean_dirty_and_unavailable(folder: Path, tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "ledger", {"data.txt": "ledger"})
    manifest = folder / "run.json"
    data = json.loads(manifest.read_text())
    head = git(repo, "rev-parse", "HEAD").strip()
    data["commit"] = head
    manifest.write_text(json.dumps(data))
    index = (repo / ".git/index").read_bytes()
    assert f"is clean at the run's original commit {head}" in markdown(folder, "--repo", str(repo))
    assert (repo / ".git/index").read_bytes() == index
    data["commit"] = "a" * 40
    manifest.write_text(json.dumps(data))
    assert "original run commit differs" in markdown(folder, "--repo", str(repo))
    (repo / "untracked.txt").write_text("pending")
    assert "ima lokalne izmene" in markdown(folder, "--repo", str(repo), "--lang", "sr")
    assert "could not verify checkout" in markdown(folder, "--repo", str(tmp_path / "absent"))


def test_planner_gets_the_recommendation_from_the_record_that_blocked_the_plan(folder: Path) -> None:
    write_plan(folder, after="02", gate="the verdict of 02-code-audit.json")
    record(folder, tone="bad")
    path = folder / "records/02-code-audit.json"
    data = json.loads(path.read_text())
    data["findings"][0].update(tag="fact", status="open", fix="Restore compatibility for the retained ledger.")
    path.write_text(json.dumps(data))
    result = markdown(folder)
    assert "The planner decides how to address this recorded recommendation — Restore compatibility" in result
