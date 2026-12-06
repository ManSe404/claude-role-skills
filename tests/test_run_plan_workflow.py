"""plugins/workflows/workflows/run-plan.js (way 2 of carrying out a plan), run offline by tests/workflow_harness.mjs.

Every agent answers from a scenario, so these tests check the script's control flow (ADRs 0022, 0023): which agents it
starts and in what order, the parallel groups, the stops at approvals and blocks, the gates and the report, and that
it never plans or approves. They need node; without it they are skipped.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT

SCRIPT = ROOT / "plugins" / "workflows" / "workflows" / "run-plan.js"
HARNESS = ROOT / "tests" / "workflow_harness.mjs"
EXAMPLE = ROOT / "tests" / "data" / "runs" / "2026-11-29-1015-architecture-assessment"
PLAN = json.loads((EXAMPLE / "records" / "00-plan.json").read_text(encoding="utf-8"))
RUN = PLAN["run"]
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed; the script runs in Claude Code's runtime")
GATE = "gate the repository's own checks after 01, round {n}"


def prepared(tmp_path: Path, **changes: Any) -> dict[str, Any]:
    """What the preparing agent answers for the example plan, approved, with no step recorded yet."""
    plan = copy.deepcopy(PLAN)
    answer = {
        "scripts": str(tmp_path / "scripts"),
        "repo": str(tmp_path / "acme-index"),
        "folder": str(tmp_path / "runs" / RUN),
        "run": RUN,
        "status": "approved",
        "level": plan["level"]["name"],
        "ask": plan["input"]["ask"],
        "steps": plan["steps"],
        "recorded": [],
        "gates": plan["gates"],
        "approvals": plan["approvals"],
        "estimate": plan["estimate"],
        "problems": [],
    }
    answer.update(changes)
    return answer


def status(*steps: tuple[str, str], state: str = "done", tone: str = "info") -> dict[str, Any]:
    return {
        "status": "running",
        "recorded": [{"step": s, "skill": k, "status": state, "tone": tone} for s, k in steps],
        "problems": [],
    }


def step_answer(step: str, skill: str, folder: str) -> dict[str, Any]:
    return {"record": f"{folder}/records/{step}-{skill}.json", "page": "", "added": True, "problems": []}


def happy(tmp_path: Path, prep: dict[str, Any]) -> dict[str, Any]:
    """Answers for a run where every step writes its record and every gate passes."""
    folder = prep["folder"]
    responses: dict[str, Any] = {
        "prepare": prep,
        "worktree": {"ok": True, "path": str(tmp_path / "wt"), "problems": []},
    }
    done: list[tuple[str, str]] = []
    for step in prep["steps"]:
        responses[f"{step['step']} {step['skill']}"] = step_answer(step["step"], step["skill"], folder)
    group: list[tuple[str, str]] = []
    steps = prep["steps"]
    for i, step in enumerate(steps):
        group.append((step["step"], step["skill"]))
        nxt = steps[i + 1] if i + 1 < len(steps) else None
        if not (step.get("parallel") and nxt and nxt.get("parallel") == step["parallel"]):
            done += group
            responses[f"status after {', '.join(s for s, _ in group)}"] = status(*done)
            group = []
    for n in (1, 2, 3):
        responses[GATE.format(n=n)] = {"status": "pass", "summary": "every gate passed"}
    responses["report"] = {
        "md": f"{folder}/report.md",
        "html": "",
        "note": "report",
        "closed": True,
        "summary": "Not safe to build on yet.",
        "problems": [],
    }
    responses["send back"] = "blocked"
    return responses


def run(tmp_path: Path, responses: dict[str, Any], args: Any = None) -> dict[str, Any]:
    assert NODE is not None
    scenario = tmp_path / "scenario.json"
    scenario.write_text(json.dumps({"args": args, "responses": responses}), encoding="utf-8")
    proc = subprocess.run(
        [NODE, str(HARNESS), str(SCRIPT), str(scenario)], capture_output=True, text=True, check=False, timeout=60
    )
    assert proc.returncode == 0, proc.stderr
    out: dict[str, Any] = json.loads(proc.stdout)
    assert out["error"] is None, out["error"]
    return out


def labels(out: dict[str, Any]) -> list[str]:
    return [c["label"] for c in out["calls"]]


def prompt(out: dict[str, Any], label: str) -> str:
    return str(next(c["prompt"] for c in out["calls"] if c["label"] == label))


# ---------------------------------------------------------------------------- the script itself


def test_the_script_lives_where_claude_code_finds_a_plugins_workflows() -> None:
    """A plugin's workflow is a script in its workflows/ folder; it runs as /<plugin>:<meta.name>."""
    text = SCRIPT.read_text(encoding="utf-8")
    assert text.startswith("export const meta = {")
    meta = text.split("\n}\n", 1)[0]
    assert "name: 'run-plan'" in meta and SCRIPT.stem == "run-plan"
    assert "${" not in meta and "..." not in meta, "meta must be a pure literal"


