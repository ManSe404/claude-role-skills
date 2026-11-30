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

import build_fixture
import pytest
from conftest import ROOT, load, make_repo

SCRIPT = ROOT / "shared" / "process_check.py"
pc = load(SCRIPT)
record_check = load(ROOT / "shared" / "record_check.py")
ENTRY_POINTS = load(ROOT / "shared" / "entry_points.py")
PROCESSES = ROOT / "plugins" / "workflows" / "processes"
TEMPLATE = tomllib.loads((PROCESSES / "architecture-assessment.toml").read_text(encoding="utf-8"))
MODEL_BUILD = tomllib.loads((PROCESSES / "model-build.toml").read_text(encoding="utf-8"))
DATA_INCIDENT = tomllib.loads((PROCESSES / "data-incident.toml").read_text(encoding="utf-8"))
PLATFORM_MONTH = tomllib.loads((PROCESSES / "platform-month.toml").read_text(encoding="utf-8"))
SHIP_CHANGE = tomllib.loads((PROCESSES / "ship-change.toml").read_text(encoding="utf-8"))
INCIDENT_RUN = tomllib.loads((PROCESSES / "incident-run.toml").read_text(encoding="utf-8"))
BUGFIX = tomllib.loads((PROCESSES / "bugfix.toml").read_text(encoding="utf-8"))
CLOUD_FIX = tomllib.loads((PROCESSES / "cloud-fix.toml").read_text(encoding="utf-8"))
DELIVER_FEATURE = tomllib.loads((PROCESSES / "deliver-feature.toml").read_text(encoding="utf-8"))
NAMES = [
    "architecture-assessment", "bugfix", "cloud-fix", "data-incident", "deliver-feature", "dependency-upgrade",
    "document-repo", "incident-run", "model-build", "new-solution", "plan-epic", "plan-feature", "platform-month",
    "ship-change",
]  # fmt: skip
DOCUMENT_REPO = tomllib.loads((PROCESSES / "document-repo.toml").read_text(encoding="utf-8"))
DEPENDENCY_UPGRADE = tomllib.loads((PROCESSES / "dependency-upgrade.toml").read_text(encoding="utf-8"))
NEW_SOLUTION = tomllib.loads((PROCESSES / "new-solution.toml").read_text(encoding="utf-8"))
PLAN_FEATURE = tomllib.loads((PROCESSES / "plan-feature.toml").read_text(encoding="utf-8"))
PLAN_EPIC = tomllib.loads((PROCESSES / "plan-epic.toml").read_text(encoding="utf-8"))
BRIEF_RECORD = (
    ROOT / "plugins" / "solutions-architect" / "skills" / "solution-brief" / "references" / "example-record.json"
)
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
    assert [Path(t["file"]).name for t in out["templates"]] == [f"{name}.toml" for name in NAMES]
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
    # The yes at the scope point is all the run waits for: data-quality and the gate, not the runner, say whether the
    # rerun took, and the run itself reruns nothing.
    scope = DATA_INCIDENT["approvals"][1]["note"]
    assert "all the run waits for" in scope and "does not look for the rerun" in scope
    assert "reruns no job and changes no file" in scope and "the gate then holds the run at once" in scope
    not_covered = " ".join(DATA_INCIDENT["report"]["sections"][-1]["not_covered"])
    assert "bugfix run of its own" in not_covered and "postmortem" in not_covered and "ADR 0014" in not_covered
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


def test_the_ship_change_template_reviews_the_change_and_gates_on_its_verdict() -> None:
    """A change brought to the merge is execution at the task level (ADRs 0011, 0020); the review's verdict is the gate
    (ADR 0017), and the run changes nothing: the change is the person's own branch, where no executor writes (ADR
    0013)."""
    steps = pc.steps_of(SHIP_CHANGE)
    assert [(s["skill"], s["phase"]) for s in steps] == [
        ("impact", "assess"),
        ("change-review", "check"),
        ("bug-hunt", "check"),
        ("docs-draft", "check"),
        ("release", "report"),
    ]
    assert {s["skill"]: s.get("parallel_group") for s in steps if "parallel_group" in s} == {
        "change-review": "review",
        "bug-hunt": "review",
    }
    assert {s["skill"]: s["when"] for s in steps if "when" in s} == {"bug-hunt": "failing", "release": "releases"}
    # release waits for the person's merge, and only when it runs: the wait is conditional on the same condition
    assert [(a["point"], a.get("after"), a.get("when")) for a in SHIP_CHANGE["approvals"]] == [
        ("plan", None, None),
        ("scope", "docs-draft", "releases"),
    ]
    assert SHIP_CHANGE["report"]["sections"][-1]["from"] == ["release"]
    assert (SHIP_CHANGE["family"], SHIP_CHANGE["level"], SHIP_CHANGE["inputs"]) == ("execution", "task", ["diff"])
    assert SHIP_CHANGE["changes_code"] is False and "no executor" in SHIP_CHANGE["phases"]["do"]["none"].lower()
    assert SHIP_CHANGE["gates"] == [{"name": "review verdict", "after": "change-review", "check": "change-review"}]
    assert SHIP_CHANGE["report"]["base"] == "execution"
    assert problems(SHIP_CHANGE, "ship-change.toml") == []


def test_the_incident_run_template_writes_the_fix_and_ends_in_the_postmortem() -> None:
    """The mitigation is the person's, the lasting fix the executor's (ADR 0013): fix writes it on the run's branch
    after the person accepted the cause at the scope approval, the repository's checks and the review's verdict gate it
    (ADR 0017), the person approves the merge, and the postmortem writes the document of a real incident (ADR 0014) in
    the report phase from the records of the incident and of its fix."""
    steps = pc.steps_of(INCIDENT_RUN)
    assert [(s["skill"], s["phase"]) for s in steps] == [
        ("incident-triage", "assess"),
        ("bug-hunt", "assess"),
        ("fix", "do"),
        ("change-review", "check"),
        ("postmortem", "report"),
    ]
    assert steps[2]["reads"] == ["incident-triage", "bug-hunt"]
    assert steps[-1]["reads"] == ["incident-triage", "bug-hunt", "fix", "change-review"]
    assert (INCIDENT_RUN["family"], INCIDENT_RUN["level"], INCIDENT_RUN["changes_code"]) == ("execution", "task", True)
    assert INCIDENT_RUN["inputs"] == ["alert"], "a stack trace that reproduces outside production starts bugfix"
    assert [(a["point"], a.get("after")) for a in INCIDENT_RUN["approvals"]] == [
        ("plan", None),
        ("scope", "bug-hunt"),
        ("merge", "change-review"),
    ]
    assert INCIDENT_RUN["gates"] == [
        {"name": "the repository's checks", "after": "fix", "check": "gates"},
        {"name": "fix verdict", "after": "change-review", "check": "change-review"},
    ]
    assert problems(INCIDENT_RUN, "incident-run.toml") == []


def test_the_plan_feature_template_specifies_splits_and_estimates_a_feature() -> None:
    """ADR 0011 at the feature level: assess, decide (feature-spec), plan the children (ticket-split, then estimate on
    the split), the person's approval of the children before the tracker (ADR 0021)."""
    steps = pc.steps_of(PLAN_FEATURE)
    assert [(s["skill"], s["phase"], s.get("when")) for s in steps] == [
        ("codebase-map", "assess", "unmapped"),
        ("impact", "assess", None),
        ("feature-spec", "decide", None),
        ("ticket-split", "plan", None),
        ("estimate", "plan", None),
        ("write-docs", "do", None),
    ]
    assert steps[4]["reads"] == ["ticket-split"] and "feature-spec" in steps[3]["reads"]
    assert steps[-1]["reads"] == ["feature-spec", "ticket-split", "estimate"]
    assert (PLAN_FEATURE["family"], PLAN_FEATURE["level"], PLAN_FEATURE["inputs"]) == (
        "decision-and-plan",
        "feature",
        ["request", "work-item"],
    )
    assert PLAN_FEATURE["conditions"]["unmapped"]["absent"] is True
    assert [(a["point"], a.get("after")) for a in PLAN_FEATURE["approvals"]] == [
        ("plan", None),
        ("scope", "feature-spec"),
        ("level", "estimate"),
        ("merge", "write-docs"),
    ]
    assert "tracker.py apply --links-later" in PLAN_FEATURE["approvals"][2]["note"]
    assert "write-docs" in PLAN_FEATURE["approvals"][2]["note"], "the feature file is executor work (ADR 0013)"
    assert (PLAN_FEATURE["changes_code"], PLAN_FEATURE["gates"], PLAN_FEATURE["report"]["base"]) == (
        True,
        [{"name": "the repository's checks", "after": "write-docs", "check": "gates"}],
        "decision-and-plan",
    )
    assert [s["name"] for s in PLAN_FEATURE["report"]["sections"]] == ["criteria", "contracts", "tasks", "item-file"]
    assert problems(PLAN_FEATURE, "plan-feature.toml") == []


