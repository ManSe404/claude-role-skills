#!/usr/bin/env python3
"""Check process templates, list them, draft a run's plan from one, and check a plan against its template.

Usage:
    python3 process_check.py check [TEMPLATE.toml ...]
    python3 process_check.py list [--input KIND] [--level LEVEL]
    python3 process_check.py plan NAME REPO --run RUN_ID --ask TEXT --level-rule TEXT --chosen-by name|rule|person
                                  --why TEXT [--record RECORD.json] [--version V] [-o PLAN.json]
    python3 process_check.py check-plan PLAN.json
    Options of every command: --processes DIR (the templates), --catalogue DIR (the packs whose skills are steps).

Single source: shared/process_check.py with shared/process-schema.json, and the templates in
plugins/workflows/processes/; never edit a copy under a skill (tools/sync_shared.py).

A process is one family at one level (ADR 0011), defined by a template, <name>.toml, that the planner starts from
(ADR 0015) and the runner carries out (ADR 0022). The templates are found in --processes, else in
../references/processes/ beside this script (a skill's copy), else in plugins/workflows/processes/ of the repository.

- check: each template against process-schema.json (beside record-schema.json), then what the schema cannot say: every
  phase of the skeleton (assess, decide, plan, do, check, report) holds steps or says why it has none; every step is a
  skill of the catalogue; a step reads only earlier steps; the steps of a parallel group stand together and never read
  each other; `when` (of a step, an approval or a section) names a condition; a template that changes code has a do
  step, a gate on the profile's commands after it and the merge approval; the plan approval is there; the report's
  base is the family and its sections draw on steps of the template.
- list: every template with its family, level, status, inputs and steps. With --input and --level it applies the
  planner's rule (ADR 0020): `matched` are the templates that answer that kind of input at that level, and `rule` is
  one, none or several. `start_by_name` is true while fewer than three templates are in the catalogue (status
  catalogue), when a process is started by name (ADR 0015). `choice` says what the planner does with the match:
  `rule` (one template matches, it is in the catalogue and the catalogue holds three: the planner takes it), `name`
  (one template matches but it is a draft, or the catalogue holds fewer than three: the planner proposes it and the
  person's yes starts it by name, ADR 0017), `person` (none or several match: two proposals, the person chooses, ADR
  0020). With `person`, `candidates` are the templates to propose from: the matched ones, else those that answer the
  kind at another level, then those at the level for another kind.
- plan: the plan record (record-schema.json, $defs/plan) drafted from template NAME for the repository REPO: the
  conditions checked on its files (a condition marked `absent` holds when no file matches), a conditional step whose
  condition does not hold dropped as a deviation with the reason and a conditional approval with it, the steps
  numbered in order with the record files they read, the parallel groups, gates and approvals, and the estimate,
  under the schema version record_check.py writes to (ADR 0026). Status needs-approval. It is checked with
  record_check.py before it is printed; -o writes it to a file that does not exist yet, the only thing this
  script ever writes, so an added plan is never overwritten. --record is the record of a planning step (ADR 0015;
  solution-brief for a brief), checked with record_check.py: each item of its `facts.areas` whose `area` is a
  condition of the template decides that condition by its `needed`, its `why` the reason of a step dropped for it,
  instead of the files.
- check-plan: a plan with record_check.py, then against its template: family and level, every step a skill of the
  catalogue in a phase of the template, every template step present or dropped or swapped by a deviation, every
  added step an add or swap deviation, the template's gates and approval points present (a conditional approval may
  be missing when every step of its condition was dropped).

The catalogue is --catalogue, else the nearest folder above this script that holds skills of other packs:
plugins/*/skills/ in the repository, the packs of an installed marketplace, or the skills folder a project copied the
skills into. When none is found, the skills are not checked and a warning says so.

JSON on stdout. Exit 0 when nothing is wrong, 1 with the problems, 2 when a file cannot be read or nothing to check
is found. Standard library only; read-only except -o.
"""

from __future__ import annotations

import argparse
import datetime
import fnmatch
import importlib.util
import json
import os
import re
import sys
import tomllib
from pathlib import Path
from types import ModuleType
from typing import Any

