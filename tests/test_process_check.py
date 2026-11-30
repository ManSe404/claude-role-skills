"""process_check.py: the process templates, the planner's rule, the plan drafted from a template, the plan's check."""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, load, make_repo

SCRIPT = ROOT / "shared" / "process_check.py"
pc = load(SCRIPT)
record_check = load(ROOT / "shared" / "record_check.py")
PROCESSES = ROOT / "plugins" / "workflows" / "processes"
TEMPLATE = tomllib.loads((PROCESSES / "architecture-assessment.toml").read_text(encoding="utf-8"))
MODEL_BUILD = tomllib.loads((PROCESSES / "model-build.toml").read_text(encoding="utf-8"))
SCHEMAS = record_check.Schemas(ROOT / "shared")
SKILLS = {p.parent.name for p in ROOT.glob("plugins/*/skills/*/SKILL.md")}
RUN = "2026-11-29-2200-architecture-assessment"


def cli(*args: str, script: Path = SCRIPT) -> tuple[int, Any]:
    proc = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, check=False, timeout=60)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout else proc.stderr


def problems(template: dict[str, Any], name: str = "architecture-assessment.toml") -> list[str]:
    errs, _ = pc.template_problems(template, name, SCHEMAS, SKILLS)
    return list(errs)


def changed(**changes: Any) -> dict[str, Any]:
    data = copy.deepcopy(TEMPLATE)
    data.update(changes)
    return data


def plan_args(repo: Path, *extra: str) -> list[str]:
    return [
        "plan", "architecture-assessment", str(repo), "--run", RUN, "--ask", "Assess it before we own it.",
        "--level-rule", "It reads the whole system (ADR 0020: architecture).", "--chosen-by", "name",
        "--why", "Started by name while the catalogue holds fewer than three processes (ADR 0015).", *extra,
    ]  # fmt: skip


# ---------------------------------------------------------------------------- the templates


def test_every_template_passes_and_names_its_file() -> None:
    code, out = cli("check")
    assert code == 0, out
    assert out["catalogue"]["found"] and out["catalogue"]["skills"] == len(SKILLS)
    assert [Path(t["file"]).name for t in out["templates"]] == ["architecture-assessment.toml", "model-build.toml"]
    assert all(t["warnings"] == [] for t in out["templates"])


def test_the_first_template_is_the_pilot_as_the_roadmap_says() -> None:
    steps = pc.steps_of(TEMPLATE)
    assert [s["skill"] for s in steps] == [
        "codebase-map", "arch-c4", "code-audit", "dependency-audit", "test-gap", "data-review", "cloud-review",
        "ai-review", "security-audit", "threat-model",
    ]  # fmt: skip
    assert {s["skill"]: s.get("parallel_group") for s in steps}["dependency-audit"] == "audits"
    assert {s["skill"]: s.get("when") for s in steps if "when" in s} == {
        "data-review": "data",
        "cloud-review": "cloud",
        "ai-review": "ai",
        "security-audit": "exposed",
        "threat-model": "exposed",
    }
    assert (TEMPLATE["family"], TEMPLATE["level"], TEMPLATE["changes_code"], TEMPLATE["gates"]) == (
        "assessment",
        "architecture",
        False,
        [],
    )
    sections = {s["name"]: s for s in TEMPLATE["report"]["sections"]}
    assert list(sections) == ["services", "development", "security", "data", "cloud", "ai"]
    assert sections["security"]["from"] == ["dependency-audit", "code-audit", "security-audit", "threat-model"]
    not_covered = " ".join(sections["security"]["not_covered"])
    assert "takes no outside input" in not_covered and "`exposed`" in not_covered