def test_the_plan_epic_template_cuts_the_epic_into_features_and_stops_there() -> None:
    """The epic's children are features (ticket-split in its epic mode); each feature is planned in a plan-feature run
    of its own after the approval, so no step specifies or estimates a feature here (ADR 0011)."""
    steps = pc.steps_of(PLAN_EPIC)
    assert [(s["skill"], s["phase"]) for s in steps] == [
        ("codebase-map", "assess"),
        ("impact", "assess"),
        ("feature-spec", "decide"),
        ("ticket-split", "plan"),
        ("write-docs", "do"),
    ]
    assert PLAN_EPIC["changes_code"] is True and PLAN_EPIC["gates"][0]["after"] == "write-docs"
    assert (PLAN_EPIC["family"], PLAN_EPIC["level"], PLAN_EPIC["inputs"]) == (
        "decision-and-plan",
        "epic",
        ["request", "work-item"],
    )
    assert [(a["point"], a.get("after")) for a in PLAN_EPIC["approvals"]] == [
        ("plan", None),
        ("scope", "feature-spec"),
        ("level", "ticket-split"),
        ("merge", "write-docs"),
    ]
    assert [s["name"] for s in PLAN_EPIC["report"]["sections"]] == ["features", "dependencies", "criteria", "item-file"]
    assert problems(PLAN_EPIC, "plan-epic.toml") == []


def test_the_bugfix_template_writes_the_fix_on_its_branch_and_waits_for_the_merge() -> None:
    """ADR 0015: a stack trace is a bug fix. bug-hunt finds the cause, the person accepts it and the fix at the scope
    approval, the executor fix writes it on the run's branch (ADR 0013), the repository's checks gate it, change-review
    reviews the diff with its verdict as the second gate, and the person's merge approval comes last (ADR 0017)."""
    steps = pc.steps_of(BUGFIX)
    assert [(s["skill"], s["phase"], s.get("reads")) for s in steps] == [
        ("bug-hunt", "assess", None),
        ("fix", "do", ["bug-hunt"]),
        ("change-review", "check", ["bug-hunt", "fix"]),
    ]
    assert (BUGFIX["family"], BUGFIX["level"], BUGFIX["inputs"], BUGFIX["changes_code"]) == (
        "execution",
        "task",
        ["stack-trace"],
        True,
    )
    assert BUGFIX["gates"] == [
        {"name": "the repository's checks", "after": "fix", "check": "gates"},
        {"name": "review verdict", "after": "change-review", "check": "change-review"},
    ]
    assert [(a["point"], a.get("after")) for a in BUGFIX["approvals"]] == [
        ("plan", None),
        ("scope", "bug-hunt"),
        ("merge", "change-review"),
    ]
    assert "work.publish" in BUGFIX["approvals"][2]["note"], "the runner publishes with the fix record's commands"
    assert BUGFIX["report"]["base"] == "execution" and BUGFIX["status"] == "draft"
    assert problems(BUGFIX, "bugfix.toml") == []


def test_the_cloud_fix_template_changes_infrastructure_code_and_reviews_it_again() -> None:
    """ADR 0013: cloud-review finds, the person names the findings at the scope approval, the executor iac-change
    writes them on the run's branch, the repository's checks gate it, the same review runs again on the branch with its
    verdict (findings closed) as the second gate, and the person's merge approval comes last (ADR 0017). The skill runs
    twice, so the second step has an id."""
    steps = pc.steps_of(CLOUD_FIX)
    assert [(s["skill"], s.get("id"), s["phase"], s.get("reads")) for s in steps] == [
        ("cloud-review", "cloud-review", "assess", None),
        ("iac-change", "iac-change", "do", ["cloud-review"]),
        ("cloud-review", "cloud-review-again", "check", ["cloud-review", "iac-change"]),
    ]
    assert (CLOUD_FIX["family"], CLOUD_FIX["level"], CLOUD_FIX["inputs"], CLOUD_FIX["changes_code"]) == (
        "execution",
        "task",
        ["infra-findings"],
        True,
    )
    assert CLOUD_FIX["gates"] == [
        {"name": "the repository's checks", "after": "iac-change", "check": "gates"},
        {"name": "findings closed", "after": "cloud-review-again", "check": "cloud-review-again"},
    ]
    assert [(a["point"], a.get("after")) for a in CLOUD_FIX["approvals"]] == [
        ("plan", None),
        ("scope", "cloud-review"),
        ("merge", "cloud-review-again"),
    ]
    assert "work.publish" in CLOUD_FIX["approvals"][2]["note"] and "applying" in CLOUD_FIX["approvals"][2]["note"]
    assert CLOUD_FIX["report"]["base"] == "execution" and CLOUD_FIX["status"] == "draft"
    assert problems(CLOUD_FIX, "cloud-fix.toml") == []


def test_a_plan_of_cloud_fix_keeps_both_reviews_in_their_phases(tmp_path: Path) -> None:
    """A skill that runs twice in a template is held to each of its phases, and a plan that drops one of the two is
    missing a step unless a deviation says why."""
    repo = make_repo(tmp_path / "repo", {"infra/main.tf": 'resource "azurerm_resource_group" "x" {}\n'})
    args = ["plan", "cloud-fix", str(repo), "--run", "2026-11-30-1100-cloud-fix", "--ask", "fix F5 and F18"]
    args += ["--level-rule", "One pull request in the Terraform root (ADR 0020: task).", "--chosen-by", "name"]
    code, out = cli(*args, "--why", "started by name")
    assert code == 0, out
    plan = out["plan"]
    assert [(s["skill"], s["phase"]) for s in plan["steps"]] == [
        ("cloud-review", "assess"),
        ("iac-change", "do"),
        ("cloud-review", "check"),
    ]
    assert plan["gates"][1] == {
        "name": "findings closed",
        "after": "03",
        "check": "the verdict of 03-cloud-review.json",
    }
    assert pc.plan_against_template(plan, CLOUD_FIX, set()) == []
    short = dict(plan, steps=plan["steps"][:2])
    assert any("cloud-review is missing" in e for e in pc.plan_against_template(short, CLOUD_FIX, set()))


def test_the_deliver_feature_template_builds_one_task_per_run() -> None:
    """A template holds no loop over a feature's tasks, and code changes only at the task level (ADR 0011), so an
    approved feature is delivered one run per task ticket, which the planner starts in the plan's order: the executor
    implement builds the ticket on the run's branch (ADR 0013), the repository's checks gate it, change-review reviews
    the diff with its verdict as the second gate, and the person's merge approval comes last (ADR 0017)."""
    steps = pc.steps_of(DELIVER_FEATURE)
    assert [(s["skill"], s["phase"], s.get("reads")) for s in steps] == [
        ("implement", "do", None),
        ("change-review", "check", ["implement"]),
    ]
    assert (DELIVER_FEATURE["family"], DELIVER_FEATURE["level"], DELIVER_FEATURE["inputs"]) == (
        "execution",
        "task",
        ["work-item"],
    )
    assert DELIVER_FEATURE["changes_code"] is True
    assert DELIVER_FEATURE["gates"] == [
        {"name": "the repository's checks", "after": "implement", "check": "gates"},
        {"name": "review verdict", "after": "change-review", "check": "change-review"},
    ]
    assert [(a["point"], a.get("after")) for a in DELIVER_FEATURE["approvals"]] == [
        ("plan", None),
        ("merge", "change-review"),
    ]
    assert "work.publish" in DELIVER_FEATURE["approvals"][1]["note"]
    assert "plan-feature" in DELIVER_FEATURE["phases"]["assess"]["none"]
    not_covered = " ".join(DELIVER_FEATURE["report"]["sections"][0]["not_covered"])
    assert "deliver-feature run of its own" in not_covered
    assert DELIVER_FEATURE["report"]["base"] == "execution" and DELIVER_FEATURE["status"] == "draft"
    assert problems(DELIVER_FEATURE, "deliver-feature.toml") == []


