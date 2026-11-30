#!/usr/bin/env python3
"""Check a step record, a run's plan or a run.json against record-schema.json.

Usage: python3 record_check.py FILE [--kind record|plan|run]   # JSON on stdout, exit 1 on a problem

The kind is detected when --kind is left out: a file named run.json, or one with a `profile`, is a run; one with a
`template` is a plan; anything else is a step record. The prose is record-format.md beside this script.

Every file names the version of the contract it was written to, `"schema": "record/1"` (ADR 0026); the schema lists
the versions this checker reads, and a file without one, or with a version it does not know, is refused.

What the check reports:
- problems (exit 1): every place the file breaks the schema, with its JSON path (a misspelt field is an unknown
  field, not dropped); then what JSON Schema cannot say: a step that ends before it starts, a record that reads a
  record written after it, a file named for another step or skill, work done on a branch other than the run's, a
  change taken back outside the step's own time or by its own commit, a pull request left for the runner whose
  commands do not push the run's branch or merge or force, a plan whose steps read a step that comes
  later or one in their own parallel group, a gate after a step the plan does not have, a swap without the skill it
  replaces, a plan marked done before the person approved it, a run id that does not end in its process (or its
  process and -N); and, when render_page.py sits beside this script, what it finds in the section's blocks (edge
  ends, ids, totals);
- warnings: a file name that is not the run folder's (`NN-<skill>.json`, `run.json`), and block checks skipped
  because render_page.py is not beside this script.

Exit 2 when the file or the schema cannot be read. Read-only, standard library only.

The schema check understands the subset of JSON Schema that record-schema.json, page-schema.json and
profile-schema.json use. It is the validator of render_page.py with references across files and minLength; a test
checks that both give the same answer on every page.

Single source: shared/record_check.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import math
import re
import shlex
import sys
from pathlib import Path
from typing import Any

# JSON input is untyped by nature; the schema check looks at every shape before the cross-checks read it.
Json = Any

SCHEMA_FILE = "record-schema.json"
KINDS = {"record": "#/$defs/record", "plan": "#/$defs/plan", "run": "#/$defs/run"}
RECORD_NAME = re.compile(r"^(?P<step>\d{2})-(?P<skill>.+)\.json$")
# A field the schema forbids in one place because it has its own place in the record.
HINTS = {
    ".facts.open: not allowed here": "open items are the record's own `open`",
    ".facts.decisions: not allowed here": "decisions are the record's own `decisions`",
}
_JSON_TYPES: dict[str, Any] = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


# ---------------------------------------------------------------------------- the schema check


def schema_folder() -> Path:
    """shared/ in the repository, references/ in a skill: wherever record-schema.json sits."""
    here = Path(__file__).resolve().parent
    for candidate in (here, here.parent / "references"):
        if (candidate / SCHEMA_FILE).is_file():
            return candidate
    raise FileNotFoundError(f"{SCHEMA_FILE} is neither beside the script nor in ../references")


class Schemas:
    """The schema documents of one folder, loaded when a reference first names them."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self._docs: dict[str, Json] = {}

    def document(self, name: str) -> Json:
        if name not in self._docs:
            path = self.folder / name
            if not path.is_file():
                raise FileNotFoundError(f"{name} is missing beside {SCHEMA_FILE}")
            self._docs[name] = json.loads(path.read_text(encoding="utf-8"))
        return self._docs[name]

    def resolve(self, schema: Json, root: Json) -> tuple[Json, Json]:
        """Follow $ref until a schema without one: `#/json/pointer` in the same document, `file.json#/...` in another.

        Returns the schema and the document it lives in, against which its own references resolve.
        """
        while isinstance(schema, dict) and "$ref" in schema:
            name, _, pointer = str(schema["$ref"]).partition("#")
            if name:
                root = self.document(name)
            schema = root
            for part in [p for p in pointer.split("/") if p]:
                schema = schema[part.replace("~1", "/").replace("~0", "~")]
        return schema, root

    def problems(self, value: Json, schema: Json, path: str, root: Json) -> list[str]:
        """Every place value breaks schema, each with its JSON path.

        Supported: $ref (within a document and across documents of the folder), boolean schemas, type, const, enum,
        required, properties, additionalProperties, items, minItems, maxItems, minimum, maximum, minLength, pattern
        and anyOf (picked by the `type` or `kind` the branches pin, else by the required fields present).
        """
        schema, root = self.resolve(schema, root)
        if schema is True:
            return []
        if schema is False:
            return [f"{path}: not allowed here"]
        if "anyOf" in schema:
            return self._any_of(value, schema["anyOf"], path, root)
        kinds = schema.get("type")
        if kinds is not None:
            kinds = [kinds] if isinstance(kinds, str) else kinds
            if not any(_type_ok(value, k) for k in kinds):
                return [f"{path}: must be {' or '.join(kinds)}"]
        errs: list[str] = []
        if "const" in schema and value != schema["const"]:
            errs.append(f"{path}: must be {json.dumps(schema['const'])}")
        if "enum" in schema and value not in schema["enum"]:
            errs.append(f"{path}: must be one of {', '.join(str(v) for v in schema['enum'])}")
        if isinstance(value, dict):
            errs += self._object(value, schema, path, root)
        if isinstance(value, list):
            if "minItems" in schema and len(value) < schema["minItems"]:
                errs.append(f"{path}: at least {schema['minItems']} item(s)")
            if "maxItems" in schema and len(value) > schema["maxItems"]:
                errs.append(f"{path}: at most {schema['maxItems']} item(s)")
            if "items" in schema:
                for i, item in enumerate(value):
                    errs += self.problems(item, schema["items"], f"{path}[{i}]", root)
        if _number_ok(value):
            if "minimum" in schema and value < schema["minimum"]:
                errs.append(f"{path}: must be at least {schema['minimum']}")
            if "maximum" in schema and value > schema["maximum"]:
                errs.append(f"{path}: must be at most {schema['maximum']}")
        if isinstance(value, str) and len(value) < schema.get("minLength", 0):
            errs.append(f"{path}: at least {schema['minLength']} character(s)")
        if isinstance(value, str) and "pattern" in schema and not re.search(schema["pattern"], value):
            errs.append(f"{path}: must match {schema['pattern']}")
        return errs

    def _object(self, value: dict[str, Json], schema: Json, path: str, root: Json) -> list[str]:
        errs: list[str] = []
        props: dict[str, Json] = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errs.append(f"{path}.{key}: missing")
        extra = schema.get("additionalProperties", True)
        for key, item in value.items():
            if key in props:
                errs += self.problems(item, props[key], f"{path}.{key}", root)
            elif extra is False:
                known = ", ".join(sorted(k for k, v in props.items() if v is not False))
                errs.append(f"{path}.{key}: unknown field (known: {known})")
            elif isinstance(extra, dict):
                errs += self.problems(item, extra, f"{path}.{key}", root)
        return errs

    def _any_of(self, value: Json, branches: list[Json], path: str, root: Json) -> list[str]:
        resolved = [self.resolve(b, root) for b in branches]
        found = self._discriminator(resolved, value)
        if found is not None:
            key, sets = found
            for (branch, broot), allowed in zip(resolved, sets, strict=True):
                if json.dumps(value.get(key)) in allowed:
                    return self.problems(value, branch, path, broot)
            names = sorted(json.loads(v) for s in sets for v in s)
            return [f"{path}.{key}: must be one of {', '.join(str(n) for n in names)}"]
        results = [self.problems(value, b, path, r) for b, r in resolved]
        if any(not r for r in results):
            return []
        if isinstance(value, dict) and all(isinstance(b, dict) and b.get("required") for b, _ in resolved):
            fitting = [res for (b, _), res in zip(resolved, results, strict=True) if set(b["required"]) <= set(value)]
            if len(fitting) == 1:
                return fitting[0]
            if not fitting:
                return [f"{path}: needs one of {', '.join(b['required'][0] for b, _ in resolved)}"]
        return min(results, key=len)

    def _pins(self, branch: Json, root: Json, key: str) -> set[str] | None:
        """The values a branch allows for key, through nested anyOf; None when it does not pin them."""
        branch, root = self.resolve(branch, root)
        if not isinstance(branch, dict):
            return None
        if "anyOf" in branch:
            sets = [self._pins(b, root, key) for b in branch["anyOf"]]
            return None if any(s is None for s in sets) else set().union(*[s for s in sets if s is not None])
        pin = branch.get("properties", {}).get(key, {})
        if isinstance(pin, dict) and "const" in pin:
            return {json.dumps(pin["const"])}
        if isinstance(pin, dict) and "enum" in pin:
            return {json.dumps(v) for v in pin["enum"]}
        return None

    def _discriminator(self, resolved: list[tuple[Json, Json]], value: Json) -> tuple[str, list[set[str]]] | None:
        """The property that tells the branches apart (a block's `type`, a chart's `kind`), and each branch's values."""
        if not isinstance(value, dict) or not resolved:
            return None
        for key in ("type", "kind"):
            pins = [self._pins(b, r, key) for b, r in resolved]
            sets = [p for p in pins if p is not None]
            if len(sets) == len(pins) and sum(len(s) for s in sets) == len(set().union(*sets)):
                return key, sets
        return None