# TOML and JSON input is untyped by nature; the schema check looks at every shape before the cross-checks read it.
Json = Any

SCHEMA_FILE = "process-schema.json"
SKELETON = ("assess", "decide", "plan", "do", "check", "report")
LEVELS = ("architecture", "epic", "feature", "task")
# The kinds of input of ADR 0020, which grow as tasks of a new kind become rules: table is research (ADR 0011),
# run-records a failed load's run records, period a period that closes on a platform (a monthly review), request new
# work for a repository in the person's words, to be specified and planned (a feature or an epic), docs-request a
# request to document a repository as a whole or bring its docs set back in line with the code, infra-findings the
# findings of a cloud review (or a cloud-design decision) to be carried out in the infrastructure code, dependencies a
# request to upgrade the repository's dependencies, or a dependency audit's upgrade plan to carry out.
INPUTS = (
    "repository",
    "diff",
    "stack-trace",
    "alert",
    "brief",
    "work-item",
    "table",
    "run-records",
    "period",
    "request",
    "docs-request",
    "infra-findings",
    "dependencies",
)
CATALOGUE_MINIMUM = 3  # ADR 0015: the planner chooses only once the catalogue holds three processes
GATE_COMMANDS = "gates"
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache", ".pytest_cache", "dist"}
MAX_FILES = 20000
MAX_READS = 5000
MAX_READ_BYTES = 1_000_000
SHOWN_MATCHES = 3
ANCESTORS = 7
HERE = Path(__file__).resolve()


class CannotRead(Exception):
    """A file or folder that cannot be read, or nothing to check: exit 2."""


def _beside(name: str) -> ModuleType:
    path = HERE.parent / name
    spec = importlib.util.spec_from_file_location(path.stem, path) if path.is_file() else None
    if spec is None or spec.loader is None:
        raise CannotRead(f"{name} is not beside {HERE.name}; it holds the schema check")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------- where things are


def processes_dir(option: Path | None) -> Path:
    candidates = [option] if option else [HERE.parent.parent / "references" / "processes"]
    if not option:
        candidates.append(HERE.parent.parent / "plugins" / "workflows" / "processes")
    for folder in candidates:
        if folder and folder.is_dir():
            return folder
    raise CannotRead("no processes folder found; pass --processes DIR")


def _skills_in(folder: Path) -> set[str]:
    """Skill names under a folder: the packs (*/skills/*), a marketplace of versions (*/*/skills/*), a skills folder."""
    found: set[str] = set()
    for pattern in ("plugins/*/skills/*/SKILL.md", "*/skills/*/SKILL.md", "*/*/skills/*/SKILL.md", "*/SKILL.md"):
        found |= {p.parent.name for p in folder.glob(pattern)}
    return found


def find_catalogue(option: Path | None) -> tuple[set[str], str | None]:
    """The skill names a step may use, and where they were found (None when not found)."""
    if option:
        if not option.is_dir():
            raise CannotRead(f"{option}: not a folder")
        return _skills_in(option), str(option)
    # In a plugin, this skill's own pack is not the catalogue; copied into a project, every skill sits in one folder.
    own_folder = HERE.parent.parent.parent
    in_plugin = HERE.parent.name == "scripts" and (own_folder.parent / ".claude-plugin" / "plugin.json").is_file()
    own = {p.parent.name for p in own_folder.glob("*/SKILL.md")} if in_plugin else set()
    home = Path.home().resolve()
    for folder in list(HERE.parents)[:ANCESTORS]:
        if folder == home or folder == folder.parent:
            break
        names = _skills_in(folder)
        if names - own:
            return names, str(folder)
    return set(), None


# ---------------------------------------------------------------------------- the template