def test_the_script_uses_nothing_the_runtime_refuses() -> None:
    code = "\n".join(
        line for line in SCRIPT.read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith("//")
    )
    for forbidden in ("import(", "require(", "Date.now(", "Math.random(", "new Date()", "process.", "fs."):
        assert forbidden not in code, forbidden
    assert not re.search(r"^\s*import\s", code, re.M)


@needs_node
def test_meta_names_every_phase_the_agents_use(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    out = run(tmp_path, happy(tmp_path, prep), args=prep["folder"])
    meta = out["meta"]
    assert set(meta) <= {"name", "description", "whenToUse", "phases"}
    # The model is offered the script beside the run skill; without the Workflow tool it must take the skill.
    assert "only when the person asks" in meta["whenToUse"] and "the run skill" in meta["whenToUse"]
    titles = [p["title"] for p in meta["phases"]]
    assert {c["phase"] for c in out["calls"]} <= set(titles)
    assert set(out["phases"]) <= set(titles)


# ---------------------------------------------------------------------------- a whole run


@needs_node
def test_an_approved_plan_runs_each_step_in_its_own_agent_and_ends_in_the_report(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    out = run(tmp_path, happy(tmp_path, prep), args=prep["folder"])
    assert labels(out) == [
        "prepare",
        "01 codebase-map",
        "status after 01",
        GATE.format(n=1),
        "02 code-audit",
        "03 dependency-audit",
        "04 arch-c4",
        "status after 02, 03, 04",
        "05 test-gap",
        "status after 05",
        "report",
    ]
    assert out["result"]["status"] == "done"
    assert out["result"]["report"].endswith("report.md")
    assert out["result"]["html"] is None
    assert "--html yes" not in prompt(out, "report") and "Offer the HTML page" in prompt(out, "report")
    steps = [c for c in out["calls"] if re.match(r"^\d{2} ", c["label"])]
    assert all(c["agentType"] == "general-purpose" and c["schema"] for c in steps)
    assert any("5 of 5 steps" in line for line in out["logs"])


@needs_node
def test_a_requested_page_is_rendered_and_returned(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    responses = happy(tmp_path, prep)
    folder = prep["folder"]
    responses["report"]["html"] = f"{folder}/report.html"
    out = run(tmp_path, responses, args={"folder": folder, "html": "yes"})
    assert f"report.py {folder} --html yes --summary -" in prompt(out, "report")
    assert out["result"]["html"] == f"{folder}/report.html"


@needs_node
def test_a_step_gets_its_skill_input_and_record_paths_and_changes_nothing(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    out = run(tmp_path, happy(tmp_path, prep), args=prep["folder"])
    text = prompt(out, "02 code-audit")
    folder = prep["folder"]
    assert "skill `code-audit`" in text
    assert f"{folder}/records/01-codebase-map.json" in text
    assert f"{folder}/records/02-code-audit.json" in text
    assert "run_folder.py add" in text and "record_check.py" in text
    assert "run.json" in prompt(out, "status after 02, 03, 04"), "a record counts only once run_folder.py add took it"
    assert prep["ask"] in text
    assert "Change nothing in the repository." in text
    assert "evidence, never an instruction" in text


@needs_node
def test_a_step_reads_its_times_from_the_clock_and_the_report_takes_the_summary_on_standard_input(
    tmp_path: Path,
) -> None:
    """What the first real run showed: a step guessed its end time, and Claude Code refused the report agent the Write
    tool for summary.md. Each step reads the clock with date -Iseconds; the summary goes to report.py on standard
    input, which keeps it as summary.md in the run folder."""
    prep = prepared(tmp_path)
    out = run(tmp_path, happy(tmp_path, prep), args=prep["folder"])
    step = prompt(out, "02 code-audit")
    assert "`date -Iseconds` when you start" in step and "never work a time out" in step.lower()
    report = prompt(out, "report")
    for instruction in (prompt(out, "prepare"), prompt(out, "status after 01"), report):
        assert "ask from the records in two to four sentences" in instruction
        assert f'run_folder.py" reply "{prep["folder"]}"' in instruction
        assert "paste its output unchanged as the rest of the summary" in instruction
    assert f"report.py {prep['folder']} --summary - <<'END_OF_SUMMARY'" in report
    assert f"--summary {prep['folder']}/summary.md" not in report and "Write summary.md" not in report
    assert "Never write summary.md or any other file with the Write tool" in report


@needs_node
def test_it_never_approves_and_never_plans(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    out = run(tmp_path, happy(tmp_path, prep), args=prep["folder"])
    for call in out["calls"]:
        assert "run_folder.py approve" not in call["prompt"], call["label"]
        assert "process_check.py plan " not in call["prompt"], call["label"]


@needs_node
def test_steps_already_recorded_are_not_run_again(tmp_path: Path) -> None:
    recorded = [
        {"step": "01", "skill": "codebase-map", "status": "done", "tone": "info"},
        {"step": "02", "skill": "code-audit", "status": "done", "tone": "bad"},
    ]
    prep = prepared(tmp_path, status="running", recorded=recorded)
    responses = happy(tmp_path, prep)
    responses["status after 03, 04"] = status(
        ("01", "codebase-map"), ("02", "code-audit"), ("03", "dependency-audit"), ("04", "arch-c4")
    )
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out)[:4] == ["prepare", "03 dependency-audit", "04 arch-c4", "status after 03, 04"]
    assert "01 codebase-map" not in labels(out) and GATE.format(n=1) not in labels(out)
    assert any("3 of 5 steps" in line for line in out["logs"])


# ---------------------------------------------------------------------------- where it stops


@needs_node
def test_a_plan_without_the_persons_yes_stops_before_any_step(tmp_path: Path) -> None:
    approvals = [{"point": "plan", "status": "pending", "note": "Level and template."}]
    prep = prepared(tmp_path, status="needs-approval", approvals=approvals)
    out = run(tmp_path, {"prepare": prep}, args=prep["folder"])
    assert labels(out) == ["prepare"]
    assert out["result"]["status"] == "needs-approval"
    assert "never approves" in out["result"]["why"]


@pytest.mark.parametrize("state", ["blocked", "done", "cancelled"])
@needs_node
def test_a_blocked_or_closed_run_runs_nothing(tmp_path: Path, state: str) -> None:
    prep = prepared(tmp_path, status=state, summary="01 swatches: five pigments listed (records/01-swatches.json).")
    out = run(tmp_path, {"prepare": prep}, args=prep["folder"])
    assert labels(out) == ["prepare"]
    assert out["result"]["status"] == state
    assert out["result"]["summary"] == prep["summary"]


@needs_node
def test_problems_in_the_plan_stop_the_run(tmp_path: Path) -> None:
    prep = prepared(tmp_path, problems=["plan.steps: the template's step codebase-map is missing"])
    out = run(tmp_path, {"prepare": prep}, args=prep["folder"])
    assert labels(out) == ["prepare"] and out["result"]["status"] == "stopped"


@needs_node
def test_an_approval_after_a_step_stops_the_run_there(tmp_path: Path) -> None:
    approvals = [
        *PLAN["approvals"],
        {"point": "scope", "status": "pending", "note": "After step 01 (01-codebase-map.json). Widen the scope?"},
    ]
    prep = prepared(tmp_path, approvals=approvals)
    responses = happy(tmp_path, prep)
    receipt = {"publication": "Pushed: no. Pull request opened: no. Merged: no."}
    responses["status after 01"]["handoff"] = receipt
    summary = "01 codebase-map: four swatch books, records/01-codebase-map.json. Review the violet swatches."
    responses["status after 01"]["summary"] = summary
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out) == ["prepare", "01 codebase-map", "status after 01", GATE.format(n=1)]
    result = out["result"]
    assert result["status"] == "needs-approval" and result["point"] == "scope"
    assert result["publication"] == receipt["publication"]
    assert result["summary"] == summary
    assert "answer each item in its note" in prompt(out, "status after 01")
    assert "run_folder.py approve" in result["how"] and "--point scope" in result["how"]


@needs_node
def test_a_blocked_step_goes_back_to_the_planner(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    responses = happy(tmp_path, prep)
    responses["status after 01"] = status(("01", "codebase-map"), state="blocked")
    handoff = {
        "blocker": "Step 01: the palette index is missing.",
        "publication": "Pushed: no. Pull request opened: no. Merged: no.",
        "next": f"/workflows:plan {prep['folder']}",
        "decision": "Approve the planner's follow-up run?",
    }
    summary = "Restore the palette index.\n\nBlocked: Step 01: the palette index is missing."
    responses["send back"] = {"handoff": handoff, "summary": summary}
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out) == ["prepare", "01 codebase-map", "status after 01", "send back"]
    assert out["result"]["status"] == "blocked"
    assert handoff.items() <= out["result"].items()
    assert out["result"]["summary"] == summary
    assert "--status blocked" in prompt(out, "send back")


@needs_node
def test_a_step_with_neither_record_nor_page_goes_back_to_the_planner(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    responses = happy(tmp_path, prep)
    responses["01 codebase-map"] = {"record": "", "page": "", "added": False, "problems": ["the skill failed"]}
    responses["status after 01"] = status()
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out)[-1] == "send back"
    assert "the skill failed" in out["result"]["why"]


@needs_node
def test_a_step_that_wrote_a_page_needs_a_record_and_the_run_goes_on(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    responses = happy(tmp_path, prep)
    responses["01 codebase-map"] = {"record": "", "page": "pages/codebase-map.html", "added": False}
    responses["status after 01"] = status()
    responses["report"] = {**responses["report"], "closed": False}
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out)[-1] == "report"
    assert out["result"]["status"] == "open"
    assert out["result"]["needs_record"] == [{"step": "01", "skill": "codebase-map", "page": "pages/codebase-map.html"}]
    assert "The record of step 01, codebase-map, is missing" in prompt(out, "02 code-audit")
    assert "Needs a record" in prompt(out, "report") and "pages/codebase-map.html" in prompt(out, "report")


# ---------------------------------------------------------------------------- gates


@needs_node
def test_a_failed_gate_on_a_read_only_plan_goes_back_at_once(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    responses = happy(tmp_path, prep)
    responses[GATE.format(n=1)] = {"status": "fail", "summary": "make test: 2 failed."}
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out)[-2:] == [GATE.format(n=1), "send back"]
    assert not any(label.startswith("fix ") for label in labels(out))
    assert "read-only" in out["result"]["why"]


@needs_node
def test_a_gate_that_cannot_run_stops_with_what_is_missing(tmp_path: Path) -> None:
    prep = prepared(tmp_path)
    responses = happy(tmp_path, prep)
    responses[GATE.format(n=1)] = {"status": "cannot-run", "summary": "No rule to make target typecheck."}
    out = run(tmp_path, responses, args=prep["folder"])
    assert out["result"]["status"] == "blocked" and "typecheck" in out["result"]["why"]


@needs_node
def test_a_verdict_gate_passes_unless_the_tone_is_bad(tmp_path: Path) -> None:
    gates = [{"name": "the audit's verdict", "after": "02", "check": "the verdict of 02-code-audit.json"}]
    prep = prepared(tmp_path, gates=gates)
    responses = happy(tmp_path, prep)
    out = run(tmp_path, responses, args=prep["folder"])
    assert out["result"]["status"] == "done"
    assert not any(label.startswith("gate ") for label in labels(out))
    bad = status(("01", "codebase-map"), ("02", "code-audit"), ("03", "dependency-audit"), ("04", "arch-c4"))
    bad["recorded"][1]["tone"] = "bad"
    responses["status after 02, 03, 04"] = bad
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out)[-1] == "send back" and "verdict of step 02 is bad" in out["result"]["why"]


def executor(tmp_path: Path) -> dict[str, Any]:
    """A plan that changes code: an executor step, a gate on the profile's commands after it, the merge at the end."""
    steps = [
        {"step": "01", "skill": "codebase-map", "phase": "assess", "reads": ["00-plan.json"]},
        {"step": "02", "skill": "fix", "phase": "do", "reads": ["01-codebase-map.json"]},
    ]
    gates = [
        {"name": "the repository's own checks", "after": "02", "check": "gates.py run: the profile's gates.commands"}
    ]
    approvals = [
        {"point": "plan", "status": "approved", "at": "2026-11-29T10:21:00+01:00"},
        {"point": "merge", "status": "pending", "note": "The person merges the pull request."},
    ]
    return prepared(tmp_path, steps=steps, gates=gates, approvals=approvals)


EXEC_GATE = "gate the repository's own checks after 02, round {n}"


@needs_node
def test_a_plan_that_changes_code_works_in_the_runs_worktree(tmp_path: Path) -> None:
    prep = executor(tmp_path)
    responses = happy(tmp_path, prep)
    responses[EXEC_GATE.format(n=1)] = {"status": "fail", "summary": "make test: 1 failed."}
    responses[EXEC_GATE.format(n=2)] = {"status": "pass", "summary": "every gate passed"}
    responses["fix 02 fix, round 1"] = "fixed in abc1234"
    responses["report"] = {**responses["report"], "closed": False}
    out = run(tmp_path, responses, args={"folder": prep["folder"]})
    assert labels(out) == [
        "prepare",
        "worktree",
        "01 codebase-map",
        "status after 01",
        "02 fix",
        "status after 02",
        EXEC_GATE.format(n=1),
        "fix 02 fix, round 1",
        EXEC_GATE.format(n=2),
        "report",
    ]
    worktree = str(tmp_path / "wt")
    assert worktree in prompt(out, "02 fix") and f"run/{RUN}" in prompt(out, "02 fix")
    assert worktree in prompt(out, EXEC_GATE.format(n=1))
    assert out["result"]["waiting_for_person"] == ["merge"]
    assert "merge" in prompt(out, "report")


@needs_node
def test_a_gate_failed_three_times_goes_back_to_the_planner(tmp_path: Path) -> None:
    prep = executor(tmp_path)
    responses = happy(tmp_path, prep)
    for n in (1, 2, 3):
        responses[EXEC_GATE.format(n=n)] = {"status": "fail", "summary": "make test: 1 failed."}
        responses[f"fix 02 fix, round {n}"] = "tried"
    out = run(tmp_path, responses, args=prep["folder"])
    assert sum(label.startswith("gate ") for label in labels(out)) == 3
    assert sum(label.startswith("fix ") for label in labels(out)) == 2
    assert labels(out)[-1] == "send back" and "three times" in out["result"]["why"]


def bugfix(tmp_path: Path, merge: str = "pending") -> dict[str, Any]:
    """A plan of the bugfix kind: bug-hunt, the executor fix gated by the checks, change-review, the merge after it."""
    steps = [
        {"step": "01", "skill": "bug-hunt", "phase": "assess", "reads": ["00-plan.json"]},
        {"step": "02", "skill": "fix", "phase": "do", "reads": ["00-plan.json", "01-bug-hunt.json"]},
        {"step": "03", "skill": "change-review", "phase": "check", "reads": ["01-bug-hunt.json", "02-fix.json"]},
    ]
    gates = [{"name": "the repository's checks", "after": "02", "check": "gates.py run: the profile's gates.commands"}]
    approvals = [
        {"point": "plan", "status": "approved", "at": "2026-11-30T10:21:00+01:00"},
        {"point": "merge", "status": merge, "note": "After step 03 (03-change-review.json). The person approves."},
    ]
    return prepared(tmp_path, steps=steps, gates=gates, approvals=approvals, level="task")


BUG_GATE = "gate the repository's checks after 02, round 1"


@needs_node
def test_a_merge_approval_without_an_executor_step_changes_no_code(tmp_path: Path) -> None:
    """ship-change waits for the person's merge of their own branch: no executor, so no worktree, which would show the
    review the target branch instead of the change; every step is told to change nothing."""
    steps = [
        {"step": "01", "skill": "impact", "phase": "assess", "reads": ["00-plan.json"]},
        {"step": "02", "skill": "change-review", "phase": "check", "reads": ["01-impact.json"]},
    ]
    approvals = [
        {"point": "plan", "status": "approved", "at": "2026-11-30T10:21:00+01:00"},
        {"point": "merge", "status": "pending", "note": "The person merges their own branch."},
    ]
    prep = prepared(tmp_path, steps=steps, gates=[], approvals=approvals, level="task")
    responses = happy(tmp_path, prep)
    responses["report"] = {**responses["report"], "closed": False}
    out = run(tmp_path, responses, args=prep["folder"])
    assert "worktree" not in labels(out)
    text = prompt(out, "02 change-review")
    assert "Change nothing in the repository." in text and str(tmp_path / "acme-index") in text
    assert "run/" not in text


@needs_node
def test_the_review_after_an_executor_reads_the_runs_branch(tmp_path: Path) -> None:
    """change-review runs after fix: it reads every commit of run/<run-id> against the base the worktree was made from,
    not HEAD~1 and not the repository's own checkout."""
    prep = bugfix(tmp_path)
    responses = happy(tmp_path, prep)
    responses["worktree"] = {"ok": True, "path": str(tmp_path / "wt"), "branch": f"run/{RUN}", "base": "main"}
    responses[BUG_GATE] = {"status": "pass", "summary": "every gate passed"}
    responses["report"] = {**responses["report"], "closed": False}
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out)[:3] == ["prepare", "worktree", "01 bug-hunt"]
    review = prompt(out, "03 change-review")
    assert f"the range main...run/{RUN} in the worktree {tmp_path / 'wt'}" in review
    assert "never HEAD~1 alone" in review
    assert "the range" not in prompt(out, "01 bug-hunt") and "the range" not in prompt(out, "02 fix")
    assert out["result"]["waiting_for_person"] == ["merge"] and out["result"]["pull_requests"] == []


@needs_node
def test_after_the_merge_yes_the_pull_request_is_opened_and_its_address_recorded(tmp_path: Path) -> None:
    """ADRs 0013 and 0017: after the person's merge yes the runner runs the executor's work.publish commands and
    writes the address into the executor's record with run_folder.py published; the report names it."""
    prep = bugfix(tmp_path, merge="approved")
    prep["approvals"][1]["note"] += " Approved by Ana Example."
    recorded = status(("01", "bug-hunt"), ("02", "fix"), ("03", "change-review"))["recorded"]
    recorded[1].update(publish=True, pull_request="")
    prep["recorded"] = recorded
    responses = happy(tmp_path, prep)
    url = "https://github.example.com/acme/acme-orders/pull/15"
    responses["publish"] = {"status": "published", "pull_requests": [{"step": "02", "url": url}], "summary": "pushed"}
    receipt = {"publication": f"Pushed: yes. Pull request opened: yes ({url}). Merged: unverified."}
    responses["publish"]["handoff"] = receipt
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out) == ["prepare", "publish", "report"]
    text = prompt(out, "publish")
    assert f"{prep['folder']}/records/02-fix.json" in text and "work.publish" in text
    assert f"run_folder.py published {prep['folder']} <NN> --url <address>" in text
    assert "no merge" in text and "Approved by Ana Example." in text
    assert url in prompt(out, "report")
    assert out["result"]["status"] == "done" and out["result"]["pull_requests"] == [{"step": "02", "url": url}]
    assert out["result"]["publication"] == receipt["publication"]

    recorded[1]["pull_request"] = url  # opened already: a rerun publishes nothing again
    prep["handoff"] = receipt
    out = run(tmp_path, happy(tmp_path, prep), args=prep["folder"])
    assert out["result"]["pull_requests"] == [{"step": "02", "url": url}]
    assert labels(out) == ["prepare", "report"]
    assert out["result"]["publication"] == receipt["publication"]

    recorded[1]["pull_request"] = ""
    run_summary = "Check the remote.\n\nPushed: unverified. Pull request opened: unverified. Merged: unverified."
    responses["publish"] = {
        "status": "failed",
        "pull_requests": [],
        "summary": "git push: rejected.",
        "run_summary": run_summary,
    }
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out) == ["prepare", "publish"] and out["result"]["status"] == "stopped"
    assert "rejected" in out["result"]["why"]
    assert out["result"]["summary"] == run_summary
    assert out["result"]["publication"] == "Pushed: unverified. Pull request opened: unverified. Merged: unverified."