def _number_ok(value: Json) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _type_ok(value: Json, kind: str) -> bool:
    if kind == "number":
        return _number_ok(value)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    expected = _JSON_TYPES.get(kind)
    return expected is not None and isinstance(value, expected) and not (kind != "boolean" and isinstance(value, bool))


def versions(schemas: Schemas) -> list[str]:
    """The schema versions this checker reads, oldest first; new files are written to the last (ADR 0026)."""
    return [str(v) for v in schemas.document(SCHEMA_FILE)["$defs"]["schema_version"]["enum"]]


def schema_version(schemas: Schemas) -> str:
    """The version a new record, plan or run.json is written to."""
    return versions(schemas)[-1]


# ---------------------------------------------------------------------------- what the schema cannot say


def detect(data: Json, name: str) -> str:
    """The kind of a file: run.json or a `profile` is a run, a `template` a plan, anything else a step record."""
    if name == "run.json" or (isinstance(data, dict) and "profile" in data):
        return "run"
    if isinstance(data, dict) and "template" in data:
        return "plan"
    return "record"


def _time(value: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))


def _order(data: Json, kind: str, errs: list[str]) -> None:
    if "started" in data and "ended" in data and _time(data["ended"]) < _time(data["started"]):
        errs.append(f"{kind}.ended: before {kind}.started")