def test_the_model_build_template_is_research_beside_the_feature_level() -> None:
    """ADR 0011: research is assessment work that feeds the decision of the level that asked; a prediction one team
    acts on is a feature (ADR 0020). The steps keep the model-build chain's order (ADR 0022)."""
    steps = pc.steps_of(MODEL_BUILD)
    assert [s["skill"] for s in steps] == ["ds-frame", "ds-explore", "ds-dataset", "ds-evaluate", "ds-experiment"]
    assert {s["phase"] for s in steps} == {"assess"}
    assert {s["skill"]: s.get("parallel_group") for s in steps if "parallel_group" in s} == {
        "ds-dataset": "checks",
        "ds-evaluate": "checks",
    }
    assert {s["skill"]: s.get("when") for s in steps if "when" in s} == {
        "ds-dataset": "split",
        "ds-evaluate": "predictions",
        "ds-experiment": "experiment",
    }
    assert (MODEL_BUILD["family"], MODEL_BUILD["level"], MODEL_BUILD["inputs"]) == ("assessment", "feature", ["table"])
    assert (MODEL_BUILD["changes_code"], MODEL_BUILD["gates"], MODEL_BUILD["report"]["base"]) == (
        False,
        [],
        "assessment",
    )
    assert problems(MODEL_BUILD, "model-build.toml") == []


def test_an_unknown_skill_is_refused() -> None:
    data = changed()
    data["phases"]["assess"]["steps"][0]["skill"] = "map-everything"
    assert "is not a skill of the catalogue" in " ".join(problems(data))


def test_a_missing_phase_of_the_skeleton_is_refused() -> None:
    data = changed()
    del data["phases"]["decide"]
    assert "template.phases.decide: missing" in problems(data)
    data = changed()
    data["phases"]["plan"] = {}
    assert "either steps or none" in " ".join(problems(data))


def test_a_read_that_names_no_earlier_step_is_refused() -> None:
    data = changed()
    data["phases"]["assess"]["steps"][1]["reads"] = ["test-gap"]
    assert "test-gap is not an earlier step of this template" in " ".join(problems(data))


def test_a_template_that_changes_code_needs_a_gate_a_do_step_and_the_merge() -> None:
    data = changed(changes_code=True)
    data["phases"]["do"] = {"steps": [{"skill": "bug-hunt", "reads": ["test-gap"]}]}
    errs = " ".join(problems(data))
    assert "runs `gates` after its do step" in errs and "ends at the person's merge" in errs
    data["gates"] = [{"name": "the repository's checks", "after": "bug-hunt", "check": "gates"}]
    data["approvals"].append({"point": "merge"})
    assert problems(data) == []
    data["phases"]["do"] = {"none": "nothing"}
    data["gates"] = []
    assert "has a step that does it" in " ".join(problems(data))


def test_parallel_groups_stand_together_and_never_read_each_other() -> None:
    data = changed()
    steps = data["phases"]["assess"]["steps"]
    steps[3]["reads"] = ["code-audit"]
    assert "runs in the same parallel group 'audits'" in " ".join(problems(data))
    data = changed()
    data["phases"]["assess"]["steps"][4]["parallel_group"] = "areas"
    data["phases"]["assess"]["steps"][5]["parallel_group"] = "audits"
    assert "the steps of 'audits' stand next to each other" in " ".join(problems(data))


def test_conditions_gates_approvals_and_the_report_are_cross_checked() -> None:
    data = changed()
    data["phases"]["assess"]["steps"][5]["when"] = "warehouse"
    data["gates"] = [{"name": "checks", "after": "ai-review", "check": "nobody"}]
    data["approvals"] = [{"point": "level", "after": "nowhere"}]
    data["report"]["base"] = "execution"
    data["report"]["sections"][0]["from"] = ["docs-draft"]
    data["conditions"]["ai"]["contains"] = "(unclosed"
    errs = " ".join(problems(data, "elsewhere.toml"))
    for expected in (
        "warehouse is not one of the conditions",
        "runs only when ai",
        "`gates` (the profile's commands) or a step's id",
        "one point `plan`",
        "nowhere is not a step",
        "the base is the family's, assessment",
        "docs-draft is not a step of this template",
        "not a regular expression",
        "lives in architecture-assessment.toml, not elsewhere.toml",
    ):
        assert expected in errs, expected