def read_template(path: Path) -> Json:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise CannotRead(f"{path}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        return {"__error__": f"not TOML: {exc}"}


def steps_of(template: Json) -> list[dict[str, Any]]:
    """Every step in skeleton order, each with its id and phase."""
    out: list[dict[str, Any]] = []
    for phase in SKELETON:
        for step in template["phases"][phase].get("steps", []):
            out.append({**step, "id": step.get("id", step["skill"]), "phase": phase})
    return out


def template_problems(template: Json, name: str, schemas: Any, skills: set[str]) -> tuple[list[str], list[str]]:
    """(problems, warnings) of one template; name is its file name."""
    if "__error__" in template:
        return [template["__error__"]], []
    errs = schemas.problems(template, schemas.document(SCHEMA_FILE), "template", schemas.document(SCHEMA_FILE))
    if errs:
        return errs, []
    warns: list[str] = []
    if name != f"{template['name']}.toml":
        errs.append(f"template.name: {template['name']} lives in {template['name']}.toml, not {name}")
    for phase in SKELETON:
        body = template["phases"][phase]
        if ("steps" in body) == ("none" in body):
            errs.append(
                f"template.phases.{phase}: either steps or none (why the phase has no step), not both or neither"
            )
    steps = steps_of(template)
    if not steps:
        errs.append("template.phases: no phase holds a step")
    conditions = template.get("conditions", {})
    for key, condition in conditions.items():
        if "contains" in condition:
            try:
                re.compile(condition["contains"])
            except re.error as exc:
                errs.append(f"template.conditions.{key}.contains: not a regular expression: {exc}")
    seen: dict[str, int] = {}
    group_of: dict[str, str] = {}
    closed_groups: set[str] = set()
    previous_group: str | None = None
    for i, step in enumerate(steps):
        where = f"template.phases.{step['phase']}.steps[{step['skill']}]"
        if step["id"] in seen:
            errs.append(f"{where}.id: {step['id']} appears twice; give the second one its own id")
        if skills and step["skill"] not in skills:
            errs.append(f"{where}.skill: {step['skill']} is not a skill of the catalogue (plugins/*/skills/)")
        for read in step.get("reads", []):
            if read not in seen:
                errs.append(f"{where}.reads: {read} is not an earlier step of this template")
            elif group_of.get(read) and group_of.get(read) == step.get("parallel_group"):
                errs.append(f"{where}.reads: {read} runs in the same parallel group {step['parallel_group']!r}")
        group = step.get("parallel_group")
        if group and group != previous_group and group in closed_groups:
            errs.append(f"{where}.parallel_group: the steps of {group!r} stand next to each other")
        if previous_group and previous_group != group:
            closed_groups.add(previous_group)
        previous_group = group
        if group:
            group_of[step["id"]] = group
        if "when" in step and step["when"] not in conditions:
            errs.append(
                f"{where}.when: {step['when']} is not one of the conditions ({', '.join(conditions) or 'none'})"
            )
        seen[step["id"]] = i
    used = {s["when"] for s in steps if "when" in s} | {
        s["when"] for s in [*template["report"]["sections"], *template["approvals"]] if "when" in s
    }
    warns += [f"template.conditions.{key}: no step or section uses it" for key in conditions if key not in used]
    by_id = {s["id"]: s for s in steps}
    for i, gate in enumerate(template["gates"]):
        if gate["after"] not in by_id:
            errs.append(f"template.gates[{i}].after: {gate['after']} is not a step of this template")
        elif "when" in by_id[gate["after"]]:
            errs.append(f"template.gates[{i}].after: {gate['after']} runs only when {by_id[gate['after']]['when']}")
        if gate["check"] != GATE_COMMANDS and gate["check"] not in by_id:
            errs.append(f"template.gates[{i}].check: `{GATE_COMMANDS}` (the profile's commands) or a step's id")
    points = [a["point"] for a in template["approvals"]]
    if points.count("plan") != 1:
        errs.append("template.approvals: the person approves the plan once (ADR 0017); one point `plan`")
    for i, approval in enumerate(template["approvals"]):
        if "after" in approval and approval["after"] not in by_id:
            errs.append(f"template.approvals[{i}].after: {approval['after']} is not a step of this template")
        if "when" in approval and approval["when"] not in conditions:
            errs.append(f"template.approvals[{i}].when: {approval['when']} is not one of the conditions")
        elif "when" in approval and not any(s.get("when") == approval["when"] for s in steps):
            errs.append(
                f"template.approvals[{i}].when: no step runs when {approval['when']}; the wait would guard nothing"
            )
        if approval["point"] == "plan" and "when" in approval:
            errs.append(f"template.approvals[{i}].when: the plan is always approved (ADR 0017)")
    if template["changes_code"]:
        do_on = {s["id"] for s in steps if SKELETON.index(s["phase"]) >= SKELETON.index("do")}
        if "steps" not in template["phases"]["do"]:
            errs.append("template.phases.do: a template that changes code has a step that does it")
        if not any(g["check"] == GATE_COMMANDS and g["after"] in do_on for g in template["gates"]):
            errs.append(f"template.gates: a template that changes code runs `{GATE_COMMANDS}` after its do step")
        if "merge" not in points:
            errs.append("template.approvals: a template that changes code ends at the person's merge (ADR 0017)")
    elif "steps" in template["phases"]["do"]:
        warns.append("template.changes_code: false, yet the do phase holds steps; do they change nothing?")
    report = template["report"]
    if report["base"] != template["family"]:
        errs.append(f"template.report.base: the base is the family's, {template['family']} (ADR 0014)")
    names = [s["name"] for s in report["sections"]]
    for i, section in enumerate(report["sections"]):
        if names.count(section["name"]) > 1:
            errs.append(f"template.report.sections[{i}].name: {section['name']} appears twice")
        for source in section["from"]:
            if source not in by_id:
                errs.append(f"template.report.sections[{i}].from: {source} is not a step of this template")
        if "when" in section and section["when"] not in conditions:
            errs.append(f"template.report.sections[{i}].when: {section['when']} is not one of the conditions")
    return errs, warns


# ---------------------------------------------------------------------------- the repository's conditions


def repo_files(repo: Path) -> list[str]:
    """Paths relative to the repository, lower-case, without the folders no condition looks into."""
    out: list[str] = []
    for root, dirs, files in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            out.append((Path(root) / name).relative_to(repo).as_posix())
            if len(out) >= MAX_FILES:
                return out
    return out


def _matches(path: str, pattern: str) -> bool:
    path, pattern = path.lower(), pattern.lower()
    return fnmatch.fnmatchcase(path, pattern) or (pattern.startswith("**/") and fnmatch.fnmatchcase(path, pattern[3:]))


def check_conditions(repo: Path, conditions: dict[str, Json]) -> dict[str, dict[str, Any]]:
    """Whether each condition holds on the repository, with the first files that made it hold."""
    files = repo_files(repo)
    out: dict[str, dict[str, Any]] = {}
    for key, condition in conditions.items():
        hits = [f for f in files if any(_matches(f, p) for p in condition["files"])]
        if "contains" in condition:
            pattern = re.compile(condition["contains"])
            found: list[str] = []
            for rel in hits[:MAX_READS]:
                try:
                    with (repo / rel).open("rb") as handle:
                        text = handle.read(MAX_READ_BYTES).decode("utf-8", errors="replace")
                except OSError:
                    continue
                if pattern.search(text):
                    found.append(rel)
                    if len(found) >= SHOWN_MATCHES:
                        break
            hits = found
        absent = bool(condition.get("absent"))
        out[key] = {"holds": bool(hits) != absent, "about": condition["about"], "matched": hits[:SHOWN_MATCHES]}
        if absent:
            out[key]["absent"] = True
    return out


# ---------------------------------------------------------------------------- the plan


def pack_version(option: str | None, processes: Path) -> str | None:
    if option:
        return option
    roots = [processes.parent, *list(HERE.parents)[3:4]]  # the pack of the templates, or of this skill's copy
    for manifest in (root / ".claude-plugin" / "plugin.json" for root in roots):
        try:
            return str(json.loads(manifest.read_text(encoding="utf-8"))["version"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


def decide_by_record(
    held: dict[str, dict[str, Any]], record: Json, name: str
) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """The conditions a planning step's record decides (its facts.areas), and warnings for what it does not decide."""
    facts = record.get("facts") if isinstance(record.get("facts"), dict) else {}
    areas = [a for a in facts.get("areas", []) if isinstance(a, dict)] if isinstance(facts.get("areas"), list) else []
    out = dict(held)
    warns: list[str] = []
    for area in areas:
        key, needed = area.get("area"), area.get("needed")
        if not isinstance(key, str) or not isinstance(needed, bool):
            warns.append(f"record: an item of facts.areas without an `area` name and a true or false `needed`: {area}")
        elif key not in held:
            warns.append(f"record: the area {key} is not a condition of this template ({', '.join(held) or 'none'})")
        else:
            why = area.get("why") if isinstance(area.get("why"), str) else ""
            out[key] = {**held[key], "holds": needed, "matched": [], "decided_by": name, "why": why}
    if not any("decided_by" in c for c in out.values()):
        warns.append(f"record: {name} decides no condition of this template; the files decided them")
    return out, warns


def draft_plan(
    template: Json, held: dict[str, dict[str, Any]], args: argparse.Namespace, version: str, schema: str
) -> Json:
    """The plan record for this template and repository, status needs-approval."""
    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    kept, deviations = [], []
    for step in steps_of(template):
        condition = step.get("when")
        if condition and not held[condition]["holds"] and "decided_by" in held[condition]:
            said = held[condition]["why"] or "no reason given"
            why = f"{held[condition]['decided_by']} calls the area `{condition}` not needed: {said}"
            deviations.append({"action": "drop", "skill": step["skill"], "why": why})
        elif condition and not held[condition]["holds"] and held[condition].get("absent"):
            found = ", ".join(held[condition]["matched"])
            why = f"The repository has {held[condition]['about']} ({found}); `{condition}` holds only without it."
            deviations.append({"action": "drop", "skill": step["skill"], "why": why})
        elif condition and not held[condition]["holds"]:
            why = f"The repository has no {held[condition]['about']}; no file matches the condition `{condition}`."
            deviations.append({"action": "drop", "skill": step["skill"], "why": why})
        else:
            kept.append(step)
    files = {s["id"]: f"{n:02d}-{s['skill']}.json" for n, s in enumerate(kept, start=1)}
    numbers = {s["id"]: f"{n:02d}" for n, s in enumerate(kept, start=1)}
    sizes: dict[str, int] = {}
    for step in kept:
        if "parallel_group" in step:
            sizes[step["parallel_group"]] = sizes.get(step["parallel_group"], 0) + 1
    steps = []
    for step in kept:
        entry: dict[str, Any] = {"step": numbers[step["id"]], "skill": step["skill"], "phase": step["phase"]}
        entry["reads"] = ["00-plan.json", *(files[r] for r in step.get("reads", []) if r in files)]
        if sizes.get(step.get("parallel_group", ""), 0) > 1:
            entry["parallel"] = step["parallel_group"]
        steps.append(entry)
    gates = []
    for gate in template["gates"]:
        check = "gates.py run: the profile's gates.commands" if gate["check"] == GATE_COMMANDS else gate["check"]
        if gate["check"] in files:
            check = f"the verdict of {files[gate['check']]}"
        gates.append({"name": gate["name"], "after": numbers[gate["after"]], "check": check})
    approvals = []
    for approval in template["approvals"]:
        if "when" in approval and not held[approval["when"]]["holds"]:
            continue  # the wait guards a step the plan dropped, whose deviation says why
        entry = {"point": approval["point"], "status": "pending"}
        note = approval.get("note", "")
        if "after" in approval and approval["after"] in files:
            note = f"After step {numbers[approval['after']]} ({files[approval['after']]}). {note}".strip()
        if note:
            entry["note"] = note
        approvals.append(entry)
    plan: dict[str, Any] = {
        "schema": schema,
        "run": args.run,
        "step": "00",
        "skill": "plan",
        "version": version,
        "started": now,
        "ended": now,
        "input": {"ask": args.ask, "reads": []},
        "template": {"name": template["name"], "chosen_by": args.chosen_by, "why": args.why},
        "family": template["family"],
        "level": {"name": template["level"], "rule": args.level_rule},
        "steps": steps,
        "deviations": deviations,
        "gates": gates,
        "approvals": approvals,
        "open": [],
        "status": "needs-approval",
        "cost": {"tokens": 0, "money": 0, "currency": "USD", "minutes": 0},
    }
    if "estimate_per_step" in template:
        per = template["estimate_per_step"]
        plan["estimate"] = {
            "tokens": per["tokens"] * len(steps),
            "money": round(per["money"] * len(steps), 2),
            "currency": per.get("currency", "USD"),
            "minutes": round(per["minutes"] * len(steps), 1),
        }
    return plan


def plan_against_template(plan: Json, template: Json, skills: set[str]) -> list[str]:
    """What the plan breaks of its template: family, level, steps, deviations, gates, approvals."""
    errs: list[str] = []
    if plan["family"] != template["family"]:
        errs.append(f"plan.family: {plan['family']}, but the template {template['name']} is {template['family']}")
    if plan["level"]["name"] != template["level"]:
        errs.append(f"plan.level.name: {plan['level']['name']}, but {template['name']} works at {template['level']}")
    phases_of: dict[str, list[str]] = {}  # a skill may run twice, as cloud-review does in cloud-fix (by its id)
    for template_step in steps_of(template):
        phases_of.setdefault(template_step["skill"], []).append(template_step["phase"])
    named = {d["skill"]: d for d in plan["deviations"]}
    replaced = {d["replaces"] for d in plan["deviations"] if d["action"] == "swap" and "replaces" in d}
    for i, step in enumerate(plan["steps"]):
        if skills and step["skill"] not in skills:
            errs.append(f"plan.steps[{i}].skill: {step['skill']} is not a skill of the catalogue")
        if "phase" in step and step["phase"] not in SKELETON:
            errs.append(
                f"plan.steps[{i}].phase: {step['phase']} is not a phase of the skeleton ({', '.join(SKELETON)})"
            )
        elif (
            step["skill"] in phases_of
            and step.get("phase", phases_of[step["skill"]][0]) not in phases_of[step["skill"]]
        ):
            where = " and ".join(phases_of[step["skill"]])
            errs.append(f"plan.steps[{i}].phase: the template puts {step['skill']} in {where}")
        deviation = named.get(step["skill"])
        if step["skill"] not in phases_of and not (deviation and deviation["action"] in ("add", "swap")):
            errs.append(f"plan.steps[{i}].skill: {step['skill']} is not in the template; record it as an add or swap")
    planned = [s["skill"] for s in plan["steps"]]
    for skill, phases in phases_of.items():
        explained = skill in replaced or (skill in named and named[skill]["action"] == "drop")
        if planned.count(skill) < len(phases) and not explained:
            errs.append(f"plan.steps: the template's step {skill} is missing; drop or swap it with a reason")
    gate_names = {g["name"] for g in plan["gates"]}
    for gate in template["gates"]:
        if gate["name"] not in gate_names:
            errs.append(f"plan.gates: the template's gate {gate['name']!r} is missing")
    points = {a["point"] for a in plan["approvals"]}
    dropped = {d["skill"] for d in plan["deviations"] if d["action"] == "drop"}
    for approval in template["approvals"]:
        guarded = {s["skill"] for s in steps_of(template) if "when" in approval and s.get("when") == approval["when"]}
        if approval["point"] not in points and not (guarded and guarded <= dropped):
            errs.append(f"plan.approvals: the template's approval point {approval['point']} is missing")
    return errs


# ---------------------------------------------------------------------------- the commands


class Context:
    def __init__(self, args: argparse.Namespace) -> None:
        self.record_check = _beside("record_check.py")
        self.schemas = self.record_check.Schemas(self.record_check.schema_folder())
        try:
            self.schemas.document(SCHEMA_FILE)
        except FileNotFoundError as exc:
            raise CannotRead(str(exc)) from exc
        self.processes = processes_dir(args.processes)
        self.skills, self.catalogue_from = find_catalogue(args.catalogue)

    def catalogue(self) -> dict[str, Any]:
        return {"found": self.catalogue_from is not None, "from": self.catalogue_from, "skills": len(self.skills)}

    def warnings(self) -> list[str]:
        return [] if self.skills else ["catalogue: no skills of other packs found; skills not checked (--catalogue)"]

    def templates(self) -> list[Path]:
        return sorted(self.processes.glob("*.toml"))

    def template(self, name: str) -> tuple[Path, Json]:
        path = Path(name) if name.endswith(".toml") else self.processes / f"{name}.toml"
        if not path.is_file():
            known = ", ".join(p.stem for p in self.templates()) or "none"
            raise CannotRead(f"no template {name} in {self.processes} (known: {known})")
        return path, read_template(path)


def cmd_check(ctx: Context, files: list[Path]) -> dict[str, Any]:
    paths = files or ctx.templates()
    if not paths:
        raise CannotRead(f"no templates in {ctx.processes}")
    results = []
    for path in paths:
        if not path.is_file():
            raise CannotRead(f"{path}: no such file")
        problems, warnings = template_problems(read_template(path), path.name, ctx.schemas, ctx.skills)
        results.append({"file": str(path), "ok": not problems, "problems": problems, "warnings": warnings})
    ok = all(r["ok"] for r in results)
    return {"ok": ok, "catalogue": ctx.catalogue(), "warnings": ctx.warnings(), "templates": results}


def cmd_list(ctx: Context, kind: str | None, level: str | None) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for path in ctx.templates():
        template = read_template(path)
        problems, _ = template_problems(template, path.name, ctx.schemas, ctx.skills)
        if problems:
            entries.append({"file": str(path), "ok": False, "problems": problems})
            continue
        steps = [s["skill"] + (f" (when {s['when']})" if "when" in s else "") for s in steps_of(template)]
        keys = ("name", "family", "level", "status", "summary", "inputs", "changes_code")
        entries.append({"file": str(path), "ok": True, **{k: template[k] for k in keys}, "steps": steps})
    good = [e for e in entries if e["ok"]]
    in_catalogue = sum(1 for e in good if e["status"] == "catalogue")
    out: dict[str, Any] = {"processes": entries, "catalogue_size": in_catalogue}
    out["start_by_name"] = in_catalogue < CATALOGUE_MINIMUM
    if kind or level:
        matched = [e["name"] for e in good if (not kind or kind in e["inputs"]) and (not level or e["level"] == level)]
        out["matched"] = matched
        out["rule"] = "one" if len(matched) == 1 else "none" if not matched else "several"
        out.update(planner_choice(good, matched, kind, level, out["start_by_name"]))
    return out


def planner_choice(
    good: list[dict[str, Any]], matched: list[str], kind: str | None, level: str | None, by_name: bool
) -> dict[str, Any]:
    """What the planner does with the rule's match (ADRs 0015, 0017, 0020): take it, propose it to be started by name,
    or propose two and let the person choose, with the templates to propose from."""
    if len(matched) == 1:
        status = next(e["status"] for e in good if e["name"] == matched[0])
        return {"choice": "rule" if status == "catalogue" and not by_name else "name"}
    if matched:
        return {"choice": "person", "candidates": matched}
    same_kind = [e["name"] for e in good if kind and kind in e["inputs"]]
    same_level = [e["name"] for e in good if level and e["level"] == level and e["name"] not in same_kind]
    return {"choice": "person", "candidates": same_kind + same_level}


def cmd_plan(ctx: Context, args: argparse.Namespace) -> dict[str, Any]:
    path, template = ctx.template(args.name)
    problems, _ = template_problems(template, path.name, ctx.schemas, ctx.skills)
    if problems:
        return {"ok": False, "template": str(path), "problems": problems}
    repo = Path(args.repo)
    if not repo.is_dir():
        raise CannotRead(f"{repo}: not a folder")
    version = pack_version(args.version, ctx.processes)
    if version is None:
        return {"ok": False, "problems": ["version: no plugin.json of the workflows pack found; pass --version"]}
    held = check_conditions(repo, template.get("conditions", {}))
    decided: list[str] = []
    if args.record:
        record = read_record(args.record)
        errs, _ = ctx.record_check.check(record, "record", args.record.name, ctx.schemas, None)
        if errs:
            return {"ok": False, "template": str(path), "problems": [f"record: {e}" for e in errs]}
        held, decided = decide_by_record(held, record, args.record.name)
    plan = draft_plan(template, held, args, version, ctx.record_check.schema_version(ctx.schemas))
    problems, warnings = ctx.record_check.check(plan, "plan", "00-plan.json", ctx.schemas, None)
    problems = list(problems) + plan_against_template(plan, template, ctx.skills)
    warnings = [*warnings, *decided]
    if args.out and args.out.exists():
        problems.append(f"-o: {args.out} exists; a plan is never written over another (write it elsewhere and add it)")
    out: dict[str, Any] = {"ok": not problems, "template": str(path), "conditions": held, "plan": plan}
    out.update(problems=problems, warnings=[*warnings, *ctx.warnings()])
    if args.out and not problems:
        args.out.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        out["written"] = str(args.out)
    return out


def read_record(path: Path) -> Json:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CannotRead(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise CannotRead(f"{path}: not a record (a JSON object)")
    return data


def cmd_check_plan(ctx: Context, plan_file: Path) -> dict[str, Any]:
    try:
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise CannotRead(f"{plan_file}: {exc}") from exc
    except json.JSONDecodeError as exc:
        return {"ok": False, "file": str(plan_file), "problems": [f"plan: not JSON: {exc}"], "warnings": []}
    problems, warnings = ctx.record_check.check(plan, "plan", plan_file.name, ctx.schemas, None)
    problems, warnings = list(problems), list(warnings)
    out: dict[str, Any] = {"file": str(plan_file)}
    root = ctx.schemas.document(ctx.record_check.SCHEMA_FILE)
    shaped = not ctx.schemas.problems(plan, {"$ref": ctx.record_check.KINDS["plan"]}, "plan", root)
    if shaped:  # the cross-checks of record_check.py may have found problems; the template's check still applies
        path, template = ctx.template(plan["template"]["name"])
        template_errs, _ = template_problems(template, path.name, ctx.schemas, ctx.skills)
        if template_errs:
            problems += [f"{path.name}: {p}" for p in template_errs]
        else:
            problems += plan_against_template(plan, template, ctx.skills)
        out["template"] = str(path)
        if not problems:
            level = plan["level"]
            out["approval_heading"] = f"Process {plan['template']['name']} · Level {level['name']} — {level['rule']}"
    out.update(ok=not problems, problems=problems, warnings=[*warnings, *ctx.warnings()])
    return out


def main(argv: list[str] | None = None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--processes", type=Path, metavar="DIR", help="the folder of the templates")
    common.add_argument("--catalogue", type=Path, metavar="DIR", help="the folder of the packs whose skills are steps")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", parents=[common], help="check templates (default: all)")
    check.add_argument("files", nargs="*", type=Path)
    listing = commands.add_parser("list", parents=[common], help="the templates, and the planner's rule")
    listing.add_argument("--input", choices=INPUTS, help="the kind of input (ADR 0020)")
    listing.add_argument("--level", choices=LEVELS, help="the level the task works at (ADR 0020)")
    plan = commands.add_parser("plan", parents=[common], help="draft the plan record from a template")
    plan.add_argument("name", help="the template's name, or its .toml file")
    plan.add_argument("repo", help="the repository the run works on")
    plan.add_argument("--run", required=True, help="the run id run_folder.py new printed")
    plan.add_argument("--ask", required=True, help="the task in the person's words")
    plan.add_argument("--level-rule", required=True, help="the rule that set the level (ADR 0020)")
    plan.add_argument("--chosen-by", required=True, choices=("name", "rule", "person"))
    plan.add_argument("--why", required=True, help="the rule, or the person's reason")
    plan.add_argument("--record", type=Path, metavar="RECORD.json", help="a planning step's record; its areas decide")
    plan.add_argument("--version", help="the workflows pack's version (default: its plugin.json)")
    plan.add_argument("-o", "--out", type=Path, metavar="PLAN.json", help="write the plan to this file")
    check_plan = commands.add_parser("check-plan", parents=[common], help="check a plan against its template")
    check_plan.add_argument("plan", type=Path)
    args = parser.parse_args(argv)
    try:
        ctx = Context(args)
        if args.command == "check":
            result = cmd_check(ctx, args.files)
        elif args.command == "list":
            result = cmd_list(ctx, args.input, args.level)
        elif args.command == "plan":
            result = cmd_plan(ctx, args)
        else:
            result = cmd_check_plan(ctx, args.plan)
    except (CannotRead, OSError) as exc:
        print(f"process_check: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