def _file_name(data: Json, kind: str, name: str, errs: list[str], warns: list[str]) -> None:
    match = RECORD_NAME.match(name)
    if match is None:
        warns.append(f"{kind}: the file is not named NN-<skill>.json, as records are in a run folder")
        return
    if match["step"] != data["step"] or match["skill"] != data["skill"]:
        errs.append(f"{kind}: the file name {name} does not match step {data['step']} and skill {data['skill']}")


def _branch(data: Json, path: str, run: str, errs: list[str]) -> None:
    if "branch" in data and data["branch"] != f"run/{run}":
        errs.append(f"{path}.branch: must be run/{run}, the run's branch (ADRs 0013, 0019)")


def _same_commit(one: str, other: str) -> bool:
    """Two commit ids name the same commit when the shorter one starts the longer one."""
    return one.startswith(other) or other.startswith(one)


def _rollback(data: Json, errs: list[str]) -> None:
    """A change taken back is recorded by its own step, while it ran, and by another commit (ADR 0026)."""
    work = data["work"]
    rolled = work.get("rolled_back")
    if rolled is None:
        return
    if not _time(data["started"]) <= _time(rolled["at"]) <= _time(data["ended"]):
        errs.append(
            "record.work.rolled_back.at: not between record.started and record.ended; the step whose change it was"
            " records it while it runs (ADR 0026)"
        )
    if "commit" in work and _same_commit(rolled["commit"], work["commit"]):
        errs.append(
            "record.work.rolled_back.commit: the same as work.commit; work.commit is the change, rolled_back.commit"
            " the commit that took it back (ADR 0026)"
        )


