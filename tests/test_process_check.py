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
DATA_INCIDENT = tomllib.loads((PROCESSES / "data-incident.toml").read_text(encoding="utf-8"))
PLATFORM_MONTH = tomllib.loads((PROCESSES / "platform-month.toml").read_text(encoding="utf-8"))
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
    assert [Path(t["file"]).name for t in out["templates"]] == [
        "architecture-assessment.toml", "data-incident.toml", "model-build.toml", "platform-month.toml"
    ]  # fmt: skip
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


def test_the_data_incident_template_is_execution_at_the_task_level() -> None:
    """ADR 0020: a failed load is fixed by one pull request in one deployable with no new contract. The steps keep the
    data-incident chain's order (ADR 0022); the person's yes to the workaround is where the team reruns the load, and
    the run is done only when data-quality's verdict on the held-back tables is not bad (ADR 0017)."""
    steps = pc.steps_of(DATA_INCIDENT)
    assert [(s["skill"], s["phase"]) for s in steps] == [
        ("pipeline-incident", "assess"), ("source-contract", "decide"), ("data-quality", "check")
    ]  # fmt: skip
    assert {s["skill"]: s.get("reads") for s in steps if "reads" in s} == {
        "source-contract": ["pipeline-incident"],
        "data-quality": ["pipeline-incident"],
    }
    assert {s["skill"]: s.get("when") for s in steps if "when" in s} == {"source-contract": "source"}
    assert (DATA_INCIDENT["family"], DATA_INCIDENT["level"], DATA_INCIDENT["inputs"]) == (
        "execution",
        "task",
        ["run-records"],
    )
    assert DATA_INCIDENT["changes_code"] is False and DATA_INCIDENT["report"]["base"] == "execution"
    assert DATA_INCIDENT["gates"] == [
        {"name": "held-back tables safe after the rerun", "after": "data-quality", "check": "data-quality"}
    ]
    points = [(a["point"], a.get("after")) for a in DATA_INCIDENT["approvals"]]
    assert points == [("plan", None), ("scope", "pipeline-incident")]
    not_covered = " ".join(DATA_INCIDENT["report"]["sections"][-1]["not_covered"])
    assert "fix is planned" in not_covered and "postmortem" in not_covered and "ADR 0014" in not_covered
    assert problems(DATA_INCIDENT, "data-incident.toml") == []


def test_the_platform_month_template_is_an_assessment_at_the_architecture_level() -> None:
    """ADR 0020: the review reads the whole platform and its cuts need several owners' yes (ADR 0011), so the highest
    level that matches is architecture; it changes nothing, so the base is assessment. The checks and the bill run at
    once; the guide of a served table reads both."""
    steps = pc.steps_of(PLATFORM_MONTH)
    assert [s["skill"] for s in steps] == ["data-quality", "data-cost", "data-product"]
    assert {s["phase"] for s in steps} == {"assess"}
    assert {s["skill"]: s.get("parallel_group") for s in steps if "parallel_group" in s} == {
        "data-quality": "month",
        "data-cost": "month",
    }
    assert steps[2]["reads"] == ["data-quality", "data-cost"] and steps[2]["when"] == "served"
    assert (PLATFORM_MONTH["family"], PLATFORM_MONTH["level"], PLATFORM_MONTH["inputs"]) == (
        "assessment",
        "architecture",
        ["period"],
    )
    assert (PLATFORM_MONTH["changes_code"], PLATFORM_MONTH["gates"], PLATFORM_MONTH["report"]["base"]) == (
        False,
        [],
        "assessment",
    )
    assert problems(PLATFORM_MONTH, "platform-month.toml") == []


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
    assert code == 0 and [p["name"] for p in out["processes"]] == [
        "architecture-assessment", "data-incident", "model-build", "platform-month"
    ]  # fmt: skip
    assert out["start_by_name"] is True and out["catalogue_size"] == 0
    assert out["processes"][0]["steps"][-1] == "threat-model (when exposed)"
    assert cli("list", "--input", "repository", "--level", "architecture")[1]["matched"] == ["architecture-assessment"]
    assert cli("list", "--input", "table", "--level", "feature")[1]["matched"] == ["model-build"]  # research input
    assert cli("list", "--input", "table", "--level", "architecture")[1]["rule"] == "none"  # a model service: ask
    assert cli("list", "--input", "run-records", "--level", "task")[1]["matched"] == ["data-incident"]  # a failed load
    assert cli("list", "--input", "run-records", "--level", "feature")[1]["rule"] == "none"  # the contract changes: ask
    assert cli("list", "--input", "period", "--level", "architecture")[1]["matched"] == ["platform-month"]  # a month
    assert cli("list", "--input", "repository", "--level", "architecture")[1]["rule"] == "one"  # a period is not a repo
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


