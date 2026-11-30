"""The record schema and record_check.py: step records, plans and run.json (ADRs 0012, 0019, 0022)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from conftest import ROOT, load
from referencing import Registry, Resource

SCRIPT = ROOT / "shared" / "record_check.py"
check = load(SCRIPT)
render = load(ROOT / "shared" / "render_page.py")
sync = load(ROOT / "tools" / "sync_shared.py")

RECORD_SCHEMA = json.loads((ROOT / "shared" / "record-schema.json").read_text(encoding="utf-8"))
PAGE_SCHEMA = json.loads((ROOT / "shared" / "page-schema.json").read_text(encoding="utf-8"))
PROFILE_SCHEMA = json.loads((ROOT / "shared" / "profile-schema.json").read_text(encoding="utf-8"))
RUN = ROOT / "tests" / "data" / "runs" / "2026-11-29-1015-architecture-assessment"
EXAMPLES = {
    "run": RUN / "run.json",
    "plan": RUN / "records" / "00-plan.json",
    "record": RUN / "records" / "02-code-audit.json",
}
PAGES = sorted(ROOT.glob("plugins/*/skills/*/references/example.json"))
REGISTRY = Registry().with_resources(
    [(s["$id"], Resource.from_contents(s)) for s in (RECORD_SCHEMA, PAGE_SCHEMA, PROFILE_SCHEMA)]
)
SCHEMAS = check.Schemas(ROOT / "shared")
RENDERER = check.renderer_beside()


def example(kind: str) -> Any:
    return json.loads(EXAMPLES[kind].read_text(encoding="utf-8"))


def jsonschema_errors(data: Any, kind: str) -> list[str]:
    """What the jsonschema package says, the reference the standard-library checker is held against."""
    schema = {"$ref": f"{RECORD_SCHEMA['$id']}#/$defs/{kind}"}
    validator = jsonschema.Draft202012Validator(schema, registry=REGISTRY)
    return [e.message for e in validator.iter_errors(data)]


def problems(data: Any, kind: str, name: str | None = None) -> tuple[list[str], list[str]]:
    result: tuple[list[str], list[str]] = check.check(data, kind, name or EXAMPLES[kind].name, SCHEMAS, RENDERER)
    return result


def run(*args: str) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False, timeout=60)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout else {}


# ---------------------------------------------------------------------------- the schema itself


def test_the_schema_is_a_json_schema_whose_references_resolve() -> None:
    jsonschema.Draft202012Validator.check_schema(RECORD_SCHEMA)
    refs = re.findall(r'"\$ref": "([^"]+)"', (ROOT / "shared" / "record-schema.json").read_text(encoding="utf-8"))
    for ref in refs:
        name = ref.partition("#")[0]
        assert name in ("", "page-schema.json", "profile-schema.json"), ref
        check.Schemas(ROOT / "shared").resolve({"$ref": ref}, RECORD_SCHEMA)  # raises KeyError when it does not


def test_the_section_reuses_the_page_blocks_and_stats_and_defines_none_of_its_own() -> None:
    section = RECORD_SCHEMA["$defs"]["section"]["properties"]
    assert section["blocks"]["items"] == {"$ref": "page-schema.json#/$defs/block"}
    assert section["stats"] == {"$ref": "page-schema.json#/properties/stats"}
    assert not [name for name in RECORD_SCHEMA["$defs"] if name.startswith("block")]


@pytest.mark.parametrize("kind", sorted(EXAMPLES))
def test_every_example_passes_both_checkers(kind: str) -> None:
    data = example(kind)
    assert jsonschema_errors(data, kind) == []
    assert problems(data, kind) == ([], [])
    code, result = run(str(EXAMPLES[kind]))
    assert (code, result["ok"], result["kind"], result["kind_from"]) == (0, True, kind, "detected")


def test_the_example_in_record_format_is_a_valid_record() -> None:
    text = (ROOT / "shared" / "record-format.md").read_text(encoding="utf-8")
    first = re.search(r"```json\n(.*?)```", text, re.S)
    assert first
    assert problems(json.loads(first.group(1)), "record", "02-code-audit.json") == ([], [])


@pytest.mark.parametrize("page", PAGES, ids=[p.parts[-3] for p in PAGES])
def test_the_checker_agrees_with_render_page_on_every_page(page: Path) -> None:
    """record_check carries the validator of render_page.py with references across files; both must agree."""
    data = json.loads(page.read_text(encoding="utf-8"))
    data["sections"][0]["blocks"].append({"type": "findings", "items": [{"sevrity": "high", "title": "x"}]})
    data["stats"] = [{"label": "x"}]
    expected = render.schema_problems(data, PAGE_SCHEMA)
    assert expected
    assert SCHEMAS.problems(data, PAGE_SCHEMA, "page", PAGE_SCHEMA) == expected


# ---------------------------------------------------------------------------- what the schema refuses

Change = Callable[[Any], Any]
WORK = {"branch": "run/2026-11-29-1015-architecture-assessment", "commit": "9c1e2f0", "files": ["a.py"], "tests": []}
REFUSED: list[tuple[str, Change, str]] = [
    ("unknown field", lambda r: r.update(colour="red"), "record.colour: unknown field (known: cost, decisions,"),
    ("unknown nested field", lambda r: r["findings"][0].update(sevrity="high"), "record.findings[0].sevrity: unknown"),
    ("missing field", lambda r: r.pop("verdict"), "record.verdict: missing"),
    ("missing open", lambda r: r.pop("open"), "record.open: missing"),
    (
        "bad status",
        lambda r: r.update(status="finished"),
        "record.status: must be one of done, blocked, needs-approval",
    ),
    ("bad severity", lambda r: r["findings"][0].update(severity="critical"), "record.findings[0].severity: must be"),
    ("bad tag", lambda r: r["findings"][0].update(tag="likely"), "record.findings[0].tag: must be one of fact, guess"),
    ("finding without a place", lambda r: r["findings"][0].pop("where"), "record.findings[0].where: missing"),
    (
        "place without file or document",
        lambda r: r["findings"][0].update(where={"line": 3}),
        "needs one of file, document",
    ),
    (
        "line zero",
        lambda r: r["findings"][0].update(where={"file": "a.py", "line": 0}),
        "where.line: must be at least 1",
    ),
    ("step 00 is the plan's", lambda r: r.update(step="00"), "record.step: must match"),
    ("run id", lambda r: r.update(run="run-7"), "record.run: must match"),
    ("time without offset", lambda r: r.update(ended="2026-11-29T10:52:10"), "record.ended: must match"),
    ("reads a path", lambda r: r["input"]["reads"].append("records/01-codebase-map.json"), "record.input.reads[2]"),
    ("facts.open", lambda r: r["facts"].update(open=["x"]), "record.facts.open: not allowed here; open items are"),
    ("unknown block", lambda r: r["section"]["blocks"].append({"type": "essay"}), "record.section.blocks[3].type"),
    ("block field", lambda r: r["section"]["blocks"][0].update(colour="x"), "record.section.blocks[0].colour: unknown"),
    ("empty section", lambda r: r["section"].update(blocks=[]), "record.section.blocks: at least 1 item(s)"),
    ("negative cost", lambda r: r["cost"].update(tokens=-1), "record.cost.tokens: must be at least 0"),
    (
        "no schema version",
        lambda r: r.pop("schema"),
        'record.schema: missing; every record, plan and run.json names its version, "schema": "record/1"',
    ),
    (
        "unknown schema version",
        lambda r: r.update(schema="record/2"),
        "record.schema: must be one of record/1; another pack wrote this file: this checker reads record/1 (ADR 0026)",
    ),
    (
        "publish without commands",
        lambda r: r.update(work={**WORK, "publish": {"title": "fix: x", "body": "x", "commands": []}}),
        "record.work.publish.commands: at least 1 item(s)",
    ),
    (
        "rollback without a commit",
        lambda r: r.update(work={**WORK, "rolled_back": {"at": "2026-11-29T10:50:00+01:00", "why": "x"}}),
        "record.work.rolled_back.commit: missing",
    ),
]


@pytest.mark.parametrize(("change", "error"), [r[1:] for r in REFUSED], ids=[r[0] for r in REFUSED])
def test_the_schema_refuses(change: Change, error: str) -> None:
    record = example("record")
    change(record)
    errors, _ = problems(record, "record")
    assert any(error in e for e in errors), errors
    assert jsonschema_errors(record, "record"), "jsonschema accepts what record_check refuses"


def test_open_facts_keys_are_free_and_joining_keys_keep_their_page_shape() -> None:
    record = example("record")
    record["facts"]["anything_counted"] = {"by": "a script", "n": 3}
    assert problems(record, "record") == ([], [])
    record["facts"]["components"] = [{"label": "no id"}]
    assert problems(record, "record")[0] == ["record.facts.components[0].id: missing"]


# ---------------------------------------------------------------------------- what only the script sees


def test_a_record_cross_checks() -> None:
    record = example("record")
    record["ended"] = "2026-11-29T09:00:00+01:00"
    record["input"]["reads"].append("05-test-gap.json")
    record["work"] = {"branch": "main", "files": ["src/acme_index/store.py"], "tests": []}
    record["section"]["blocks"][1]["edges"].append({"from": "worker", "to": "nowhere"})
    errors, _ = problems(record, "record")
    assert errors == [
        "record.ended: before record.started",
        "record.input.reads[2]: 05-test-gap.json is not a record written before step 02",
        "record.work.branch: must be run/2026-11-29-1015-architecture-assessment, the run's branch (ADRs 0013, 0019)",
        "record.section.blocks[1].edges[3].to: unknown node id 'nowhere'",
    ]
    record = example("record")
    record["work"] = {
        "branch": f"run/{record['run']}",
        "files": [],
        "tests": [{"command": "make test", "result": "pass"}],
    }
    assert problems(record, "record") == ([], [])


@pytest.mark.parametrize("kind", sorted(EXAMPLES))
def test_every_kind_names_the_version_the_checker_writes(kind: str) -> None:
    assert check.versions(SCHEMAS) == ["record/1"] and check.schema_version(SCHEMAS) == "record/1"
    assert example(kind)["schema"] == "record/1"
    data = example(kind)
    del data["schema"]
    assert problems(data, kind)[0] == [
        f'{kind}.schema: missing; every record, plan and run.json names its version, "schema": "record/1"'
    ]
    assert jsonschema_errors(data, kind)


def test_a_change_taken_back_is_recorded_by_its_own_step_with_another_commit() -> None:
    record = example("record")
    rolled = {"at": "2026-11-29T10:50:00+01:00", "why": "The gate failed three times.", "commit": "4b2d7e1"}
    record["work"] = {**WORK, "rolled_back": rolled}
    assert problems(record, "record") == ([], [])
    record["work"]["rolled_back"] = {**rolled, "at": "2026-11-29T11:30:00+01:00", "commit": "9c1e2f0aa"}
    assert problems(record, "record")[0] == [
        "record.work.rolled_back.at: not between record.started and record.ended; the step whose change it was"
        " records it while it runs (ADR 0026)",
        "record.work.rolled_back.commit: the same as work.commit; work.commit is the change, rolled_back.commit the"
        " commit that took it back (ADR 0026)",
    ]
    del record["work"]["commit"]
    record["work"]["rolled_back"]["at"] = rolled["at"]
    assert problems(record, "record") == ([], [])  # without work.commit there is nothing to compare


PUSH = "git push -u origin run/2026-11-29-1015-architecture-assessment"
OPEN = 'gh pr create --base main --head run/2026-11-29-1015-architecture-assessment --title "fix: x" --body-file -'


def test_the_pull_request_left_for_the_runner_pushes_the_runs_branch_and_never_merges() -> None:
    """An executor writes the push and the pull request's command and runs neither (ADRs 0013, 0017): the runner
    runs them after the person's merge approval, so they name the run's branch and nothing in them merges or
    forces."""
    record = example("record")
    publish = {"title": "fix: x", "body": "## Problem\n\nx", "commands": [PUSH, OPEN]}
    record["work"] = {**WORK, "publish": publish}
    assert problems(record, "record") == ([], [])
    bad = [
        "git push -u origin main",
        "git push --force origin run/2026-11-29-1015-architecture-assessment",
        "git push origin +run/2026-11-29-1015-architecture-assessment",
        "gh pr merge run/2026-11-29-1015-architecture-assessment --squash",
        'gh pr create --title "unclosed',
    ]
    record["work"]["publish"] = {**publish, "commands": bad}
    assert problems(record, "record")[0] == [
        "record.work.publish.commands[0]: names no run/2026-11-29-1015-architecture-assessment; the runner publishes"
        " the run's branch and nothing else",
        "record.work.publish.commands[1]: merges or forces; the merge stays the person's and nothing is forced"
        " (ADR 0013)",
        "record.work.publish.commands[2]: merges or forces; the merge stays the person's and nothing is forced"
        " (ADR 0013)",
        "record.work.publish.commands[3]: merges or forces; the merge stays the person's and nothing is forced"
        " (ADR 0013)",
        "record.work.publish.commands[4]: cannot be split into words: No closing quotation",
    ]
    record["work"]["publish"] = {**publish, "commands": [OPEN]}
    assert problems(record, "record")[0] == [
        "record.work.publish.commands: no git push of run/2026-11-29-1015-architecture-assessment"
    ]
    # A title that speaks of a merge is no merge.
    title = OPEN.replace("fix: x", "fix: merge the duplicate orders +1")
    record["work"]["publish"] = {**publish, "commands": [PUSH, title]}
    assert problems(record, "record") == ([], [])


def test_a_record_is_named_for_its_step_and_skill() -> None:
    assert problems(example("record"), "record", "03-code-audit.json")[0] == [
        "record: the file name 03-code-audit.json does not match step 02 and skill code-audit"
    ]
    assert problems(example("record"), "record", "audit.json") == (
        [],
        ["record: the file is not named NN-<skill>.json, as records are in a run folder"],
    )


PLAN_PROBLEMS: list[tuple[str, Change, str]] = [
    (
        "reads a later step",
        lambda p: p["steps"][1]["reads"].append("05-test-gap.json"),
        "steps[1].reads[2]: 05-test-gap",
    ),
    (
        "reads its own parallel group",
        lambda p: p["steps"][2]["reads"].append("02-code-audit.json"),
        "plan.steps[2].reads[1]: 02-code-audit.json runs in the same parallel group 'audit'",
    ),
    ("step twice", lambda p: p["steps"][4].update(step="03"), "plan.steps[4].step: step 03 appears twice"),
    ("gate after nothing", lambda p: p["gates"][0].update(after="09"), "plan.gates[0].after: the plan has no step 09"),
    (
        "swap without replaces",
        lambda p: p["deviations"].append({"action": "swap", "skill": "arch-c4", "why": "x"}),
        "plan.deviations[2].replaces: a swap names the skill it replaces",
    ),
    (
        "done before approval",
        lambda p: p["approvals"][0].update(status="pending"),
        "plan.status: done only once the person approved the plan",
    ),
    (
        "no plan approval",
        lambda p: p["approvals"].__setitem__(0, {"point": "merge", "status": "pending"}),
        "plan.approvals: the person approves the plan",
    ),
    ("level", lambda p: p["level"].update(name="story"), "plan.level.name: must be one of architecture, epic"),
    ("chosen by", lambda p: p["template"].update(chosen_by="model"), "plan.template.chosen_by: must be one of name"),
    ("plan step", lambda p: p.update(step="01"), 'plan.step: must be "00"'),
]


@pytest.mark.parametrize(("change", "error"), [p[1:] for p in PLAN_PROBLEMS], ids=[p[0] for p in PLAN_PROBLEMS])
def test_a_plan_cross_checks(change: Change, error: str) -> None:
    plan = example("plan")
    change(plan)
    errors, _ = problems(plan, "plan")
    assert any(error in e for e in errors), errors


def test_a_plan_waiting_for_approval_is_fine() -> None:
    plan = example("plan")
    plan["approvals"][0] = {"point": "plan", "status": "pending"}
    plan["status"] = "needs-approval"
    assert problems(plan, "plan") == ([], [])


def test_the_profile_of_a_run_is_the_merged_profile_of_profile_py() -> None:
    merged = json.loads(
        subprocess.run(
            [sys.executable, str(ROOT / "shared" / "profile.py"), str(ROOT), "--profile", "default"],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        ).stdout
    )["profile"]
    data = example("run")
    assert data["profile"]["settings"] == merged
    data["profile"]["settings"]["git"]["merge"] = "fast-forward"
    data["profile"]["settings"]["git"]["target"] = ""
    errors = problems(data, "run")[0]
    assert errors == [
        "run.profile.settings.git.target: at least 1 character(s)",
        "run.profile.settings.git.merge: must be one of squash, merge, rebase",
    ]
    assert jsonschema_errors(data, "run")


def test_run_json_cross_checks() -> None:
    data = example("run")
    data["process"] = "take-over"
    data["branch"] = "feature/x"
    assert problems(data, "run")[0] == [
        "run.run: the run id ends in its process, -take-over, or in -take-over-N for the Nth run started in the same"
        " minute (ADR 0019)",
        "run.branch: must be run/2026-11-29-1015-architecture-assessment, the run's branch (ADRs 0013, 0019)",
    ]
    assert problems(example("run"), "run", "state.json")[1] == [
        "run: the file is not named run.json, as it is in a run folder"
    ]


@pytest.mark.parametrize(("suffix", "ok"), [("-2", True), ("-13", True), ("-0", False), ("-x", False)])
def test_a_second_run_in_the_same_minute_keeps_its_process_before_the_number(suffix: str, ok: bool) -> None:
    data = example("run")
    data["run"] += suffix
    assert (not problems(data, "run")[0]) is ok


# ---------------------------------------------------------------------------- the command


@pytest.mark.parametrize(
    ("data", "name", "kind"),
    [
        ({}, "run.json", "run"),
        ({"profile": {"name": "default"}}, "state.json", "run"),
        ({"template": {}}, "00-plan.json", "plan"),
        ({"skill": "code-audit"}, "02-code-audit.json", "record"),
        ([], "x.json", "record"),
    ],
)
def test_the_kind_is_detected(data: Any, name: str, kind: str) -> None:
    assert check.detect(data, name) == kind


def test_kind_detection_and_the_option_on_the_command_line(tmp_path: Path) -> None:
    folder = tmp_path / "runs" / "2026-11-29-1015-architecture-assessment"
    shutil.copytree(RUN, folder)
    code, result = run(str(folder / "records" / "00-plan.json"))
    assert (code, result["kind"], result["kind_from"]) == (0, "plan", "detected")
    code, result = run(str(folder / "records" / "00-plan.json"), "--kind", "record")
    assert (code, result["kind"], result["kind_from"], result["ok"]) == (1, "record", "option", False)
    assert "record.template: unknown field" in " ".join(result["problems"])
    renamed = folder / "state.json"
    shutil.copy(folder / "run.json", renamed)
    code, result = run(str(renamed))
    assert (code, result["kind"]) == (0, "run")
    assert result["warnings"] == ["run: the file is not named run.json, as it is in a run folder"]


def test_a_problem_exits_1_with_json_and_a_missing_file_exits_2(tmp_path: Path) -> None:
    broken = tmp_path / "02-code-audit.json"
    record = example("record")
    del record["findings"][0]["where"]
    broken.write_text(json.dumps(record), encoding="utf-8")
    code, result = run(str(broken))
    assert (code, result["ok"], result["problems"]) == (1, False, ["record.findings[0].where: missing"])
    not_json = tmp_path / "run.json"
    not_json.write_text("{", encoding="utf-8")
    code, result = run(str(not_json))
    assert (code, result["kind"]) == (1, "run")
    assert result["problems"][0].startswith("run: not JSON:")
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path / "none.json")], capture_output=True, text=True, check=False
    )
    assert proc.returncode == 2 and "record_check:" in proc.stderr


def test_in_a_skill_it_reads_its_references_and_says_when_render_page_is_absent(tmp_path: Path) -> None:
    skill = tmp_path / "skill"
    for source, target in sync.SHARED["record_check.py"].items():
        (skill / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / source, skill / target)
    assert sorted(p.relative_to(skill).as_posix() for p in skill.rglob("*.*")) == [
        "references/page-format.md",
        "references/page-schema.json",
        "references/profile-schema.json",
        "references/record-format.md",
        "references/record-schema.json",
        "scripts/record_check.py",
    ]
    proc = subprocess.run(
        [sys.executable, str(skill / "scripts" / "record_check.py"), str(EXAMPLES["record"])],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    result = json.loads(proc.stdout)
    assert (proc.returncode, result["ok"]) == (0, True)
    assert result["warnings"] == [
        "record.section: render_page.py is not beside this script; block cross-references not checked"
    ]