def _merges_or_forces(argv: list[str]) -> bool:
    """A gh pr merge, a git merge, or a push that forces (--force, -f, a +refspec)."""
    program = Path(argv[0]).name if argv else ""
    words = [w for w in argv[1:] if not w.startswith("-")]
    if program == "gh":
        return words[:2] == ["pr", "merge"]
    if program != "git":
        return False
    if "merge" in words[:1]:
        return True
    pushing = "push" in argv
    return pushing and any(w in ("-f", "--force") or w.startswith(("--force", "+")) for w in argv[1:])


def _publish(data: Json, errs: list[str]) -> None:
    """The pull request an executor leaves for the runner pushes the run's branch, and nothing in it merges or forces
    (ADRs 0013, 0017)."""
    publish = data["work"].get("publish")
    if publish is None:
        return
    branch = f"run/{data['run']}"
    pushes = False
    for i, command in enumerate(publish["commands"]):
        where = f"record.work.publish.commands[{i}]"
        try:
            argv = shlex.split(command)
        except ValueError as exc:
            errs.append(f"{where}: cannot be split into words: {exc}")
            continue
        if not any(branch in word for word in argv):
            errs.append(f"{where}: names no {branch}; the runner publishes the run's branch and nothing else")
        if _merges_or_forces(argv):
            errs.append(f"{where}: merges or forces; the merge stays the person's and nothing is forced (ADR 0013)")
        pushes = pushes or (bool(argv) and Path(argv[0]).name == "git" and "push" in argv)
    if not pushes:
        errs.append(f"record.work.publish.commands: no git push of {branch}")


def record_problems(data: Json, name: str, renderer: Any | None) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    warns: list[str] = []
    _order(data, "record", errs)
    _file_name(data, "record", name, errs, warns)
    for i, read in enumerate(data["input"]["reads"]):
        if read[:2] >= data["step"]:
            errs.append(f"record.input.reads[{i}]: {read} is not a record written before step {data['step']}")
    if "work" in data:
        _branch(data["work"], "record.work", data["run"], errs)
        _rollback(data, errs)
        _publish(data, errs)
    if renderer is None:
        warns.append("record.section: render_page.py is not beside this script; block cross-references not checked")
        return errs, warns
    section = data["section"]
    page: dict[str, Json] = {
        "skill": data["skill"],
        "title": section["title"],
        "sections": [{"title": section["title"], "blocks": section["blocks"]}],
    }
    if "stats" in section:
        page["stats"] = section["stats"]
    for problem in renderer.validate(page):
        errs.append(str(problem).replace("page.sections[0].", "record.section.").replace("page.", "record.section."))
    return errs, warns


def plan_problems(data: Json, name: str) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    warns: list[str] = []
    _order(data, "plan", errs)
    _file_name(data, "plan", name, errs, warns)
    files: dict[str, str] = {}  # step -> its record file name
    for i, step in enumerate(data["steps"]):
        if step["step"] in files:
            errs.append(f"plan.steps[{i}].step: step {step['step']} appears twice")
        files[step["step"]] = f"{step['step']}-{step['skill']}.json"
    groups: dict[str, set[str]] = {}
    for step in data["steps"]:
        if "parallel" in step:
            groups.setdefault(step["parallel"], set()).add(files[step["step"]])
    for i, step in enumerate(data["steps"]):
        earlier = {f for s, f in files.items() if s < step["step"]} | {f"00-{data['skill']}.json"}
        for j, read in enumerate(step["reads"]):
            if read not in earlier:
                errs.append(f"plan.steps[{i}].reads[{j}]: {read} is not the plan or an earlier step of this plan")
            if "parallel" in step and read in groups[step["parallel"]]:
                errs.append(f"plan.steps[{i}].reads[{j}]: {read} runs in the same parallel group {step['parallel']!r}")
    for i, deviation in enumerate(data["deviations"]):
        if deviation["action"] == "swap" and "replaces" not in deviation:
            errs.append(f"plan.deviations[{i}].replaces: a swap names the skill it replaces")
    for i, gate in enumerate(data["gates"]):
        if gate["after"] not in files:
            errs.append(f"plan.gates[{i}].after: the plan has no step {gate['after']}")
    plan_approvals = [a for a in data["approvals"] if a["point"] == "plan"]
    if not plan_approvals:
        errs.append("plan.approvals: the person approves the plan (ADR 0017); add the point `plan`")
    elif data["status"] == "done" and not any(a["status"] == "approved" for a in plan_approvals):
        errs.append("plan.status: done only once the person approved the plan; until then needs-approval")
    return errs, warns