def test_the_schema_refuses_an_unknown_field_and_a_bad_toml_file(tmp_path: Path) -> None:
    assert "template.owner: unknown field" in " ".join(problems(changed(owner="someone")))
    (tmp_path / "broken.toml").write_text("name = [", encoding="utf-8")
    code, out = cli("check", str(tmp_path / "broken.toml"))
    assert code == 1 and out["templates"][0]["problems"][0].startswith("not TOML")


# ---------------------------------------------------------------------------- the planner's rule


def test_list_applies_the_rule_of_input_and_level() -> None:
    code, out = cli("list")
    assert code == 0 and [p["name"] for p in out["processes"]] == ["architecture-assessment", "model-build"]
    assert out["start_by_name"] is True and out["catalogue_size"] == 0
    assert out["processes"][0]["steps"][-1] == "threat-model (when exposed)"
    assert cli("list", "--input", "repository", "--level", "architecture")[1]["matched"] == ["architecture-assessment"]
    assert cli("list", "--input", "table", "--level", "feature")[1]["matched"] == ["model-build"]  # research input
    assert cli("list", "--input", "table", "--level", "architecture")[1]["rule"] == "none"  # a model service: ask
    out = cli("list", "--input", "stack-trace", "--level", "task")[1]
    assert (out["rule"], out["matched"]) == ("none", [])


def test_two_matching_templates_are_several(tmp_path: Path) -> None:
    shutil.copy(PROCESSES / "architecture-assessment.toml", tmp_path)
    text = (PROCESSES / "architecture-assessment.toml").read_text(encoding="utf-8")
    second = text.replace('name = "architecture-assessment"', 'name = "system-review"').replace(
        '"draft"', '"catalogue"'
    )
    (tmp_path / "system-review.toml").write_text(second, encoding="utf-8")
    code, out = cli("list", "--processes", str(tmp_path), "--input", "repository", "--level", "architecture")
    assert code == 0 and out["rule"] == "several" and out["catalogue_size"] == 1


# ---------------------------------------------------------------------------- the plan


@pytest.mark.parametrize(
    ("files", "kept"),
    [
        ({"app.py": "print('hi')\n"}, []),
        ({"models/orders.sql": "select 1\n"}, ["data-review"]),
        ({"infra/main.tf": 'resource "x" "y" {}\n'}, ["cloud-review"]),
        ({"bot.py": "from openai import OpenAI\n"}, ["ai-review"]),
        ({"Program.cs": "using Microsoft.SemanticKernel;\n"}, ["ai-review"]),  # the SDKs ai-review's inventory names
        ({"web/chat.tsx": 'import { google } from "@ai-sdk/google";\n'}, ["ai-review"]),
        ({"bot.py": "import litellm\n"}, ["ai-review"]),
        ({"bot.py": "# no model here\n", "notes.md": "openai\n"}, []),
        # an entry point that takes outside input brings in the security review and the threat model
        ({"app.py": "@app.get('/orders')\ndef orders(): ...\n"}, ["security-audit", "threat-model"]),
        (
            {"Api/OrdersController.cs": "[HttpGet]\npublic IActionResult Get() => Ok();\n"},
            ["security-audit", "threat-model"],
        ),
        ({"Dockerfile": "FROM python:3.12\nEXPOSE 8080\n"}, ["security-audit", "threat-model"]),
        ({"README.md": "The server listens on port 8080.\n"}, []),
    ],
)
def test_the_plan_keeps_a_conditional_step_only_when_its_condition_holds(
    tmp_path: Path, files: dict[str, str], kept: list[str]
) -> None:
    repo = make_repo(tmp_path / "repo", files)
    code, out = cli(*plan_args(repo))
    assert code == 0, out
    plan = out["plan"]
    skills = [s["skill"] for s in plan["steps"]]
    assert skills == ["codebase-map", "arch-c4", "code-audit", "dependency-audit", "test-gap", *kept]
    dropped = {d["skill"] for d in plan["deviations"]}
    assert dropped == {"data-review", "cloud-review", "ai-review", "security-audit", "threat-model"} - set(kept)
    assert all(d["action"] == "drop" and "no file matches" in d["why"] for d in plan["deviations"])
    assert next(iter(plan)) == "schema" and plan["schema"] == "record/1"  # the version it writes (ADR 0026)
    assert plan["status"] == "needs-approval" and plan["approvals"][0] == {
        "point": "plan",
        "status": "pending",
        "note": TEMPLATE["approvals"][0]["note"],
    }
    assert plan["estimate"]["tokens"] == 200000 * len(skills)
    assert record_check.check(plan, "plan", "00-plan.json", SCHEMAS, None)[0] == []