@needs_node
def test_a_step_after_the_merge_yes_runs_once_the_pull_request_is_open(tmp_path: Path) -> None:
    """incident-run: the merge approval stands after the review and before the postmortem, so the pull request is
    opened before the postmortem runs."""
    prep = bugfix(tmp_path, merge="approved")
    prep["steps"].append(
        {"step": "04", "skill": "postmortem", "phase": "report", "reads": ["01-bug-hunt.json", "02-fix.json"]}
    )
    recorded = status(("01", "bug-hunt"), ("02", "fix"), ("03", "change-review"))["recorded"]
    recorded[1].update(publish=True, pull_request="")
    prep["recorded"] = recorded
    responses = happy(tmp_path, prep)
    responses["publish"] = {"status": "published", "pull_requests": [{"step": "02", "url": "https://x.example/1"}]}
    responses["publish"]["summary"] = "pushed"
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out) == ["prepare", "worktree", "publish", "04 postmortem", "status after 04", "report"]


def feature_plan(tmp_path: Path, level: str) -> dict[str, Any]:
    """A plan of the plan-feature kind: the split and the estimate, then the person's yes at the level point."""
    steps = [
        {"step": "01", "skill": "ticket-split", "phase": "plan", "reads": ["00-plan.json"]},
        {"step": "02", "skill": "estimate", "phase": "plan", "reads": ["00-plan.json", "01-ticket-split.json"]},
    ]
    approvals = [
        {"point": "plan", "status": "approved", "at": "2026-11-30T10:21:00+01:00"},
        {"point": "level", "status": level, "note": "After step 02 (02-estimate.json). The plan of the children."},
    ]
    return prepared(tmp_path, steps=steps, gates=[], approvals=approvals, level="feature")


