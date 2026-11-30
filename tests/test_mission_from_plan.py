"""mission_from_plan.py, way 3 of carrying out a plan: a Mission Control mission written from a run's approved plan."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from conftest import EXECUTOR_SKILLS, ROOT, git, load, make_repo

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
    """The example plan turned into one that changes code: an executor step, the gates, the merge."""
    plan = json.loads(plan_of(folder).read_text(encoding="utf-8"))
    plan["steps"].append({"step": "06", "skill": "fix", "phase": "do", "reads": ["05-test-gap.json"]})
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
    assert (
        out["steps"][0]
        == out["start"]
        == f"{mp.MISSION_CONTROL} start --repo <the repository> --spec {folder}/mission.toml"
    )
    assert out["steps"][1].endswith("status <the mission id> --wait 600")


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
    assert "step-06-fix" in criteria
    assert "--approval merge" in criteria["approval-merge"]["command"], "a merge with no step named waits at the end"
    assert "when the run has ended" in out["when"] and "checks a commit once" in out["when"]
    assert out["start"] == f"{mp.MISSION_CONTROL} start --repo <a clone> --spec {folder}/mission.toml"
    header = (folder / "mission.toml").read_text(encoding="utf-8").split("\nname = ")[0]
    assert "when the run has ended, in a clone without the run's branch" in header and "each commit" not in header


def test_a_code_changing_missions_steps_check_the_runs_commit_as_work(tmp_path: Path) -> None:
    """Mission Control checks a commit once and takes a branch that exists at the start as its starting point, so the
    mission of a run that changes code starts in a clone at the commit the run's branch started from, without the
    branch, and the branch is fetched after the start. The printed git steps do exactly that."""
    folder = example(tmp_path)
    make_executor(folder)
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    run["profile"]["settings"]["git"]["target"] = "trunk"
    edit(folder / "run.json", profile=run["profile"])
    code, out = cli("write", str(folder))
    assert code == 0, out
    repo = make_repo(tmp_path / "repo", {"a.txt": "one\n"})
    git(repo, "branch", "-m", "trunk")
    base = git(repo, "rev-parse", "HEAD").strip()
    who = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
    git(repo, "checkout", "-q", "-b", f"run/{RUN}")
    (repo / "a.txt").write_text("two\n", encoding="utf-8")
    git(repo, *who, "commit", "-q", "-am", "fix: the run's change")
    work = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "checkout", "-q", "trunk")
    (repo / "b.txt").write_text("later\n", encoding="utf-8")
    git(repo, "add", "b.txt")
    git(repo, *who, "commit", "-q", "-m", "docs: the target moves on")
    clone = tmp_path / "clone"
    places = {"<the repository>": str(repo), "<a clone>": str(clone)}
    steps = []
    for step in out["steps"]:
        for placeholder, path in places.items():
            step = step.replace(placeholder, path)
        steps.append(step)
    assert [s.split()[0] for s in steps] == ["git", "git", "uv", "git", "uv"], "clone, detach, start, fetch, status"
    for step in steps[:2]:
        subprocess.run(["bash", "-c", step], check=True, capture_output=True, timeout=60)
    assert git(clone, "rev-parse", "HEAD").strip() == base, "the mission starts where the run's branch started"
    assert git(clone, "branch", "--list", f"run/{RUN}") == "", "and the branch does not exist there yet"
    subprocess.run(["bash", "-c", steps[3]], check=True, capture_output=True, timeout=60)
    assert git(clone, "rev-parse", f"refs/heads/run/{RUN}").strip() == work, "the work arrives after the start"


def test_an_approval_without_an_executor_step_changes_no_code(tmp_path: Path) -> None:
    """ship-change waits for the person's merge of their own branch and writes nothing: a merge or scope approval
    alone makes no run branch, which would hold the target branch instead of the change. Only an executor step does."""
    folder = example(tmp_path)
    plan = json.loads(plan_of(folder).read_text(encoding="utf-8"))
    plan["approvals"] += [
        {"point": "scope", "status": "pending", "note": "After step 05 (05-test-gap.json). The merge is the person's."},
        {"point": "merge", "status": "pending", "note": "The person merges."},
    ]
    plan["steps"][-1]["phase"] = "do"  # a phase alone does not make a step change code either
    plan_of(folder).write_text(json.dumps(plan, indent=2), encoding="utf-8")
    code, out = cli("write", str(folder))
    assert code == 0, out
    assert out["branch"] is None and "branch" not in written(folder) and "Read-only" in out["when"]
    assert not mp.changes_code(plan)
    plan["steps"].append({"step": "06", "skill": "write-tests", "reads": ["05-test-gap.json"]})
    assert mp.changes_code(plan)


def test_the_executors_are_the_skills_that_say_so() -> None:
    """mission_from_plan.py and run-plan.js name the executors (ADR 0013); both lists follow the skills."""
    skills = sorted(s.name for s in EXECUTOR_SKILLS)
    assert sorted(mp.EXECUTORS) == skills
    script = (ROOT / "plugins" / "workflows" / "workflows" / "run-plan.js").read_text(encoding="utf-8")
    found = re.search(r"^const EXECUTORS = \[(.*)\]$", script, re.M)
    assert found and sorted(re.findall(r"'([\w-]+)'", found[1])) == skills


# ---------------------------------------------------------------------------- an approval in the middle of a run


def drafted(tmp_path: Path, template: str) -> Path:
    """A run folder whose plan is drafted from a real template on an empty repository and approved by the person."""
    env = {**os.environ, "CLAUDE_PAGES_DIR": str(tmp_path / "pages")}
    repo = tmp_path / "repo"
    repo.mkdir(exist_ok=True)

    def script(name: str, *args: str) -> Any:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "shared" / name), *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
            env=env,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        return json.loads(proc.stdout) if proc.stdout.startswith("{") else None

    folder = Path(script("run_folder.py", "new", "repo", template, "--level", "task")["folder"])
    plan = folder / "records" / "00-plan.json"
    script(
        "process_check.py", "plan", template, str(repo), "--run", folder.name, "--ask", "Fix it.",
        "--level-rule", "One pull request in one deployable (ADR 0020: task).", "--chosen-by", "name",
        "--why", "Started by name.", "-o", str(plan),
    )  # fmt: skip
    script("run_folder.py", "add", str(folder), str(plan))
    script("run_folder.py", "approve", str(folder), "--by", "person")
    return folder


def test_a_mid_run_approval_is_a_criterion_only_the_persons_yes_passes(tmp_path: Path) -> None:
    """bugfix stops after bug-hunt for the person's scope, and after the review for the merge: the mission waits at
    both, in plan order, and each criterion holds only once run_folder.py approve recorded the yes (ADR 0017)."""
    folder = drafted(tmp_path, "bugfix")
    code, out = cli("write", str(folder))
    assert code == 0, out
    mission = written(folder)
    assert mission["branch"] == f"run/{folder.name}", "bugfix holds the executor fix"
    assert list(by_id(mission))[:5] == [
        "step-01-bug-hunt",
        "approval-scope-after-01",
        "step-02-fix",
        "step-03-change-review",
        "approval-merge-after-03",
    ]
    criteria = by_id(mission)
    assert "--approval scope --after 01" in criteria["approval-scope-after-01"]["command"]
    assert "only the person" in criteria["approval-scope-after-01"]["text"]
    code, out = cli("check", str(folder), "--approval", "scope", "--after", "01")
    assert code == 1 and out["problems"] == ["approval scope after step 01: pending, waiting for the person's yes"]
    env = {**os.environ, "CLAUDE_PAGES_DIR": str(tmp_path / "pages")}
    approve = [sys.executable, str(ROOT / "shared" / "run_folder.py"), "approve", str(folder), "--point", "scope"]
    subprocess.run([*approve, "--by", "A"], check=True, capture_output=True, timeout=60, env=env)
    code, out = cli("check", str(folder), "--approval", "scope", "--after", "01")
    assert code == 0 and out["ok"] and out["statuses"] == ["approved"]
    assert cli("check", str(folder), "--approval", "merge")[0] == 1, "the merge is still the person's"
    code, out = cli("check", str(folder), "--approval", "level")
    assert code == 1 and "no approval point level" in out["problems"][0]


def test_a_read_only_run_with_a_mid_run_approval_waits_for_it_too(tmp_path: Path) -> None:
    """data-incident stops after pipeline-incident for the workaround and the rerun the person approves; it writes no
    code, so its mission has no branch, and it is not done before that yes."""
    folder = drafted(tmp_path, "data-incident")
    code, out = cli("write", str(folder))
    assert code == 0, out
    mission = written(folder)
    assert "branch" not in mission
    ids = list(by_id(mission))
    assert ids[:2] == ["step-01-pipeline-incident", "approval-scope-after-01"]
    assert ids[-1] == "report"
    plan = json.loads(plan_of(folder).read_text(encoding="utf-8"))
    edit(
        plan_of(folder),
        approvals=[{**a, "status": "declined"} if a["point"] == "scope" else a for a in plan["approvals"]],
    )
    code, out = cli("check", str(folder), "--approval", "scope", "--after", "01")
    assert code == 1 and out["problems"] == ["approval scope after step 01: declined"]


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