@pytest.mark.parametrize(
    ("files", "kept"),
    [
        (["snapshots.csv"], []),
        (["data/train.csv", "data/test.csv"], ["ds-dataset"]),
        (["data/predictions.csv"], ["ds-evaluate", "ds-experiment"]),
        (["data/experiment_clean.csv"], ["ds-experiment"]),
        (
            ["churn_train_2025.csv", "scored_holdout.jsonl", "ab_test_result.csv"],
            ["ds-dataset", "ds-evaluate", "ds-experiment"],
        ),
        (["constraints.csv", "nps_scores.csv", "model/train.py"], []),
    ],
)
def test_the_model_build_plan_keeps_the_steps_whose_data_exists(
    tmp_path: Path, files: list[str], kept: list[str]
) -> None:
    """A step whose input file is not in the folder is dropped with the reason; frame and explore always run."""
    repo = make_repo(tmp_path / "repo", {name: "id,y\n1,0\n" for name in files})
    args = [
        "plan",
        "model-build",
        str(repo),
        "--run",
        "2026-11-30-0900-model-build",
        "--ask",
        "napravi EDA za ovu tabelu",
    ]
    args += ["--level-rule", "Research beside a feature (ADRs 0011, 0020).", "--chosen-by", "rule", "--why", "table"]
    code, out = cli(*args)
    assert code == 0, out
    steps = out["plan"]["steps"]
    assert [s["skill"] for s in steps] == ["ds-frame", "ds-explore", *kept]
    assert {d["skill"] for d in out["plan"]["deviations"]} == {"ds-dataset", "ds-evaluate", "ds-experiment"} - set(kept)
    assert out["plan"]["family"] == "assessment" and out["plan"]["level"]["name"] == "feature"
    if kept == ["ds-dataset", "ds-evaluate", "ds-experiment"]:
        assert steps[2]["parallel"] == steps[3]["parallel"] == "checks"
        assert steps[4]["reads"] == ["00-plan.json", "01-ds-frame.json", "03-ds-dataset.json", "04-ds-evaluate.json"]


def test_the_plan_numbers_the_steps_and_their_reads(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {"a.py": "x = 1\n"})
    out = cli(*plan_args(repo, "-o", str(tmp_path / "00-plan.json")))[1]
    steps = {s["skill"]: s for s in out["plan"]["steps"]}
    assert steps["codebase-map"] == {
        "step": "01",
        "skill": "codebase-map",
        "phase": "assess",
        "reads": ["00-plan.json"],
    }
    assert steps["test-gap"]["reads"] == ["00-plan.json", "01-codebase-map.json", "03-code-audit.json"]
    assert steps["code-audit"]["parallel"] == steps["dependency-audit"]["parallel"] == "audits"
    assert "parallel" not in steps["test-gap"]
    written = json.loads((tmp_path / "00-plan.json").read_text(encoding="utf-8"))
    assert written == out["plan"] and out["written"] == str(tmp_path / "00-plan.json")
    code, again = cli(*plan_args(repo, "-o", str(tmp_path / "00-plan.json")))
    assert code == 1 and again["problems"][-1].startswith("-o: ") and "written" not in again
    assert (
        written["version"] == json.loads((ROOT / "plugins/workflows/.claude-plugin/plugin.json").read_text())["version"]
    )


def test_a_lone_member_of_a_parallel_group_runs_alone(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {"q.sql": "select 1\n", "main.tf": "x\n"})
    steps = cli(*plan_args(repo))[1]["plan"]["steps"]
    assert {s["skill"]: s.get("parallel") for s in steps[5:]} == {"data-review": "areas", "cloud-review": "areas"}
    repo = make_repo(tmp_path / "repo2", {"q.sql": "select 1\n"})
    assert "parallel" not in cli(*plan_args(repo))[1]["plan"]["steps"][5]


