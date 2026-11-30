"""mission_from_plan.py, way 3 of carrying out a plan: a Mission Control mission written from a run's approved plan."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, load

SCRIPT = ROOT / "shared" / "mission_from_plan.py"
COPY = ROOT / "plugins" / "workflows" / "skills" / "run" / "scripts" / "mission_from_plan.py"
mp = load(SCRIPT)
EXAMPLE = ROOT / "tests" / "data" / "runs" / "2026-11-29-1015-architecture-assessment"
RUN = EXAMPLE.name


def cli(*args: str, script: Path = SCRIPT) -> tuple[int, Any]:
    proc = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, check=False, timeout=60)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout else proc.stderr


def example(tmp_path: Path) -> Path:
    """A copy of the example run: the approved plan, the code-audit record (step 02) and run.json."""
    folder = tmp_path / "runs" / RUN
    shutil.copytree(EXAMPLE, folder)
    return folder


def edit(path: Path, **changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    data.update(changes)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data


def plan_of(folder: Path) -> Path:
    return folder / "records" / "00-plan.json"


def written(folder: Path) -> dict[str, Any]:
    text = (folder / "mission.toml").read_text(encoding="utf-8")
    assert mp.spec_problems(text) == []
    data: dict[str, Any] = tomllib.loads(text)
    return data


def by_id(mission: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {c["id"]: c for c in mission["criteria"]}


def make_executor(folder: Path) -> None:
    """The example plan turned into one that changes code: a step in the do phase, the gates, the merge."""
    plan = json.loads(plan_of(folder).read_text(encoding="utf-8"))
    plan["steps"].append({"step": "06", "skill": "change-review", "phase": "do", "reads": ["05-test-gap.json"]})
    profile = "gates.py run: the profile's gates.commands"
    plan["gates"] = [
        {"name": "the repository's own checks", "after": "06", "check": profile},
        {"name": "the audit's verdict", "after": "06", "check": "the verdict of 02-code-audit.json"},
        {"name": "the checks again", "after": "06", "check": profile},
    ]
    plan["approvals"].append({"point": "merge", "status": "pending", "note": "The person merges."})
    plan_of(folder).write_text(json.dumps(plan, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------- write


def test_the_example_run_becomes_a_mission_for_a_read_only_plan(tmp_path: Path) -> None:
    folder = example(tmp_path)
    code, out = cli("write", str(folder))
    assert code == 0, out
    assert out["mission"] == str(folder / "mission.toml") and out["branch"] is None
    mission = written(folder)
    assert mission["name"] == RUN
    assert mission["goal"] == "Assess acme-index before we take it over."
    assert "branch" not in mission, "a read-only plan has no branch"
    assert mission["protect"] == []
    assert list(by_id(mission)) == [
        "step-01-codebase-map",
        "step-02-code-audit",
        "step-03-dependency-audit",
        "step-04-arch-c4",
        "step-05-test-gap",
        "gate-make-lint-typecheck-test",
        "report",
    ]
    criteria = by_id(mission)
    assert criteria["gate-make-lint-typecheck-test"]["command"] == "make lint typecheck test"
    assert "record_check.py" in criteria["step-02-code-audit"]["text"]
    assert "report.md" in criteria["report"]["command"] and "report.html" in criteria["report"]["command"]
    assert all(1 <= c["timeout_seconds"] <= 7200 for c in mission["criteria"])
    assert "Read-only" in out["when"]


def test_a_plan_that_changes_code_gets_the_runs_branch_and_the_profiles_gates(tmp_path: Path) -> None:
    folder = example(tmp_path)
    make_executor(folder)
    code, out = cli("write", str(folder))
    assert code == 0, out
    mission = written(folder)
    assert mission["branch"] == f"run/{RUN}" == out["branch"]
    criteria = by_id(mission)
    gates = [c for c in criteria if c.startswith("gate-")]
    assert gates == ["gate-make-lint", "gate-make-typecheck", "gate-make-test"], "one per distinct command"
    assert [criteria[g]["command"] for g in gates] == ["make lint", "make typecheck", "make test"]
    assert "--verdict 02" in criteria["verdict-02-code-audit"]["command"]
    assert "step-06-change-review" in criteria


def test_a_run_without_profile_settings_takes_the_default_gates(tmp_path: Path) -> None:
    folder = example(tmp_path)
    make_executor(folder)
    edit(folder / "run.json", profile={"name": "default"})
    assert cli("write", str(folder))[0] == 0
    commands = [c["command"] for c in written(folder)["criteria"] if c["id"].startswith("gate-")]
    assert commands == list(mp.DEFAULT_GATES)


def test_the_report_needs_its_html_page_only_at_the_architecture_and_epic_level(tmp_path: Path) -> None:
    folder = example(tmp_path)
    edit(folder / "run.json", level="feature")
    assert cli("write", str(folder))[0] == 0
    report = by_id(written(folder))["report"]
    assert "report.md" in report["command"] and "report.html" not in report["command"]


def test_an_unapproved_plan_gives_no_mission(tmp_path: Path) -> None:
    folder = example(tmp_path)
    plan = json.loads(plan_of(folder).read_text(encoding="utf-8"))
    edit(plan_of(folder), status="needs-approval", approvals=[{"point": "plan", "status": "pending"}])
    assert plan["status"] == "done"
    code, out = cli("write", str(folder))
    assert code == 1 and "approved" in out["problems"][0]
    assert not (folder / "mission.toml").exists()


def test_a_mission_file_is_never_written_over(tmp_path: Path) -> None:
    folder = example(tmp_path)
    assert cli("write", str(folder))[0] == 0
    code, out = cli("write", str(folder))
    assert code == 1 and "exists" in out["problems"][0]
    other = tmp_path / "elsewhere.toml"
    code, out = cli("write", str(folder), "-o", str(other))
    assert code == 0 and out["mission"] == str(other) and other.is_file()


def test_protect_takes_repository_paths_and_never_the_records(tmp_path: Path) -> None:
    folder = example(tmp_path)
    code, out = cli("write", str(folder), "--protect", "tests/test_export.py", "--protect", "tests/test_export.py")
    assert code == 0, out
    assert written(folder)["protect"] == ["tests/test_export.py"]
    for bad in (str(folder / "records" / "00-plan.json"), "../outside.py"):
        code, out = cli("write", str(folder), "-o", str(tmp_path / "m.toml"), "--protect", bad)
        assert code == 1 and "inside the repository" in out["problems"][0]


def test_an_ask_with_quotes_and_control_characters_stays_valid_toml(tmp_path: Path) -> None:
    folder = example(tmp_path)
    ask = 'Assess "acme" \\ index,\nthen\tsay\x7f what breaks: čćž'
    plan = json.loads(plan_of(folder).read_text(encoding="utf-8"))
    plan["input"]["ask"] = ask
    plan_of(folder).write_text(json.dumps(plan), encoding="utf-8")
    assert cli("write", str(folder))[0] == 0
    assert written(folder)["goal"] == " ".join(ask.split())


def test_a_folder_that_is_not_a_run_is_refused(tmp_path: Path) -> None:
    code, out = cli("write", str(tmp_path))
    assert code == 2 and "not a run folder" in out


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ('name = ""\n[[criteria]]\nid = "a"\ntext = "t"\ncommand = "true"\n', "name"),
        ('name = "n"\n', "at least one"),
        ('name = "n"\n[[criteria]]\nid = "A b"\ntext = "t"\ncommand = "true"\n', "id must be"),
        ('name = "n"\n[[criteria]]\nid = "a"\ntext = "t"\ncommand = " "\n', "command"),
        ('name = "n"\n[[criteria]]\nid = "a"\ntext = "t"\ncommand = "true"\ntimeout_seconds = 7201\n', "timeout"),
        (
            'name = "n"\n[[criteria]]\nid = "a"\ntext = "t"\ncommand = "x"\n'
            '[[criteria]]\nid = "a"\ntext = "t"\ncommand = "y"\n',
            "unique",
        ),
        ('name = "n"\nbranch = ""\n[[criteria]]\nid = "a"\ntext = "t"\ncommand = "true"\n', "branch"),
        ('name = "n"\nkeep = ["a/b"]\n[[criteria]]\nid = "a"\ntext = "t"\ncommand = "true"\n', "keep"),
    ],
)
def test_the_rules_of_mission_controls_parser_are_checked(text: str, problem: str) -> None:
    assert any(problem in p for p in mp.spec_problems(text))


# ---------------------------------------------------------------------------- check


def test_a_step_criterion_holds_when_its_record_is_there_valid_added_and_done(tmp_path: Path) -> None:
    folder = example(tmp_path)
    code, out = cli("check", str(folder), "--step", "02")
    assert code == 0 and out["ok"] and out["skill"] == "code-audit"
    code, out = cli("check", str(folder), "--step", "01")
    assert code == 1 and "not written yet" in out["problems"][0]
    code, out = cli("check", str(folder), "--step", "09")
    assert code == 1 and "no step 09" in out["problems"][0]


def test_a_step_criterion_fails_on_a_record_not_added_blocked_or_of_another_run(tmp_path: Path) -> None:
    folder = example(tmp_path)
    record = folder / "records" / "02-code-audit.json"
    edit(folder / "run.json", records=["00-plan.json"])
    assert "run_folder.py add" in cli("check", str(folder), "--step", "02")[1]["problems"][0]
    edit(folder / "run.json", records=["00-plan.json", "02-code-audit.json"])
    edit(record, status="blocked")
    assert "ended blocked" in cli("check", str(folder), "--step", "02")[1]["problems"][0]
    edit(record, status="done", run="2026-11-29-0900-architecture-assessment")
    code, out = cli("check", str(folder), "--step", "02")
    assert code == 1 and "this folder is" in " ".join(out["problems"])
    record.write_text("{", encoding="utf-8")
    assert cli("check", str(folder), "--step", "02")[0] == 1


def test_a_verdict_criterion_fails_only_on_a_bad_tone(tmp_path: Path) -> None:
    folder = example(tmp_path)
    record = folder / "records" / "02-code-audit.json"
    code, out = cli("check", str(folder), "--verdict", "02")
    assert code == 1 and out["tone"] == "bad"
    data = json.loads(record.read_text(encoding="utf-8"))
    edit(record, verdict={**data["verdict"], "tone": "warn"})
    assert cli("check", str(folder), "--verdict", "02")[0] == 0


def test_the_criteria_run_from_mission_controls_export_and_decide_done(tmp_path: Path) -> None:
    """Mission Control runs each command with bash in its own export of the commit, outside the session."""
    folder = example(tmp_path)
    assert cli("write", str(folder))[0] == 0
    export = tmp_path / "export"
    export.mkdir()

    def passes(criterion: dict[str, Any]) -> bool:
        proc = subprocess.run(
            ["/bin/bash", "-c", criterion["command"]], cwd=export, capture_output=True, check=False, timeout=60
        )
        return proc.returncode == 0

    criteria = by_id(written(folder))
    assert passes(criteria["step-02-code-audit"])
    assert not passes(criteria["step-01-codebase-map"])
    assert not passes(criteria["report"])
    (folder / "report.md").write_text("# Report\n", encoding="utf-8")
    assert not passes(criteria["report"]), "the architecture level needs report.html too"
    (folder / "report.html").write_text("<html></html>\n", encoding="utf-8")
    assert passes(criteria["report"])


def test_the_run_skills_copy_writes_the_same_mission(tmp_path: Path) -> None:
    folder = example(tmp_path)
    code, out = cli("write", str(folder), script=COPY)
    assert code == 0, out
    assert str(COPY) in (folder / "mission.toml").read_text(encoding="utf-8")