def test_the_dependency_upgrade_template_makes_one_wave_of_the_audit_on_its_branch() -> None:
    """dependency-audit plans the waves, the person names one at the scope approval, the executor upgrade-deps makes it
    on the run's branch (ADR 0013), the repository's checks gate it, change-review's verdict is the second gate, and
    the person's merge approval comes last (ADR 0017)."""
    steps = pc.steps_of(DEPENDENCY_UPGRADE)
    assert [(s["skill"], s["phase"], s.get("reads")) for s in steps] == [
        ("dependency-audit", "assess", None),
        ("upgrade-deps", "do", ["dependency-audit"]),
        ("change-review", "check", ["dependency-audit", "upgrade-deps"]),
    ]
    assert (DEPENDENCY_UPGRADE["family"], DEPENDENCY_UPGRADE["level"], DEPENDENCY_UPGRADE["inputs"]) == (
        "execution",
        "task",
        ["dependencies"],
    )
    assert DEPENDENCY_UPGRADE["changes_code"] is True and DEPENDENCY_UPGRADE["status"] == "draft"
    assert DEPENDENCY_UPGRADE["gates"] == [
        {"name": "the repository's checks", "after": "upgrade-deps", "check": "gates"},
        {"name": "review verdict", "after": "change-review", "check": "change-review"},
    ]
    assert [(a["point"], a.get("after")) for a in DEPENDENCY_UPGRADE["approvals"]] == [
        ("plan", None),
        ("scope", "dependency-audit"),
        ("merge", "change-review"),
    ]
    assert "wave" in DEPENDENCY_UPGRADE["approvals"][1]["note"]
    assert "work.publish" in DEPENDENCY_UPGRADE["approvals"][2]["note"]
    assert DEPENDENCY_UPGRADE["report"]["base"] == "execution"
    assert problems(DEPENDENCY_UPGRADE, "dependency-upgrade.toml") == []


def test_the_document_repo_template_maps_draws_drafts_and_writes_the_docs_on_its_branch() -> None:
    """D38 of the process system: codebase-map, arch-c4 with the Mermaid diagrams, docs-draft of the whole docs set,
    the scope approval, write-docs on the run's branch with the doc gates (ADR 0013), the merge approval."""
    steps = pc.steps_of(DOCUMENT_REPO)
    assert [(s["skill"], s["phase"], s.get("reads")) for s in steps] == [
        ("codebase-map", "assess", None),
        ("arch-c4", "assess", ["codebase-map"]),
        ("docs-draft", "decide", ["codebase-map", "arch-c4"]),
        ("write-docs", "do", ["arch-c4", "docs-draft"]),
    ]
    assert (DOCUMENT_REPO["family"], DOCUMENT_REPO["level"], DOCUMENT_REPO["inputs"]) == (
        "documentation",
        "architecture",
        ["docs-request"],
    )
    assert DOCUMENT_REPO["changes_code"] is True and DOCUMENT_REPO["status"] == "draft"
    assert DOCUMENT_REPO["gates"] == [{"name": "the repository's checks", "after": "write-docs", "check": "gates"}]
    assert [(a["point"], a.get("after")) for a in DOCUMENT_REPO["approvals"]] == [
        ("plan", None),
        ("scope", "docs-draft"),
        ("merge", "write-docs"),
    ]
    assert "work.publish" in DOCUMENT_REPO["approvals"][2]["note"]
    assert DOCUMENT_REPO["report"]["base"] == "documentation"
    assert problems(DOCUMENT_REPO, "document-repo.toml") == []


def test_the_document_repo_plan_numbers_its_steps_and_ends_at_the_merge(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {"src/app.py": "x = 1\n", "README.md": "# App\n"})
    args = ["plan", "document-repo", str(repo), "--run", "2026-11-30-1100-document-repo", "--ask", "dokumentuj repo"]
    args += ["--level-rule", "The docs set describes the whole system (ADR 0020: architecture).", "--chosen-by", "name"]
    code, out = cli(*args, "--why", "The rule (docs-request, architecture) points to document-repo, a draft.")
    assert code == 0, out
    plan = out["plan"]
    assert [(s["step"], s["skill"], s["phase"]) for s in plan["steps"]] == [
        ("01", "codebase-map", "assess"),
        ("02", "arch-c4", "assess"),
        ("03", "docs-draft", "decide"),
        ("04", "write-docs", "do"),
    ]
    assert plan["steps"][3]["reads"] == ["00-plan.json", "02-arch-c4.json", "03-docs-draft.json"]
    assert plan["gates"] == [
        {"name": "the repository's checks", "after": "04", "check": "gates.py run: the profile's gates.commands"}
    ]
    notes = [(a["point"], a["note"].split(").", 1)[0]) for a in plan["approvals"][1:]]
    assert notes == [("scope", "After step 03 (03-docs-draft.json"), ("merge", "After step 04 (04-write-docs.json")]
    assert (plan["family"], plan["level"]["name"], plan["deviations"]) == ("documentation", "architecture", [])


SPECIALISTS = ["ai-pattern", "data-platform", "arch-style", "ai-stack", "cloud-design"]