# The planner's rule for each kind of task, as the person writes it (ADR 0020): the kind of input and the level that
# plan steps 3 and 4 set, in English and in Serbian, and the template process_check.py list picks from them.
SELECTION = [
    ("The nightly load_erp_orders run failed; the run records are in ops/.", "run-records", "task", "data-incident"),
    ("noćno punjenje je palo, run zapisi su u ops/", "run-records", "task", "data-incident"),
    ("October has closed on the data platform: do the monthly review.", "period", "architecture", "platform-month"),
    ("mesečni pregled platforme podataka za oktobar", "period", "architecture", "platform-month"),
    ("We inherited this repository; assess its architecture.", "repository", "architecture", "architecture-assessment"),
    ("do we need a model for churn", "table", "feature", "model-build"),
]


@pytest.mark.parametrize(("task", "kind", "level", "template"), SELECTION, ids=[s[0][:32] for s in SELECTION])
def test_the_planner_rule_picks_one_template_for_each_kind_of_task(
    task: str, kind: str, level: str, template: str
) -> None:
    code, out = cli("list", "--input", kind, "--level", level)
    assert code == 0 and (out["rule"], out["matched"]) == ("one", [template]), task


@pytest.mark.parametrize(
    ("files", "kept"),
    [
        ({"pipeline/silver/orders.sql": "select 1\n"}, []),
        ({"contracts/erp.yaml": "source: erp\n"}, ["source-contract"]),
        ({"ops/deliveries.jsonl": "{}\n"}, ["source-contract"]),
        ({"docs/contracts.md": "a page about contracts\n"}, []),
    ],
)
def test_the_data_incident_plan_checks_the_contract_only_when_there_is_one(
    tmp_path: Path, files: dict[str, str], kept: list[str]
) -> None:
    """The contract step runs when the repository holds a contract or a delivery log; the scope approval waits after
    the trace, and the gate on data-quality's verdict follows the last step, whichever steps stay."""
    repo = make_repo(tmp_path / "repo", files)
    run_id = "2026-11-30-0900-data-incident"
    args = ["plan", "data-incident", str(repo), "--run", run_id, "--ask", "the nightly load failed"]
    args += ["--level-rule", "One pull request in the loader, no new contract (ADR 0020: task).", "--chosen-by", "rule"]
    code, out = cli(*args, "--why", "run-records at the task level")
    assert code == 0, out
    plan = out["plan"]
    steps = plan["steps"]
    assert [s["skill"] for s in steps] == ["pipeline-incident", *kept, "data-quality"]
    assert steps[-1]["reads"] == ["00-plan.json", "01-pipeline-incident.json"] and steps[-1]["phase"] == "check"
    assert plan["gates"] == [
        {
            "name": "held-back tables safe after the rerun",
            "after": steps[-1]["step"],
            "check": f"the verdict of {steps[-1]['step']}-data-quality.json",
        }
    ]
    scope = plan["approvals"][1]
    assert scope["point"] == "scope" and scope["note"].startswith("After step 01 (01-pipeline-incident.json).")
    assert {d["skill"] for d in plan["deviations"]} == {"source-contract"} - set(kept)
    assert (plan["family"], plan["level"]["name"]) == ("execution", "task")


@pytest.mark.parametrize(
    ("files", "kept"),
    [
        ({"jobs/load.yaml": "steps: []\n"}, []),
        ({"ops/query_log.csv": "query,table\n"}, ["data-product"]),
        ({"docs/products/sales_daily.md": "# sales_daily\n"}, ["data-product"]),
    ],
)
def test_the_platform_month_plan_writes_a_guide_only_when_consumers_can_be_read(
    tmp_path: Path, files: dict[str, str], kept: list[str]
) -> None:
    repo = make_repo(tmp_path / "repo", files)
    args = ["plan", "platform-month", str(repo), "--run", "2026-11-30-0900-platform-month", "--ask", "close October"]
    args += ["--level-rule", "It reads the whole platform (ADR 0020: architecture).", "--chosen-by", "rule"]
    code, out = cli(*args, "--why", "period at the architecture level")
    assert code == 0, out
    steps = out["plan"]["steps"]
    assert [s["skill"] for s in steps] == ["data-quality", "data-cost", *kept]
    assert steps[0]["parallel"] == steps[1]["parallel"] == "month"
    if kept:
        assert steps[2]["reads"] == ["00-plan.json", "01-data-quality.json", "02-data-cost.json"]
    assert out["plan"]["gates"] == [] and [a["point"] for a in out["plan"]["approvals"]] == ["plan"]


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