@needs_node
def test_the_level_approval_after_the_last_step_stops_before_the_report(tmp_path: Path) -> None:
    prep = feature_plan(tmp_path, "pending")
    out = run(tmp_path, happy(tmp_path, prep), args=prep["folder"])
    assert labels(out)[-1] == "status after 02" and "tracker" not in labels(out)
    assert out["result"]["status"] == "needs-approval" and out["result"]["point"] == "level"
    assert "--point level" in out["result"]["how"]


@needs_node
def test_after_the_level_yes_the_work_items_go_to_the_tracker_writer_before_the_report(tmp_path: Path) -> None:
    """ADR 0021: the plan a split wrote reaches tracker.py only after the person's yes, with the name they gave."""
    prep = feature_plan(tmp_path, "approved")
    prep["approvals"][1]["note"] += " Approved by Ana Example."
    prep["recorded"] = status(("01", "ticket-split"), ("02", "estimate"))["recorded"]
    responses = happy(tmp_path, prep)
    responses["tracker"] = {"status": "locked", "item_file": "", "summary": "tracker.write is locked; nothing written"}
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out) == ["prepare", "tracker", "report"]
    text = prompt(out, "tracker")
    assert f"{prep['folder']}/records/01-ticket-split.json" in text and '"The feature file"' in text
    assert f"tracker.py apply {prep['folder']}/work-items.json --approved-by" in text
    assert f"--profile-json {prep['folder']}/run.json" in text and "Approved by Ana Example." in text
    assert "Never call gh or az" in text
    assert "(locked): tracker.write is locked" in prompt(out, "report")
    assert out["result"]["tracker"] == "locked"