def run_problems(data: Json, name: str) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    warns: list[str] = []
    if name != "run.json":
        warns.append("run: the file is not named run.json, as it is in a run folder")
    if not re.search(rf"-{re.escape(data['process'])}(-[1-9][0-9]*)?$", data["run"]):
        errs.append(
            f"run.run: the run id ends in its process, -{data['process']}, or in -{data['process']}-N for the Nth run"
            " started in the same minute (ADR 0019)"
        )
    _order(data, "run", errs)
    _branch(data, "run", data["run"], errs)
    return errs, warns


# ---------------------------------------------------------------------------- the command


def renderer_beside() -> Any | None:
    """The render_page.py beside this script, for the block checks JSON Schema cannot express; None when absent."""
    path = Path(__file__).resolve().parent / "render_page.py"
    spec = importlib.util.spec_from_file_location("render_page", path) if path.is_file() else None
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _hint(error: str, kind: str, schemas: Schemas) -> str:
    """The error with a hint where the field has its own place, or where the schema version is missing or unknown."""
    if error.startswith(f"{kind}.schema: "):
        known = ", ".join(versions(schemas))
        if error.endswith(": missing"):
            return f'{error}; every record, plan and run.json names its version, "schema": "{schema_version(schemas)}"'
        return f"{error}; another pack wrote this file: this checker reads {known} (ADR 0026)"
    return next((f"{error}; {h}" for end, h in HINTS.items() if error.endswith(end)), error)


def check(data: Json, kind: str, name: str, schemas: Schemas, renderer: Any | None) -> tuple[list[str], list[str]]:
    """(problems, warnings) for one parsed file of the given kind; name is its file name."""
    root = schemas.document(SCHEMA_FILE)
    errs = schemas.problems(data, {"$ref": KINDS[kind]}, kind, root)
    if errs:
        hinted = [_hint(e, kind, schemas) for e in errs]
        return hinted, []  # the cross-checks read fields the schema has not vouched for yet
    if kind == "record":
        return record_problems(data, name, renderer)
    if kind == "plan":
        return plan_problems(data, name)
    return run_problems(data, name)


def check_file(path: Path, kind: str | None = None) -> dict[str, Any]:
    """The result printed for one file: its kind, whether it passed, its problems and warnings."""
    schemas = Schemas(schema_folder())
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        chosen = kind or ("run" if path.name == "run.json" else "record")
        problems: list[str] = [f"{chosen}: not JSON: {exc}"]
        warnings: list[str] = []
    else:
        chosen = kind or detect(data, path.name)
        problems, warnings = check(data, chosen, path.name, schemas, renderer_beside())
    return {
        "file": str(path),
        "kind": chosen,
        "kind_from": "option" if kind else "detected",
        "ok": not problems,
        "problems": problems,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path, help="the record, plan or run.json to check")
    parser.add_argument("--kind", choices=list(KINDS), help="what the file is (default: detected)")
    args = parser.parse_args(argv)
    try:
        result = check_file(args.file, args.kind)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"record_check: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