def test_check_plan_holds_the_plan_to_its_template(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {"a.py": "x = 1\n"})
    cli(*plan_args(repo, "-o", str(tmp_path / "00-plan.json")))
    code, out = cli("check-plan", str(tmp_path / "00-plan.json"))
    assert code == 0, out
    plan = json.loads((tmp_path / "00-plan.json").read_text(encoding="utf-8"))
    plan["steps"].append({"step": "06", "skill": "docs-draft", "phase": "report", "reads": ["00-plan.json"]})
    plan["steps"] = [s for s in plan["steps"] if s["skill"] != "arch-c4"]
    plan["family"] = "documentation"
    (tmp_path / "bad.json").write_text(json.dumps(plan), encoding="utf-8")
    code, out = cli("check-plan", str(tmp_path / "bad.json"))
    errs = " ".join(out["problems"])
    assert code == 1
    for expected in ("plan.family: documentation", "docs-draft is not in the template", "step arch-c4 is missing"):
        assert expected in errs, expected
    plan["family"] = "assessment"
    plan["deviations"] += [
        {"action": "add", "skill": "docs-draft", "why": "The person asked for an onboarding guide."},
        {"action": "drop", "skill": "arch-c4", "why": "The C4 page from last week is current."},
    ]
    for step in plan["steps"]:
        step["reads"] = [r for r in step["reads"] if r != "02-arch-c4.json"]
    (tmp_path / "ok.json").write_text(json.dumps(plan), encoding="utf-8")
    code, out = cli("check-plan", str(tmp_path / "ok.json"))
    assert code == 0, out["problems"]
    plan["steps"][-1]["phase"] = "check"
    plan["steps"][0]["phase"] = "decide"
    (tmp_path / "phase.json").write_text(json.dumps(plan), encoding="utf-8")
    code, out = cli("check-plan", str(tmp_path / "phase.json"))
    assert code == 1 and out["problems"] == ["plan.steps[0].phase: the template puts codebase-map in assess"]


def test_unknown_template_and_missing_folders_exit_2(tmp_path: Path) -> None:
    code, err = cli("plan", "no-such-process", str(tmp_path), "--run", RUN, "--ask", "a", "--level-rule", "b",
                    "--chosen-by", "name", "--why", "c")  # fmt: skip
    assert code == 2 and "no template no-such-process" in err and "architecture-assessment" in err
    code, err = cli("list", "--processes", str(tmp_path / "nowhere"))
    assert code == 2 and "no processes folder found" in err
    code, err = cli("check", "--catalogue", str(tmp_path / "nowhere"))
    assert code == 2 and "not a folder" in err


# ---------------------------------------------------------------------------- the copies in the skills


@pytest.mark.parametrize("skill", ["plan", "run"])
def test_a_skill_copy_finds_its_templates_and_the_catalogue(skill: str) -> None:
    copy_script = ROOT / "plugins" / "workflows" / "skills" / skill / "scripts" / "process_check.py"
    code, out = cli("check", script=copy_script)
    assert code == 0, out
    assert Path(out["templates"][0]["file"]).parent == copy_script.parent.parent / "references" / "processes"
    assert out["catalogue"]["skills"] == len(SKILLS)


def test_copied_into_a_project_the_catalogue_is_the_skills_folder(tmp_path: Path) -> None:
    skills = tmp_path / "project" / ".claude" / "skills"
    for name in ("plan", "codebase-map", "arch-c4"):
        source = next(ROOT.glob(f"plugins/*/skills/{name}"))
        shutil.copytree(source, skills / name)
    code, out = cli("check", script=skills / "plan" / "scripts" / "process_check.py")
    assert code == 1 and out["catalogue"] == {"found": True, "from": str(skills), "skills": 3}
    assert "code-audit is not a skill of the catalogue" in " ".join(out["templates"][0]["problems"])