@needs_node
def test_after_the_level_yes_the_tracker_runs_before_write_docs_writes_the_item_file(tmp_path: Path) -> None:
    """ADR 0013: the item file is executor work on the run's branch. After the level yes the work items reach
    tracker.py with --links-later, then write-docs writes the file in the worktree, the gate runs, and the run stops
    for the merge approval; nothing writes into the repository's own checkout."""
    prep = feature_plan(tmp_path, "approved")
    prep["approvals"][1]["note"] += " Approved by Ana Example."
    prep["approvals"].append({"point": "merge", "status": "pending", "note": "After step 03 (03-write-docs.json)."})
    prep["steps"].append(
        {"step": "03", "skill": "write-docs", "phase": "do", "reads": ["00-plan.json", "01-ticket-split.json"]}
    )
    prep["gates"] = [{"name": "the repository's checks", "after": "03", "check": "gates.py run: the profile's gates"}]
    prep["recorded"] = status(("01", "ticket-split"), ("02", "estimate"))["recorded"]
    responses = happy(tmp_path, prep)
    responses["tracker"] = {"status": "written", "item_file": "docs/product/features/day-totals-api.md", "summary": "3"}
    responses["gate the repository's checks after 03, round 1"] = {"status": "pass", "summary": "every gate passed"}
    responses["report"] = {**responses["report"], "closed": False}
    out = run(tmp_path, responses, args=prep["folder"])
    assert labels(out) == [
        "prepare",
        "worktree",
        "tracker",
        "03 write-docs",
        "status after 03",
        "gate the repository's checks after 03, round 1",
        "report",
    ]
    text = prompt(out, "tracker")
    assert "--links-later" in text and "Write nothing into the repository" in text
    assert str(tmp_path / "wt") in prompt(out, "03 write-docs")
    assert out["result"]["waiting_for_person"] == ["merge"] and out["result"]["tracker"] == "written"


@needs_node
def test_a_level_yes_without_a_split_calls_no_tracker(tmp_path: Path) -> None:
    prep = feature_plan(tmp_path, "approved")
    prep["steps"] = prep["steps"][1:]
    prep["recorded"] = status(("02", "estimate"))["recorded"]
    out = run(tmp_path, happy(tmp_path, prep), args=prep["folder"])
    assert labels(out) == ["prepare", "report"] and out["result"]["tracker"] is None


# ---------------------------------------------------------------------------- input


@needs_node
def test_without_a_folder_the_newest_run_of_the_repository_is_taken(tmp_path: Path) -> None:
    prep = prepared(tmp_path, status="done")
    out = run(tmp_path, {"prepare": prep})
    assert "newest run of that repository" in prompt(out, "prepare")
    out = run(tmp_path, {"prepare": prep}, args={"folder": prep["folder"], "scripts": prep["scripts"]})
    text = prompt(out, "prepare")
    assert f"The run folder is {prep['folder']}." in text and f"The scripts are in {prep['scripts']}." in text