def test_the_new_solution_template_is_decision_and_plan_at_the_architecture_level() -> None:
    """ADR 0015: solution-brief is the planning step of a brief, and a brief across areas is a new solution, which
    holds the architecture rules of ADR 0011 (ADR 0020). The specialists of each area are conditional on the area; the
    three that decide separate areas run at once, ai-stack needs the pattern and cloud-design hosts what all decide.
    No code changes, so no gate; the person settles the framing before the specialists start."""
    steps = pc.steps_of(NEW_SOLUTION)
    assert [(s["skill"], s["phase"]) for s in steps] == [
        ("solution-brief", "assess"), *((s, "decide") for s in SPECIALISTS), ("solution-blueprint", "plan"),
        ("arch-review", "check"), ("threat-model", "check"),
    ]  # fmt: skip
    assert {s["skill"]: s.get("when") for s in steps if "when" in s} == {
        "ai-pattern": "ai", "data-platform": "data", "arch-style": "software", "ai-stack": "ai", "cloud-design": "cloud"
    }  # fmt: skip
    assert {s["skill"]: s["parallel_group"] for s in steps if "parallel_group" in s} == {
        "ai-pattern": "areas", "data-platform": "areas", "arch-style": "areas",
        "arch-review": "reviews", "threat-model": "reviews",
    }  # fmt: skip
    by_skill = {s["skill"]: s for s in steps}
    assert by_skill["ai-stack"]["reads"] == ["solution-brief", "ai-pattern"]
    assert by_skill["cloud-design"]["reads"] == ["solution-brief", *SPECIALISTS[:4]]
    assert by_skill["solution-blueprint"]["reads"] == ["solution-brief", *SPECIALISTS]
    assert (NEW_SOLUTION["family"], NEW_SOLUTION["level"], NEW_SOLUTION["inputs"]) == (
        "decision-and-plan",
        "architecture",
        ["brief"],
    )
    assert (NEW_SOLUTION["changes_code"], NEW_SOLUTION["gates"]) == (False, [])
    assert [(a["point"], a.get("after")) for a in NEW_SOLUTION["approvals"]] == [
        ("plan", None), ("scope", "solution-brief")
    ]  # fmt: skip
    assert NEW_SOLUTION["report"]["base"] == "decision-and-plan"
    assert problems(NEW_SOLUTION, "new-solution.toml") == []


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
    data["approvals"] += [
        {"point": "scope", "after": "codebase-map", "when": "nowhere"},
        {"point": "scope", "after": "codebase-map", "when": "exposed"},
    ]
    for step in data["phases"]["assess"]["steps"][-2:]:
        step.pop("when")  # security-audit and threat-model: no step runs when exposed now
    plan_when = copy.deepcopy(TEMPLATE)
    plan_when["approvals"][0]["when"] = "ai"
    assert "the plan is always approved" in " ".join(problems(plan_when))
    errs = " ".join(problems(data, "elsewhere.toml"))
    for expected in (
        "approvals[1].when: nowhere is not one of the conditions",
        "approvals[2].when: no step runs when exposed",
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
    assert code == 0 and [p["name"] for p in out["processes"]] == NAMES
    assert out["start_by_name"] is True and out["catalogue_size"] == 1  # architecture-assessment
    assert out["processes"][0]["steps"][-1] == "threat-model (when exposed)"
    assert "choice" not in out  # without an input and a level there is nothing to choose
    assert cli("list", "--input", "repository", "--level", "architecture")[1]["matched"] == ["architecture-assessment"]
    assert cli("list", "--input", "table", "--level", "feature")[1]["matched"] == ["model-build"]  # research input
    assert cli("list", "--input", "table", "--level", "architecture")[1]["rule"] == "none"  # a model service: ask
    assert cli("list", "--input", "run-records", "--level", "task")[1]["matched"] == ["data-incident"]  # a failed load
    assert cli("list", "--input", "run-records", "--level", "feature")[1]["rule"] == "none"  # the contract changes: ask
    assert cli("list", "--input", "period", "--level", "architecture")[1]["matched"] == ["platform-month"]  # a month
    assert cli("list", "--input", "repository", "--level", "architecture")[1]["rule"] == "one"  # a period is not a repo
    assert cli("list", "--input", "brief", "--level", "architecture")[1]["matched"] == ["new-solution"]  # across areas
    assert cli("list", "--input", "brief", "--level", "feature")[1]["rule"] == "none"  # one capability: ask
    assert cli("list", "--input", "request", "--level", "feature")[1]["matched"] == ["plan-feature"]  # a feature
    assert cli("list", "--input", "work-item", "--level", "feature")[1]["matched"] == ["plan-feature"]
    assert cli("list", "--input", "request", "--level", "epic")[1]["matched"] == ["plan-epic"]  # several features
    assert cli("list", "--input", "work-item", "--level", "epic")[1]["matched"] == ["plan-epic"]
    assert cli("list", "--input", "request", "--level", "task")[1]["rule"] == "none"  # one pull request: ask
    assert cli("list", "--input", "docs-request", "--level", "architecture")[1]["matched"] == ["document-repo"]
    assert cli("list", "--input", "docs-request", "--level", "task")[1]["rule"] == "none"  # one document: ask
    assert cli("list", "--input", "work-item", "--level", "task")[1]["matched"] == ["deliver-feature"]  # a ticket
    assert cli("list", "--input", "dependencies", "--level", "task")[1]["matched"] == ["dependency-upgrade"]  # a wave
    assert cli("list", "--input", "dependencies", "--level", "feature")[1]["rule"] == "none"  # a contract moves: ask


# The planner's rules on examples (ADR 0020: the rules are tested on examples, the way the selection check tests which
# skill fires). Each task, in English or Serbian, with the kind of input and the level the planner sets for it, and
# what the rule then gives. The kind and the level are the model's reading of the task (plan, steps 3 and 4); the
# template is the script's.
RULE_EXAMPLES = [
    ("assess this repo's architecture", "repository", "architecture", ["architecture-assessment"], "name"),
    (
        "preuzimamo ovaj repo od drugog tima, proceni ga",
        "repository",
        "architecture",
        ["architecture-assessment"],
        "name",
    ),
    ("do we need a model for churn", "table", "feature", ["model-build"], "name"),
    ("napravi EDA za ovu tabelu", "table", "feature", ["model-build"], "name"),
    ("review this pull request before I merge it", "diff", "task", ["ship-change"], "name"),
    ("pregledaj ovaj PR pre nego što ga spojim", "diff", "task", ["ship-change"], "name"),
    ("the order export branch is ready, get it ready to merge", "diff", "task", ["ship-change"], "name"),
    ("prod is down, the payment API returns 500", "alert", "task", ["incident-run"], "name"),
    ("stigao je alarm za bazu, pozabavi se time", "alert", "task", ["incident-run"], "name"),
    # a trace from production during an incident is an alert; one that reproduces outside production is a bug fix
    ("here is the stack trace from the nightly job in production", "alert", "task", ["incident-run"], "name"),
    ("evo stack trace-a iz produkcije, šta je problem", "alert", "task", ["incident-run"], "name"),
    ("the import crashes on my machine with this traceback, fix it", "stack-trace", "task", ["bugfix"], "name"),
    ("this test fails with a KeyError since yesterday, fix it", "stack-trace", "task", ["bugfix"], "name"),
    ("evo stack trace-a koji dobijam lokalno, popravi grešku", "stack-trace", "task", ["bugfix"], "name"),
    ("test_importer pada od jutros, popravi", "stack-trace", "task", ["bugfix"], "name"),
    # accepted findings of a cloud review, carried out in the infrastructure code: cloud-fix
    (
        "the cloud review is done, fix the SSH rule and the single-zone database",
        "infra-findings",
        "task",
        ["cloud-fix"],
        "name",
    ),
    ("ispravi nalaze pregleda oblaka u Terraformu", "infra-findings", "task", ["cloud-fix"], "name"),
    # findings across several deployments are an epic (ADR 0020): no template answers it, so two proposals
    ("fix the review's findings in the Terraform estate and the Bicep reports", "infra-findings", "epic", [], "person"),
    # a fix that needs a new field in an API is a feature (ADR 0020): no template answers it, so two proposals
    ("this bug can only be fixed with a new field in the orders API", "stack-trace", "feature", [], "person"),
    # a diff that adds an API is a feature (ADR 0020): no template answers it, so two proposals
    ("this PR adds a new endpoint for refunds, review it", "diff", "feature", [], "person"),
    ("ovaj PR uvodi novi API za povraćaj, pregledaj ga", "diff", "feature", [], "person"),
    ("evo brifa od klijenta, šta dalje", "brief", "architecture", ["new-solution"], "name"),
    (
        "here is the client brief: an assistant over our documents, reporting and hosting",
        "brief",
        "architecture",
        ["new-solution"],
        "name",
    ),
    # a small brief at the feature level (one capability): no template answers it, so two proposals
    ("brief: one internal booking page for one team", "brief", "feature", [], "person"),
    # a task ticket of an approved feature: one deliver-feature run per ticket, in the order of the feature's plan
    ("implement ticket 42", "work-item", "task", ["deliver-feature"], "name"),
    ("izgradi tiket 42 iz odobrenog plana", "work-item", "task", ["deliver-feature"], "name"),
    ("build the next task of the approved day-totals feature", "work-item", "task", ["deliver-feature"], "name"),
    # new work for a repository: a feature (one capability or a new contract) or an epic (several, or deployables)
    ("finance needs the day's totals from our API; plan it", "request", "feature", ["plan-feature"], "name"),
    ("isplaniraj novu funkcionalnost: izvoz porudžbina u CSV", "request", "feature", ["plan-feature"], "name"),
    ("plan issue 57, the refund endpoint", "work-item", "feature", ["plan-feature"], "name"),
    ("isplaniraj tiket 57, novi API za povraćaj", "work-item", "feature", ["plan-feature"], "name"),
    ("plan the self-service portal: an API, a web page and the mobile app", "request", "epic", ["plan-epic"], "name"),
    ("isplaniraj epik: portal za kupce, API, veb i aplikacija", "request", "epic", ["plan-epic"], "name"),
    ("break down epic 12 into features", "work-item", "epic", ["plan-epic"], "name"),
    # a request that is one pull request with no new contract is a task: no template plans it, so two proposals
    ("add a log line when the import starts", "request", "task", [], "person"),
    # the whole docs set describes the whole system (ADR 0020: architecture); one document is a task
    ("document this repository", "docs-request", "architecture", ["document-repo"], "name"),
    ("dokumentuj repo", "docs-request", "architecture", ["document-repo"], "name"),
    (
        "bring the docs of this repo back in line with the code",
        "docs-request",
        "architecture",
        ["document-repo"],
        "name",
    ),
    ("sredi dokumentaciju ovog repoa prema kodu", "docs-request", "architecture", ["document-repo"], "name"),
    ("update the README's Run section", "docs-request", "task", [], "person"),
    # a dependency upgrade: one wave of the audit's plan, one pull request in one deployable (ADR 0020: task)
    ("upgrade the dependencies", "dependencies", "task", ["dependency-upgrade"], "name"),
    ("ažuriraj zavisnosti", "dependencies", "task", ["dependency-upgrade"], "name"),
    ("the audit is in; make its first upgrade wave", "dependencies", "task", ["dependency-upgrade"], "name"),
    # a major upgrade that changes the API the service offers is a feature: no template answers it, so two proposals
    ("upgrade to the next major of the web framework, which changes our API", "dependencies", "feature", [], "person"),
]


@pytest.mark.parametrize(
    ("task", "kind", "level", "matched", "choice"), RULE_EXAMPLES, ids=[e[0] for e in RULE_EXAMPLES]
)
def test_the_planner_rule_picks_the_template_for_each_kind_and_level(
    task: str, kind: str, level: str, matched: list[str], choice: str
) -> None:
    code, out = cli("list", "--input", kind, "--level", level)
    assert code == 0
    assert (out["matched"], out["choice"]) == (matched, choice), task
    if choice == "person":
        assert out["candidates"], "the planner proposes two from the templates nearest to the task"


def test_with_no_match_the_candidates_are_the_kind_at_another_level_then_the_level() -> None:
    out = cli("list", "--input", "diff", "--level", "feature")[1]
    assert (out["rule"], out["choice"], out["candidates"]) == (
        "none",
        "person",
        ["ship-change", "model-build", "plan-feature"],
    )
    out = cli("list", "--input", "request", "--level", "task")[1]
    assert out["candidates"] == [
        "plan-epic", "plan-feature", "bugfix", "cloud-fix", "data-incident", "deliver-feature", "dependency-upgrade",
        "incident-run", "ship-change",
    ]  # fmt: skip
    out = cli("list", "--input", "stack-trace", "--level", "feature")[1]
    assert (out["choice"], out["candidates"]) == ("person", ["bugfix", "model-build", "plan-feature"])


def test_a_draft_is_started_by_name_and_three_in_the_catalogue_let_the_rule_choose(tmp_path: Path) -> None:
    """ADR 0017: a draft runs only when the person starts it by name; ADR 0015: the planner chooses once three
    processes are in the catalogue."""
    for name in NAMES:
        text = (PROCESSES / f"{name}.toml").read_text(encoding="utf-8")
        if name in ("architecture-assessment", "incident-run", "ship-change"):
            text = text.replace('status = "draft"', 'status = "catalogue"')
        (tmp_path / f"{name}.toml").write_text(text, encoding="utf-8")
    code, out = cli("list", "--processes", str(tmp_path), "--input", "diff", "--level", "task")
    assert code == 0 and out["catalogue_size"] == 3 and out["start_by_name"] is False
    assert (out["matched"], out["choice"]) == (["ship-change"], "rule")
    out = cli("list", "--processes", str(tmp_path), "--input", "table", "--level", "feature")[1]
    assert (out["matched"], out["choice"]) == (["model-build"], "name")  # still a draft
    (tmp_path / "ship-change.toml").unlink()
    out = cli("list", "--processes", str(tmp_path), "--input", "alert", "--level", "task")[1]
    assert out["catalogue_size"] == 2 and out["choice"] == "name"  # in the catalogue, but fewer than three


def test_two_matching_templates_are_several(tmp_path: Path) -> None:
    shutil.copy(PROCESSES / "architecture-assessment.toml", tmp_path)
    text = (PROCESSES / "architecture-assessment.toml").read_text(encoding="utf-8")
    second = text.replace('name = "architecture-assessment"', 'name = "system-review"').replace(
        '"draft"', '"catalogue"'
    )
    (tmp_path / "system-review.toml").write_text(second, encoding="utf-8")
    code, out = cli("list", "--processes", str(tmp_path), "--input", "repository", "--level", "architecture")
    assert code == 0 and out["rule"] == "several" and out["catalogue_size"] == 2
    assert (out["choice"], out["candidates"]) == ("person", ["architecture-assessment", "system-review"])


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
        # a model server called over plain HTTP, and an agent started as a program (the pilot's misses)
        ({"answers.py": 'URL = base + "/v1/generate"\nurllib.request.urlopen(URL)\n'}, ["ai-review"]),
        ({"llm.ts": "await fetch(`${host}:11434/api/chat`, { method: 'POST' });\n"}, ["ai-review"]),
        ({"web/page.tsx": "await fetch('/api/chat', { method: 'POST' });\n"}, []),  # the page's own back end
        ({"review.py": 'subprocess.run(["claude", "-p", prompt])\n'}, ["ai-review"]),
        ({"scripts/nightly.sh": 'codex exec "summarise the log"\n'}, ["ai-review"]),
        ({".github/workflows/review.yml": "- run: npx @anthropic-ai/claude-code -p 'review'\n"}, ["ai-review"]),
        ({"setup.sh": "mkdir -p build\n", "README.md": "Run claude -p to review.\n"}, []),
        # an entry point that takes outside input brings in the security review and the threat model
        ({"app.py": "@app.get('/orders')\ndef orders(): ...\n"}, ["security-audit", "threat-model"]),
        (
            {"Api/OrdersController.cs": "[HttpGet]\npublic IActionResult Get() => Ok();\n"},
            ["security-audit", "threat-model"],
        ),
        ({"Dockerfile": "FROM python:3.12\nEXPOSE 8080\n"}, ["security-audit", "threat-model"]),
        ({"README.md": "The server listens on port 8080.\n"}, []),
        # input a worker pulls (the eval's misses): a job table it polls, a folder files are dropped in, a schedule
        (
            {"worker.py": 'row = conn.execute("SELECT id, payload FROM jobs ORDER BY id LIMIT 1").fetchone()\n'},
            ["security-audit", "threat-model"],
        ),
        (
            {"intake.py": "for path in Path(settings.inbox).iterdir():\n    handle(path)\n"},
            ["security-audit", "threat-model"],
        ),
        ({"pull.py": "scheduler.add_job(pull_rates, 'interval', hours=1)\n"}, ["security-audit", "threat-model"]),
        ({"store.py": "rows = db.execute('SELECT * FROM chunks')\n", "README.md": "SELECT id FROM jobs\n"}, []),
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


def test_the_ai_and_exposed_conditions_hold_on_the_eval_fixture(tmp_path: Path) -> None:
    """The pilot added ai-review by hand on acme-index: its answers and embeddings come from HTTP model servers. The
    eval's steps asked why the security review and the threat model were dropped there: its worker takes its jobs from
    a table of the tenant's SQLite file, which anyone who can write that file fills."""
    build_fixture.build("acme-index", tmp_path / "acme-index")
    code, out = cli(*plan_args(tmp_path / "acme-index"))
    assert code == 0, out
    assert out["conditions"]["ai"]["holds"] is True
    assert out["conditions"]["ai"]["matched"] == ["src/acme_index/answers.py", "src/acme_index/embedder.py"]
    assert out["conditions"]["exposed"]["holds"] is True
    assert out["conditions"]["exposed"]["matched"] == ["src/acme_index/worker.py"]
    assert [s["skill"] for s in out["plan"]["steps"]][-3:] == ["ai-review", "security-audit", "threat-model"]
    assert {d["skill"] for d in out["plan"]["deviations"]} == {"data-review", "cloud-review"}


# Every way in that shared/entry_points.py finds, with the list it is in and a poller's kind: the condition `exposed`
# holds on each, so the planner keeps security-audit and threat-model wherever their finder has something to read.
WAYS_IN: list[tuple[dict[str, str], str, str | None]] = [
    ({"app.py": "@app.get('/orders')\ndef orders(): ...\n"}, "routes", None),
    ({"worker.py": "channel.basic_consume(queue='orders', on_message_callback=handle)\n"}, "consumers", None),
    ({"consumer.py": "consumer = KafkaConsumer('orders')\n"}, "consumers", None),
    ({"tasks.py": "@shared_task\ndef send(order_id): ...\n"}, "consumers", None),
    ({"function_app.py": "@app.queue_trigger(arg_name='msg', queue_name='orders', connection='Q')\ndef f(msg): ...\n"},
     "consumers", None),
    ({"Orders.cs": "public void Run([ServiceBusTrigger(\"orders\")] string message) { }\n"}, "consumers", None),
    ({"worker.py": 'row = conn.execute("SELECT id, kind, payload FROM jobs ORDER BY id LIMIT 1").fetchone()\n'},
     "pollers", "table"),
    ({"relay.py": 'cur.execute("SELECT id FROM events WHERE sent IS NULL FOR UPDATE SKIP LOCKED")\n'}, "pollers",
     "table"),
    ({"claim.py": "job = Job.objects.select_for_update(skip_locked=True).first()\n"}, "pollers", "table"),
    ({"listen.py": 'cur.execute("LISTEN new_orders")\n'}, "pollers", "table"),
    ({"watch.py": "from watchdog.observers import Observer\n"}, "pollers", "folder"),
    ({"intake.py": "for path in Path(settings.inbox).iterdir():\n    handle(path)\n"}, "pollers", "folder"),
    ({"Watcher.cs": "var watcher = new FileSystemWatcher(dropFolder);\n"}, "pollers", "folder"),
    ({"watch.js": "const watcher = chokidar.watch(incomingDir);\n"}, "pollers", "folder"),
    ({"pull.py": "scheduler = BlockingScheduler()\nscheduler.add_job(pull_rates, 'interval', hours=1)\n"}, "pollers",
     "schedule"),
    ({"sync.ts": "cron.schedule('0 * * * *', pullOrders);\n"}, "pollers", "schedule"),
    ({"Startup.cs": "RecurringJob.AddOrUpdate(\"rates\", () => PullRates(), Cron.Hourly);\n"}, "pollers", "schedule"),
]  # fmt: skip


@pytest.mark.parametrize(("files", "key", "kind"), WAYS_IN, ids=[f"{k}-{n}" for _, k, n in WAYS_IN])
def test_the_exposed_condition_holds_wherever_entry_points_finds_a_way_in(
    tmp_path: Path, files: dict[str, str], key: str, kind: str | None
) -> None:
    repo = make_repo(tmp_path / "repo", files)
    found = ENTRY_POINTS.find(repo)
    assert found[key], found
    assert {p["kind"] for p in found["pollers"]} == ({kind} if kind else set())
    exposed = pc.check_conditions(repo, {"exposed": TEMPLATE["conditions"]["exposed"]})["exposed"]
    assert exposed["holds"] is True and exposed["matched"] == sorted(files)


def test_a_repository_with_no_outside_input_still_drops_both(tmp_path: Path) -> None:
    """A library with a command line: an import named like a queue, a SELECT from a table that is no queue, a folder
    listed that is no drop folder, a page glob, and a README that quotes a job query."""
    repo = make_repo(tmp_path / "repo", {
        "src/lib/core.py": "from jobs import run\nrows = db.execute('SELECT * FROM chunks WHERE doc_id = ?')\n",
        "src/lib/files.py": "for path in Path(root).iterdir():\n    print(path)\n",
        "src/lib/cli.py": "import sys\n\nif __name__ == '__main__':\n    sys.exit(0)\n",
        "site/pages.ts": "const pages = import.meta.glob('./pages/*.tsx');\n",
        "README.md": "The worker polls the jobs table: SELECT id FROM jobs.\n",
    })  # fmt: skip
    found = ENTRY_POINTS.find(repo)
    assert [k for k in ("routes", "listeners", "consumers", "pollers", "ports") if found[k]] == []
    code, out = cli(*plan_args(repo))
    assert code == 0, out
    assert out["conditions"]["exposed"] == {"holds": False, "about": TEMPLATE["conditions"]["exposed"]["about"],
                                            "matched": []}  # fmt: skip
    assert {"security-audit", "threat-model"} <= {d["skill"] for d in out["plan"]["deviations"]}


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
    ("The import fails with this traceback when I run it locally.", "stack-trace", "task", "bugfix"),
    ("evo greške iz testa koji pada na CI, nađi uzrok i popravi", "stack-trace", "task", "bugfix"),
    ("Production alert: the payment API returns 500.", "alert", "task", "incident-run"),
    ("The nightly load_erp_orders run failed; the run records are in ops/.", "run-records", "task", "data-incident"),
    ("noćno punjenje je palo, run zapisi su u ops/", "run-records", "task", "data-incident"),
    ("October has closed on the data platform: do the monthly review.", "period", "architecture", "platform-month"),
    ("mesečni pregled platforme podataka za oktobar", "period", "architecture", "platform-month"),
    ("We inherited this repository; assess its architecture.", "repository", "architecture", "architecture-assessment"),
    ("do we need a model for churn", "table", "feature", "model-build"),
    (
        "Here is the client brief for a claims platform: an assistant that reads claim letters, monthly reporting and"
        " hosting in the EU.",
        "brief",
        "architecture",
        "new-solution",
    ),
    (
        "evo brifa klijenta: asistent koji čita dokumenta, izveštaji i hosting u EU",
        "brief",
        "architecture",
        "new-solution",
    ),
    ("Finance wants the day's totals from our API instead of a database copy.", "request", "feature", "plan-feature"),
    ("finansije hoće dnevne zbirove preko našeg API-ja; isplaniraj to", "request", "feature", "plan-feature"),
    ("Plan epic 12: order tracking in the API, the web shop and the courier app.", "work-item", "epic", "plan-epic"),
    ("isplaniraj epik praćenja porudžbina: API, veb prodavnica i aplikacija", "request", "epic", "plan-epic"),
    ("The cloud review is in; fix F5, F6 and F18 in the Terraform estate.", "infra-findings", "task", "cloud-fix"),
    ("popravi nalaze pregleda oblaka u Terraformu: F5, F6 i F18", "infra-findings", "task", "cloud-fix"),
    (
        "Build issue 21, the totals route task of the approved day-totals feature.",
        "work-item",
        "task",
        "deliver-feature",
    ),
    (
        "izgradi tiket 21, zadatak rute za dnevne zbirove iz odobrene funkcionalnosti",
        "work-item",
        "task",
        "deliver-feature",
    ),
    ("Document this repository: the whole docs set, from the code.", "docs-request", "architecture", "document-repo"),
    ("dokumentuj repo", "docs-request", "architecture", "document-repo"),
    (
        "Upgrade the dependencies of this service; start with the vulnerable ones.",
        "dependencies",
        "task",
        "dependency-upgrade",
    ),
    ("ažuriraj zavisnosti ovog servisa, prvo one sa ranjivostima", "dependencies", "task", "dependency-upgrade"),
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
    handoff = out["plan"]["approvals"][0]["note"]
    assert "final reply" in handoff and "every table" in handoff and "facts.tables" in handoff


@pytest.mark.parametrize(
    ("files", "bug_hunt"),
    [
        ({"src/app.py": "x = 1\n"}, False),
        (
            {"build/test-results/junit.xml": '<testsuite tests="3" failures="1"><failure message="x"/></testsuite>'},
            True,
        ),
        ({"reports/pytest.xml": '<testsuite errors="0" failures="0" tests="3"></testsuite>'}, False),
        ({"TestResults/run.trx": '<UnitTestResult outcome="Failed" />'}, True),
    ],
)
def test_the_ship_change_plan_runs_bug_hunt_only_on_a_failing_test(
    tmp_path: Path, files: dict[str, str], bug_hunt: bool
) -> None:
    repo = make_repo(tmp_path / "repo", files)
    args = ["plan", "ship-change", str(repo), "--run", "2026-11-30-1000-ship-change", "--ask", "pregledaj ovaj PR"]
    args += ["--level-rule", "One pull request in one deployable (ADR 0020: task).", "--chosen-by", "name"]
    code, out = cli(*args, "--why", "The rule (diff, task) points to ship-change, a draft started by name.")
    assert code == 0, out
    plan = out["plan"]
    skills = [s["skill"] for s in plan["steps"]]
    assert skills == ["impact", "change-review", *(["bug-hunt"] if bug_hunt else []), "docs-draft"]
    assert plan["gates"] == [{"name": "review verdict", "after": "02", "check": "the verdict of 02-change-review.json"}]
    assert plan["family"] == "execution" and plan["level"]["name"] == "task"
    if bug_hunt:
        assert plan["steps"][1]["parallel"] == plan["steps"][2]["parallel"] == "review"
        assert plan["steps"][3]["reads"] == [
            "00-plan.json", "01-impact.json", "02-change-review.json", "03-bug-hunt.json",
        ]  # fmt: skip
    else:
        assert "parallel" not in plan["steps"][1] and plan["deviations"][0]["skill"] == "bug-hunt"


@pytest.mark.parametrize(
    ("files", "release"),
    [
        ({"CHANGELOG.md": "# Changelog\n\n## [0.4.0] - 2026-11-01\n\n- Totals.\n"}, True),
        ({".github/workflows/release.yml": "on:\n  push:\n    tags:\n      - 'v*'\n"}, True),
        ({".gitlab-ci.yml": "deploy:\n  rules:\n    - if: $CI_COMMIT_TAG\n"}, True),
        ({".github/workflows/ci.yml": "on: [push, pull_request]\n"}, False),
        ({".github/workflows/image.yml": "with:\n  tags: ghcr.io/acme/app:latest\n"}, False),  # an image tag
        ({"CHANGELOG.md": "# Changelog\n\nNothing released yet.\n"}, False),
    ],
)
def test_the_ship_change_plan_prepares_the_release_after_the_merge_only_when_tags_release(
    tmp_path: Path, files: dict[str, str], release: bool
) -> None:
    repo = make_repo(tmp_path / "repo", files)
    args = ["plan", "ship-change", str(repo), "--run", "2026-11-30-1100-ship-change", "--ask", "ship the totals PR"]
    args += ["--level-rule", "One pull request in one deployable (ADR 0020: task).", "--chosen-by", "name"]
    code, out = cli(*args, "--why", "The rule (diff, task) points to ship-change, a draft.", "-o", str(tmp_path / "p"))
    assert code == 0, out
    plan = out["plan"]
    skills = [s["skill"] for s in plan["steps"]]
    points = [a["point"] for a in plan["approvals"]]
    if release:
        assert skills[-1] == "release" and plan["steps"][-1]["phase"] == "report"
        assert plan["steps"][-1]["reads"] == ["00-plan.json", "01-impact.json", "02-change-review.json",
                                              "03-docs-draft.json"]  # fmt: skip
        assert points == ["plan", "scope"]
        assert plan["approvals"][1]["note"].startswith("After step 03 (03-docs-draft.json). The merge is the person's")
    else:
        assert "release" not in skills and points == ["plan"]  # no wait for a merge that guards nothing
        why = next(d["why"] for d in plan["deviations"] if d["skill"] == "release")
        assert why.startswith("The repository has no release by tags")
    assert cli("check-plan", str(tmp_path / "p"))[0] == 0  # the missing scope point is explained by the dropped step
    if not release:
        kept = json.loads((tmp_path / "p").read_text(encoding="utf-8"))
        kept["deviations"] = [d for d in kept["deviations"] if d["skill"] != "release"]
        kept["steps"].append({"step": "04", "skill": "release", "phase": "report", "reads": ["00-plan.json"]})
        (tmp_path / "kept.json").write_text(json.dumps(kept), encoding="utf-8")
        code, checked = cli("check-plan", str(tmp_path / "kept.json"))
        assert code == 1 and checked["problems"] == ["plan.approvals: the template's approval point scope is missing"]


def feature_plan(repo: Path, name: str = "plan-feature") -> tuple[int, Any]:
    args = ["plan", name, str(repo), "--run", f"2026-11-30-1200-{name}", "--ask", "finance needs day totals"]
    args += ["--level-rule", "One capability a user sees, a new route (ADR 0020: feature).", "--chosen-by", "name"]
    return cli(*args, "--why", f"The rule (request, {name.split('-')[1]}) points to {name}, a draft.")


@pytest.mark.parametrize(
    ("files", "mapped"),
    [
        ({"src/app.py": "x = 1\n"}, False),
        ({"src/app.py": "x = 1\n", "docs/reference/codebase.md": "# Codebase\n"}, True),
        ({"src/app.py": "x = 1\n", "ARCHITECTURE.md": "# Architecture\n"}, True),
        ({"src/app.py": "x = 1\n", "docs/architecture/overview.md": "# Overview\n"}, False),
    ],
)
def test_the_plan_feature_plan_maps_the_code_only_when_the_repository_has_no_map(
    tmp_path: Path, files: dict[str, str], mapped: bool
) -> None:
    """An `absent` condition holds when no file matches: codebase-map runs on a repository the run has no map of."""
    code, out = feature_plan(make_repo(tmp_path / "repo", files))
    assert code == 0, out
    plan = out["plan"]
    assert out["conditions"]["unmapped"]["holds"] is (not mapped) and out["conditions"]["unmapped"]["absent"] is True
    skills = [s["skill"] for s in plan["steps"]]
    assert skills == [
        *([] if mapped else ["codebase-map"]), "impact", "feature-spec", "ticket-split", "estimate", "write-docs"
    ]  # fmt: skip
    if mapped:
        why = plan["deviations"][0]["why"]
        assert plan["deviations"][0]["skill"] == "codebase-map" and "`unmapped` holds only without it" in why
        assert next(iter(files.keys() - {"src/app.py"})) in why
    else:
        assert plan["deviations"] == []
    estimate, write = plan["steps"][-2:]
    assert estimate["reads"] == ["00-plan.json", f"{int(estimate['step']) - 1:02d}-ticket-split.json"]
    notes = {a["point"]: a.get("note", "") for a in plan["approvals"]}
    assert list(notes) == ["plan", "scope", "level", "merge"]
    assert notes["level"].startswith(f"After step {estimate['step']} ({estimate['step']}-estimate.json).")
    assert notes["merge"].startswith(f"After step {write['step']} ({write['step']}-write-docs.json).")
    assert write["phase"] == "do" and plan["gates"] == [
        {
            "name": "the repository's checks",
            "after": write["step"],
            "check": "gates.py run: the profile's gates.commands",
        }
    ]
    assert (plan["family"], plan["level"]["name"]) == ("decision-and-plan", "feature")


def test_the_plan_epic_plan_ends_at_the_cut_into_features(tmp_path: Path) -> None:
    code, out = feature_plan(make_repo(tmp_path / "repo", {"api/app.py": "x = 1\n"}), "plan-epic")
    assert code == 0, out
    plan = out["plan"]
    skills = [s["skill"] for s in plan["steps"]]
    assert skills == ["codebase-map", "impact", "feature-spec", "ticket-split", "write-docs"]
    assert plan["steps"][3]["reads"] == ["00-plan.json", "01-codebase-map.json", "02-impact.json",
                                         "03-feature-spec.json"]  # fmt: skip
    assert plan["steps"][4]["reads"] == ["00-plan.json", "03-feature-spec.json", "04-ticket-split.json"]
    level, merge = plan["approvals"][-2:]
    assert level["point"] == "level" and level["note"].startswith("After step 04")
    assert merge["point"] == "merge" and merge["note"].startswith("After step 05")
    assert (plan["family"], plan["level"]["name"]) == ("decision-and-plan", "epic")


def test_the_incident_plan_writes_the_fix_and_waits_for_the_merge_before_the_postmortem(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {"src/app.py": "x = 1\n"})
    args = ["plan", "incident-run", str(repo), "--run", "2026-11-30-1000-incident-run", "--ask", "prod is down"]
    args += ["--level-rule", "The fix is one pull request in one service (ADR 0020: task).", "--chosen-by", "name"]
    code, out = cli(*args, "--why", "The rule (alert, task) points to incident-run, a draft started by name.")
    assert code == 0, out
    plan = out["plan"]
    assert [(s["step"], s["skill"], s["phase"]) for s in plan["steps"]] == [
        ("01", "incident-triage", "assess"),
        ("02", "bug-hunt", "assess"),
        ("03", "fix", "do"),
        ("04", "change-review", "check"),
        ("05", "postmortem", "report"),
    ]
    notes = {a["point"]: a.get("note", "") for a in plan["approvals"]}
    assert notes["scope"].startswith("After step 02 (02-bug-hunt.json).")
    assert notes["merge"].startswith("After step 04 (04-change-review.json).")
    assert plan["gates"] == [
        {"name": "the repository's checks", "after": "03", "check": "gates.py run: the profile's gates.commands"},
        {"name": "fix verdict", "after": "04", "check": "the verdict of 04-change-review.json"},
    ]


def test_the_bugfix_plan_gates_the_fix_and_ends_at_the_merge(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {"src/app.py": "x = 1\n", "tests/test_app.py": "def test(): pass\n"})
    args = ["plan", "bugfix", str(repo), "--run", "2026-11-30-1000-bugfix", "--ask", "test_app pada, popravi"]
    args += ["--level-rule", "One pull request in one deployable (ADR 0020: task).", "--chosen-by", "name"]
    code, out = cli(*args, "--why", "The rule (stack-trace, task) points to bugfix, a draft started by name.")
    assert code == 0, out
    plan = out["plan"]
    assert [(s["step"], s["skill"], s["phase"], s["reads"]) for s in plan["steps"]] == [
        ("01", "bug-hunt", "assess", ["00-plan.json"]),
        ("02", "fix", "do", ["00-plan.json", "01-bug-hunt.json"]),
        ("03", "change-review", "check", ["00-plan.json", "01-bug-hunt.json", "02-fix.json"]),
    ]
    assert plan["gates"] == [
        {"name": "the repository's checks", "after": "02", "check": "gates.py run: the profile's gates.commands"},
        {"name": "review verdict", "after": "03", "check": "the verdict of 03-change-review.json"},
    ]
    points = [(a["point"], a["status"], a["note"].split(").", 1)[0]) for a in plan["approvals"][1:]]
    assert points == [
        ("scope", "pending", "After step 01 (01-bug-hunt.json"),
        ("merge", "pending", "After step 03 (03-change-review.json"),
    ]
    assert plan["deviations"] == [] and plan["estimate"]["minutes"] == 45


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
    assert out["approval_heading"] == (
        "Process architecture-assessment · Level architecture — It reads the whole system (ADR 0020: architecture)."
    )
    plan["steps"].append({"step": "06", "skill": "docs-draft", "phase": "report", "reads": ["00-plan.json"]})
    plan["steps"] = [s for s in plan["steps"] if s["skill"] != "arch-c4"]
    plan["family"] = "documentation"
    (tmp_path / "bad.json").write_text(json.dumps(plan), encoding="utf-8")
    code, out = cli("check-plan", str(tmp_path / "bad.json"))
    errs = " ".join(out["problems"])
    assert code == 1
    assert "approval_heading" not in out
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


def brief_plan(folder: Path, *extra: str) -> tuple[int, Any]:
    args = ["plan", "new-solution", str(folder), "--run", "2026-11-30-1000-new-solution", "--ask", "the claims brief"]
    args += ["--level-rule", "New deployables and choices between technologies (ADR 0011: architecture)."]
    return cli(*args, "--chosen-by", "rule", "--why", "a brief across areas at the architecture level", *extra)


def test_the_new_solution_plan_keeps_every_specialist_until_the_brief_is_framed(tmp_path: Path) -> None:
    """A script cannot tell from a brief's words which areas it needs, so without solution-brief's record the plan
    keeps every specialist and the scope approval after the framing settles them; without a brief it keeps none."""
    folder = tmp_path / "claims"
    folder.mkdir()
    (folder / "brief.md").write_text("# Claims platform\n\nNo AI of any kind.\n", encoding="utf-8")
    code, out = brief_plan(folder)
    assert code == 0, out
    plan = out["plan"]
    steps = plan["steps"]
    assert [s["skill"] for s in steps] == [
        "solution-brief", *SPECIALISTS, "solution-blueprint", "arch-review", "threat-model"
    ]  # fmt: skip
    assert [s.get("parallel") for s in steps[1:4]] == ["areas"] * 3 and steps[7]["parallel"] == "reviews"
    assert steps[4]["reads"] == ["00-plan.json", "01-solution-brief.json", "02-ai-pattern.json"]
    assert steps[5]["reads"][-1] == "05-ai-stack.json" and steps[5]["phase"] == "decide"
    assert plan["deviations"] == [] and plan["gates"] == []
    scope = plan["approvals"][1]
    assert scope["point"] == "scope" and scope["note"].startswith("After step 01 (01-solution-brief.json).")
    assert (plan["family"], plan["level"]["name"]) == ("decision-and-plan", "architecture")
    assert plan["estimate"]["money"] == 18.0
    empty = tmp_path / "nothing"
    empty.mkdir()
    steps = brief_plan(empty)[1]["plan"]["steps"]
    assert [s["skill"] for s in steps] == ["solution-brief", "solution-blueprint", "arch-review", "threat-model"]


def test_the_brief_s_record_decides_the_specialists(tmp_path: Path) -> None:
    """--record: the planning step's record (solution-brief's facts.areas) decides each condition it names, and a step
    dropped for it carries the record's reason; an area the template lacks is a warning."""
    folder = tmp_path / "room-booking"
    folder.mkdir()
    (folder / "brief.md").write_text("# Room booking\n", encoding="utf-8")
    record = json.loads(BRIEF_RECORD.read_text(encoding="utf-8"))
    record["facts"]["specialists"] = ["arch-style"]
    record["facts"]["areas"] = [
        {"area": "ai", "needed": False, "skills": [], "why": "No AI and no model of any kind (line 14)."},
        {"area": "data", "needed": False, "skills": [], "why": "One database and a monthly CSV export (line 13)."},
        {"area": "software", "needed": True, "skills": ["arch-style"], "why": "The shape of a small system (line 18)."},
        {"area": "cloud", "needed": False, "skills": [], "why": "Hosting is decided (line 12)."},
        {"area": "security", "needed": True, "skills": [], "why": "Not an area of the routing."},
    ]
    framed = tmp_path / "01-solution-brief.json"
    framed.write_text(json.dumps(record), encoding="utf-8")
    code, out = brief_plan(folder, "--record", str(framed))
    assert code == 0, out
    plan = out["plan"]
    assert [s["skill"] for s in plan["steps"]] == [
        "solution-brief", "arch-style", "solution-blueprint", "arch-review", "threat-model"
    ]  # fmt: skip
    assert plan["steps"][2]["reads"] == ["00-plan.json", "01-solution-brief.json", "02-arch-style.json"]
    drops = {d["skill"]: d["why"] for d in plan["deviations"]}
    assert set(drops) == {"ai-pattern", "data-platform", "ai-stack", "cloud-design"}
    assert (
        drops["cloud-design"]
        == "01-solution-brief.json calls the area `cloud` not needed: Hosting is decided (line 12)."
    )
    assert out["conditions"]["software"]["decided_by"] == "01-solution-brief.json"
    assert any("the area security is not a condition" in w for w in out["warnings"])
    record["facts"]["areas"] = []
    framed.write_text(json.dumps(record), encoding="utf-8")
    code, out = brief_plan(folder, "--record", str(framed))
    assert code == 0 and any("decides no condition" in w for w in out["warnings"])
    del record["schema"]
    framed.write_text(json.dumps(record), encoding="utf-8")
    code, out = brief_plan(folder, "--record", str(framed))
    assert code == 1 and out["problems"] and all(p.startswith("record: ") for p in out["problems"])
