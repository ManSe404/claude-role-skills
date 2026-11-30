#!/usr/bin/env python3
"""Write a Mission Control mission for a run from its approved plan, and check one of its criteria.

Usage:
    python3 mission_from_plan.py write FOLDER [-o MISSION.toml] [--protect PATH ...]
    python3 mission_from_plan.py check FOLDER (--step NN | --verdict NN | --approval POINT [--after NN])

Way 3 of carrying out a plan (ADR 0022: a Mission Control mission may carry out the same plan file): "done" is decided
by checks that Mission Control runs outside the session, on the newest commit of the mission's branch each time it
moves, in its own export of that commit, once per commit (ADR 0017). FOLDER is a run folder (ADR 0019) whose plan,
records/00-plan.json, the person approved.

- write: turns the approved plan into a mission file in Mission Control's format (`name`, `goal`, `branch`,
  `protect`, `[[criteria]]` with `id`, `text`, `command` and `timeout_seconds`) and writes it to FOLDER/mission.toml,
  or -o, a file that must not exist yet: a started mission is frozen, and Mission Control warns when its file changes.
  - name: the run id; goal: the plan's ask, on one line.
  - branch: run/<run-id> when the plan changes code, which is when it holds an executor step (EXECUTORS, the skills
    whose SKILL.md says "Executor skill:", ADR 0013); none for a read-only plan, so Mission Control takes the branch
    checked out at the start. An approval decides nothing here: ship-change waits for the person's merge of their own
    branch and writes nothing, and a run branch made for it would hold the target branch, not the change.
  - protect: repository-relative paths only, from --protect. The run's records live outside the repository
    (ADR 0019), and Mission Control finds a protected change with `git diff` inside it, where a path outside fails
    every check after the start; so the records are held by the criteria instead, frozen when the mission starts.
  - criteria: one per step of the plan, "its record exists, passes record_check.py, was added to the run and ended
    done" (this script's check --step); after the step an approval of the plan follows ("After step NN", the scope
    of bugfix and data-incident, the level of plan-feature, the merge), one for the person's yes there (check
    --approval: the plan's approval at that point is approved), so a mission is never done while the run waits for
    the person, and no session can carry the steps past a point only the person passes (ADR 0017); one per distinct
    gate command (a gate on the profile's commands gives one per command of run.json's profile, make lint, make
    typecheck and make test by default, run as they are in Mission Control's export of the commit); one per gate on
    a step's verdict (check --verdict: it passes unless the tone is bad); and one for the report, "report.md exists,
    and report.html at the architecture and epic level" (ADR 0022). One mission holds the whole plan: a run that
    stops at an approval stays one mission, whose approval criterion fails until the person's yes, rather than two
    missions with a frozen file each.
  The commands name this script, record_check.py and the run folder by their absolute paths on this machine, because
  Mission Control runs them from its export of the commit; python3 3.11 or later must be on its PATH. The file is
  checked against the rules Mission Control's parser enforces before it is written.
  It prints the steps that start the mission, `steps`, for when the run has ended. Mission Control checks a commit
  once, with the run folder as it is then, so a mission started earlier keeps the verdict of the executor's last
  commit, taken before the records after it (the review, the merge approval, the report). A read-only plan's mission
  starts in the repository, and its starting point is the verdict. A plan that changes code starts its mission in a
  clone of the repository at the commit run/<run-id> started from (git merge-base with the profile's git.target),
  without that branch, which is then fetched into the clone: Mission Control takes a branch that exists at the start
  as its starting point, and would check none of the work, so in the clone the branch's newest commit arrives after
  the start and is checked as work.
- check: one criterion, for the mission's commands. --step NN: the plan's step NN has its record,
  records/NN-<skill>.json, which passes record_check.py, belongs to this run, is listed in run.json (added through
  run_folder.py) and ended done. --verdict NN: that record exists and passes, and its verdict's tone is not bad.
  --approval POINT [--after NN]: every approval of the plan at that point (after step NN when given) is approved;
  pending or declined fails.

JSON on stdout. Exit 0 when the mission is written or the criterion holds; 1 with the problems when the plan is not
approved, a file fails its check, the output exists or the criterion does not hold; 2 when FOLDER is not a run folder or
a file cannot be read. Standard library only; read-only except the mission file `write` makes.

Single source: shared/mission_from_plan.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shlex
import sys
import tomllib
from pathlib import Path
from types import ModuleType
from typing import Any

# JSON input is untyped by nature; record_check.py vouches for every shape before this script reads it.
Json = Any

RUN_FILE = "run.json"
RECORDS = "records"
MISSION_FILE = "mission.toml"
DEFAULT_GATES = ("make lint", "make typecheck", "make test")  # as gates.py, when the profile gives none
HTML_LEVELS = ("architecture", "epic")  # report.py --html auto (ADR 0022)
STEP_TIMEOUT = 120
GATE_TIMEOUT = 900  # gates.py's default per command
REPORT_TIMEOUT = 30
MISSION_CONTROL = "uv run -q --project <mission-control> mission-control"  # it is not installed as a command
DEFAULT_TARGET = "main"  # profile.py's git.target when the run recorded none
# The rules Mission Control's mission parser enforces: an id pattern, unique ids, text and command not empty, a timeout
# from 1 to 7200 seconds, a non-empty name and branch, and keep entries that are top-level names.
CRITERION_ID = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
MAX_TIMEOUT = 7200
SLUG_CHARS = 48
STEP = re.compile(r"^(0[1-9]|[1-9][0-9])$")
VERDICT_GATE = re.compile(r"^the verdict of (?P<step>\d{2})-[a-z0-9-]+\.json$")
PROFILE_GATES = "gates.py run"  # how process_check.py writes a gate on the profile's commands into the plan
AFTER_STEP = re.compile(r"^After step (?P<step>\d{2})\b")  # how process_check.py places an approval after a step
POINTS = ("level", "scope", "merge")  # the approvals a mission waits for; the plan's own is given before it is written
# The executor skills (ADR 0013): the skills whose SKILL.md has the line "Executor skill:". A plan that holds one
# changes code; tests/test_mission_from_plan.py keeps this list equal to the skills, and run-plan.js holds the same.
EXECUTORS = ("fix", "iac-change", "implement", "upgrade-deps", "write-docs", "write-tests")


class Refused(Exception):
    """A plan that is not approved, a file that fails its check, or a criterion that does not hold: exit 1."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


class CannotRead(Exception):
    """Not a run folder, a file that cannot be read, or record_check.py missing: exit 2."""


# ---------------------------------------------------------------------------- the run folder


class Check:
    """record_check.py beside this script, with render_page.py beside it when there, for the blocks."""

    def __init__(self) -> None:
        path = Path(__file__).resolve().parent / "record_check.py"
        spec = importlib.util.spec_from_file_location(path.stem, path) if path.is_file() else None
        if spec is None or spec.loader is None:
            raise CannotRead(f"record_check.py is not beside {Path(__file__).name}; it checks every file of the run")
        module: ModuleType = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.module = module
        self.schemas = module.Schemas(module.schema_folder())
        self.renderer = module.renderer_beside()

    def __call__(self, data: Json, kind: str, name: str) -> list[str]:
        problems, _ = self.module.check(data, kind, name, self.schemas, self.renderer)
        return list(problems)


def _read(path: Path) -> Json:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CannotRead(f"{path}: {exc}") from exc


def read_run(folder: Path, check: Check) -> tuple[dict[str, Any], dict[str, Any]]:
    """run.json and the plan of a run folder, each refused when it fails its check."""
    if not (folder / RUN_FILE).is_file():
        raise CannotRead(f"{folder}: not a run folder (no {RUN_FILE})")
    run = _read(folder / RUN_FILE)
    problems = [f"{RUN_FILE}: {p}" for p in check(run, "run", RUN_FILE)]
    plans = sorted((folder / RECORDS).glob("00-*.json")) if (folder / RECORDS).is_dir() else []
    if not plans:
        raise CannotRead(f"{folder}: the run has no plan ({RECORDS}/00-*.json); the planner adds it first")
    plan = _read(plans[0])
    problems += [f"{RECORDS}/{plans[0].name}: {p}" for p in check(plan, "plan", plans[0].name)]
    if problems:
        raise Refused(problems)
    if plan["run"] != run["run"]:
        raise Refused([f"{RECORDS}/{plans[0].name}: its run is {plan['run']}; this folder is {run['run']}"])
    result: tuple[dict[str, Any], dict[str, Any]] = (run, plan)
    return result


def approved(plan: Json) -> bool:
    """Whether the person approved the plan: its approval point `plan` is approved (ADR 0017)."""
    return any(a["point"] == "plan" and a["status"] == "approved" for a in plan["approvals"])


def changes_code(plan: Json) -> bool:
    """A plan whose steps change code: it holds an executor step (ADR 0013). The approvals decide nothing: a merge or
    scope point alone (ship-change's wait for the person's merge) changes no file."""
    return any(s["skill"] in EXECUTORS for s in plan["steps"])


def after_step(approval: Json) -> str | None:
    """The step an approval follows, from the note process_check.py writes ("After step NN (...)")."""
    found = AFTER_STEP.match(approval.get("note", ""))
    return found["step"] if found else None


def target_of(run: Json) -> str:
    """The branch the run's branch was made from: the profile's git.target in run.json."""
    settings = run.get("profile", {}).get("settings", {})
    target = settings.get("git", {}).get("target") if isinstance(settings, dict) else None
    return str(target) if target else DEFAULT_TARGET


def gate_commands(run: Json) -> list[str]:
    """The profile's gate commands the run recorded in run.json, or gates.py's default."""
    settings = run.get("profile", {}).get("settings", {})
    commands = settings.get("gates", {}).get("commands") if isinstance(settings, dict) else None
    return [str(c) for c in commands] if commands else list(DEFAULT_GATES)


# ---------------------------------------------------------------------------- the mission


def slug(text: str) -> str:
    words = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return words[:SLUG_CHARS].rstrip("-") or "check"


def _python(script: Path, *args: str) -> str:
    return " ".join(shlex.quote(a) for a in ("python3", str(script), *args))


def criteria(folder: Path, run: Json, plan: Json, script: Path) -> list[dict[str, Any]]:
    """The mission's criteria: the steps, the gates and the report, in that order."""
    out: list[dict[str, Any]] = []
    waits = [a for a in plan["approvals"] if a["point"] in POINTS]
    for step in plan["steps"]:
        out.append(
            {
                "id": f"step-{step['step']}-{step['skill']}",
                "text": f"Step {step['step']}, {step['skill']}: its record exists, passes record_check.py, was added "
                "to the run and ended done",
                "command": _python(script, "check", str(folder), "--step", step["step"]),
                "timeout_seconds": STEP_TIMEOUT,
            }
        )
        out += [approval_criterion(folder, script, a, step) for a in waits if after_step(a) == step["step"]]
    out += [approval_criterion(folder, script, a, None) for a in waits if after_step(a) is None]
    commands: dict[str, str] = {}  # command -> the gates it stands for
    for gate in plan["gates"]:
        where = f"{gate['name']}, after step {gate['after']}"
        verdict = VERDICT_GATE.match(gate["check"])
        if verdict:
            skill = next((s["skill"] for s in plan["steps"] if s["step"] == verdict["step"]), "step")
            out.append(
                {
                    "id": f"verdict-{verdict['step']}-{skill}",
                    "text": f"The verdict of step {verdict['step']}, {skill}, is not bad ({where})",
                    "command": _python(script, "check", str(folder), "--verdict", verdict["step"]),
                    "timeout_seconds": STEP_TIMEOUT,
                }
            )
            continue
        for command in gate_commands(run) if gate["check"].startswith(PROFILE_GATES) else [gate["check"]]:
            commands.setdefault(command, where)
    used = {c["id"] for c in out}
    for command, where in commands.items():
        base = f"gate-{slug(command)}"
        cid, n = base, 2
        while cid in used:
            cid, n = f"{base}-{n}", n + 1
        used.add(cid)
        out.append(
            {
                "id": cid,
                "text": f"The gate `{command}` passes on the commit ({where})",
                "command": command,
                "timeout_seconds": GATE_TIMEOUT,
            }
        )
    files = ["report.md", *(["report.html"] if run.get("level") in HTML_LEVELS else [])]
    out.append(
        {
            "id": "report",
            "text": f"The run's report exists: {' and '.join(files)}",
            "command": " && ".join(f"test -s {shlex.quote(str(folder / f))}" for f in files),
            "timeout_seconds": REPORT_TIMEOUT,
        }
    )
    return out


def approval_criterion(folder: Path, script: Path, approval: Json, step: Json | None) -> dict[str, Any]:
    """The person's yes at an approval point: it holds only once run_folder.py approve recorded it (ADR 0017)."""
    point = approval["point"]
    where = f" after step {step['step']}, {step['skill']}" if step else ""
    after = ["--after", step["step"]] if step else []
    return {
        "id": f"approval-{point}" + (f"-after-{step['step']}" if step else ""),
        "text": f"The person's yes at the {point} point{where} is recorded in the plan (run_folder.py approve); only "
        "the person gives it, and the steps after it wait for it",
        "command": _python(script, "check", str(folder), "--approval", point, *after),
        "timeout_seconds": STEP_TIMEOUT,
    }


def protect_paths(paths: list[str]) -> list[str]:
    """--protect: repository-relative paths, because Mission Control diffs them inside the repository."""
    problems = []
    for path in paths:
        parts = Path(path).parts
        if not path.strip() or Path(path).is_absolute() or ".." in parts:
            problems.append(f"--protect: {path!r} must be a path inside the repository, relative to its root")
    if problems:
        raise Refused(problems)
    return list(dict.fromkeys(paths))


def mission(folder: Path, run: Json, plan: Json, script: Path, protect: list[str]) -> dict[str, Any]:
    spec: dict[str, Any] = {"name": run["run"], "goal": " ".join(plan["input"]["ask"].split())}
    if changes_code(plan):
        spec["branch"] = f"run/{run['run']}"
    spec["protect"] = protect
    spec["criteria"] = criteria(folder, run, plan, script)
    return spec


def start_steps(spec: dict[str, Any], mission_file: Path, target: str) -> list[str]:
    """The commands that start the mission when the run has ended and read its verdict.

    A read-only plan's mission starts in the repository. A plan that changes code starts its mission in a clone at the
    commit the run's branch started from and without that branch, which is fetched into the clone after the start:
    Mission Control takes a branch that already exists as its starting point and would check none of the work.
    """
    toml = shlex.quote(str(mission_file))
    if "branch" not in spec:
        return [
            f"{MISSION_CONTROL} start --repo <the repository> --spec {toml}",
            f"{MISSION_CONTROL} status <the mission id> --wait 600",
        ]
    branch, base = shlex.quote(spec["branch"]), shlex.quote(target)
    return [
        f"git clone -q --single-branch --branch {base} <the repository> <a clone>",
        f'git -C <a clone> checkout -q --detach "$(git -C <the repository> merge-base {base} {branch})"',
        f"{MISSION_CONTROL} start --repo <a clone> --spec {toml}",
        f"git -C <a clone> fetch -q <the repository> {branch}:{branch}",
        f"{MISSION_CONTROL} status <the mission id> --wait 900",
    ]


def _string(value: str) -> str:
    """A TOML basic string: JSON's escapes are TOML's, except DEL, which TOML wants escaped."""
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")


def to_toml(spec: dict[str, Any], header: list[str]) -> str:
    lines = [f"# {line}" for line in header]
    lines += [f"name = {_string(spec['name'])}", f"goal = {_string(spec['goal'])}"]
    if "branch" in spec:
        lines.append(f"branch = {_string(spec['branch'])}")
    lines.append(f"protect = [{', '.join(_string(p) for p in spec['protect'])}]")
    for criterion in spec["criteria"]:
        lines += ["", "[[criteria]]"]
        lines += [f"{key} = {_string(criterion[key])}" for key in ("id", "text", "command")]
        lines.append(f"timeout_seconds = {criterion['timeout_seconds']}")
    return "\n".join(lines) + "\n"


def spec_problems(text: str) -> list[str]:
    """What Mission Control's parser would refuse in a mission file."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        return [f"not valid TOML: {exc}"]
    problems = []
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        problems.append("name must be a non-empty string")
    if not isinstance(data.get("goal", ""), str):
        problems.append("goal must be a string")
    if "branch" in data and (not isinstance(data["branch"], str) or not data["branch"].strip()):
        problems.append("branch must be a non-empty string")
    for key in ("protect", "keep"):
        if key in data and (not isinstance(data[key], list) or not all(isinstance(p, str) for p in data[key])):
            problems.append(f"{key} must be a list of strings")
    if any("/" in k or k in ("", ".", "..") for k in data.get("keep", []) if isinstance(k, str)):
        problems.append("keep entries must be top-level names such as .venv")
    entries = data.get("criteria")
    if not isinstance(entries, list) or not entries:
        return [*problems, "at least one [[criteria]] entry is required"]
    ids = []
    for n, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            problems.append(f"criteria #{n} must be a table")
            continue
        cid = entry.get("id")
        if not isinstance(cid, str) or not CRITERION_ID.match(cid):
            problems.append(f"criteria #{n}: id must be lowercase letters, digits, - or _")
        ids.append(cid)
        for key in ("text", "command"):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                problems.append(f"criteria #{n}: {key} must be a non-empty string")
        timeout = entry.get("timeout_seconds", 600)
        if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= MAX_TIMEOUT:
            problems.append(f"criteria #{n}: timeout_seconds must be between 1 and {MAX_TIMEOUT}")
    if len(set(ids)) != len(ids):
        problems.append("criteria ids must be unique")
    return problems


def write_mission(folder: Path, out: Path | None, protect: list[str], check: Check) -> dict[str, Any]:
    run, plan = read_run(folder, check)
    if not approved(plan):
        raise Refused(["plan: not approved yet (run_folder.py approve); a mission carries out only an approved plan"])
    target = (out or folder / MISSION_FILE).resolve()
    if target.exists():
        raise Refused([f"-o: {target} exists; a mission file is frozen once started (write it elsewhere)"])
    script = Path(__file__).resolve()
    spec = mission(folder.resolve(), run, plan, script, protect_paths(protect))
    steps = start_steps(spec, target, target_of(run))
    start = next(s for s in steps if " start --repo " in s)
    header = [
        f"The Mission Control mission of run {run['run']}, written by {script.name} from its approved plan.",
        "Done is decided by these checks, which Mission Control runs outside the session, once per commit.",
        "The run's records live outside the repository, so the criteria hold them; protect cannot (git diff).",
        "Start it when the run has ended"
        + (", in a clone without the run's branch: " if "branch" in spec else ": ")
        + start,
    ]
    text = to_toml(spec, header)
    problems = spec_problems(text)
    if problems:
        raise Refused([f"mission: {p}" for p in problems])
    target.write_text(text, encoding="utf-8")
    if "branch" in spec:
        when = (
            "Start it when the run has ended: Mission Control checks a commit once, so a mission started earlier keeps "
            f"the verdict of the last commit on {spec['branch']}, taken before the records after it. Start it in a "
            "clone at the commit the branch started from and without the branch, then fetch the branch into the "
            "clone (steps): a branch that exists at the start is the mission's starting point, and none of its work "
            "would be checked."
        )
    else:
        when = (
            "Read-only: no branch, so Mission Control takes the branch checked out at the start. It checks commits, "
            "and a read-only run makes none: start the mission when the runner has ended, and its starting-point "
            "check is the verdict."
        )
    return {
        "ok": True,
        "mission": str(target),
        "run": run["run"],
        "branch": spec.get("branch"),
        "criteria": [c["id"] for c in spec["criteria"]],
        "start": start,
        "steps": steps,
        "when": when,
    }


# ---------------------------------------------------------------------------- one criterion


def check_criterion(folder: Path, step: str, verdict: bool, check: Check) -> dict[str, Any]:
    """Whether step NN's record holds (--step) or its verdict lets the gate pass (--verdict)."""
    if not STEP.match(step):
        raise Refused([f"step: {step!r} is a step's two digits, 01 to 99"])
    run, plan = read_run(folder, check)
    skill = next((s["skill"] for s in plan["steps"] if s["step"] == step), None)
    result: dict[str, Any] = {
        "run": run["run"],
        "step": step,
        "skill": skill,
        "criterion": "verdict" if verdict else "step",
    }
    if skill is None:
        raise Refused([f"step: the plan has no step {step}"])
    name = f"{step}-{skill}.json"
    result["record"] = f"{RECORDS}/{name}"
    path = folder / RECORDS / name
    problems: list[str] = []
    if not path.is_file():
        problems.append(f"{RECORDS}/{name}: not written yet")
    else:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            data, problems = None, [f"{RECORDS}/{name}: {exc}"]
        if data is not None:
            problems += [f"{RECORDS}/{name}: {p}" for p in check(data, "record", name)]
        if data is not None and not problems:
            if data["run"] != run["run"]:
                problems.append(f"{RECORDS}/{name}: its run is {data['run']}; this folder is {run['run']}")
            if verdict:
                tone = (data.get("verdict") or {}).get("tone", "info")
                result["tone"] = tone
                if tone == "bad":
                    problems.append(f"{RECORDS}/{name}: the verdict is bad: {data['verdict']['text']}")
            else:
                if name not in run["records"]:
                    problems.append(f"{RECORDS}/{name}: not in {RUN_FILE}; run_folder.py add has not taken it")
                if data["status"] != "done":
                    problems.append(f"{RECORDS}/{name}: ended {data['status']}, not done")
    result.update(ok=not problems, problems=problems)
    return result


def check_approval(folder: Path, point: str, after: str | None, check: Check) -> dict[str, Any]:
    """Whether the person approved the plan's approval at POINT (after step NN when given)."""
    if after is not None and not STEP.match(after):
        raise Refused([f"after: {after!r} is a step's two digits, 01 to 99"])
    run, plan = read_run(folder, check)
    found = [a for a in plan["approvals"] if a["point"] == point and (after is None or after_step(a) == after)]
    where = f" after step {after}" if after else ""
    if not found:
        raise Refused([f"approval: the plan has no approval point {point}{where}"])
    problems = [
        f"approval {point}{where}: {a['status']}"
        + (", waiting for the person's yes" if a["status"] == "pending" else "")
        for a in found
        if a["status"] != "approved"
    ]
    return {
        "run": run["run"],
        "criterion": "approval",
        "point": point,
        "after": after,
        "statuses": [a["status"] for a in found],
        "ok": not problems,
        "problems": problems,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    write = commands.add_parser("write", help="write the mission file from the run's approved plan")
    write.add_argument("folder", type=Path, help="the run folder")
    write.add_argument("-o", "--out", type=Path, metavar="MISSION.toml", help="default: FOLDER/mission.toml")
    write.add_argument(
        "--protect", action="append", default=[], metavar="PATH", help="a repository-relative path to protect"
    )
    one = commands.add_parser("check", help="check one criterion of the mission")
    one.add_argument("folder", type=Path, help="the run folder")
    which = one.add_mutually_exclusive_group(required=True)
    which.add_argument("--step", metavar="NN", help="the step's record exists, passes, was added and ended done")
    which.add_argument("--verdict", metavar="NN", help="the step's record exists and its verdict is not bad")
    which.add_argument("--approval", choices=POINTS, help="the person's yes at this approval point of the plan")
    one.add_argument("--after", metavar="NN", help="with --approval: the point that follows step NN")
    args = parser.parse_args(argv)
    try:
        check = Check()
        if args.command == "write":
            result = write_mission(args.folder, args.out, args.protect, check)
        elif args.approval:
            result = check_approval(args.folder, args.approval, args.after, check)
        else:
            result = check_criterion(args.folder, args.step or args.verdict, bool(args.verdict), check)
    except Refused as exc:
        print(json.dumps({"ok": False, "problems": exc.problems}, ensure_ascii=False, indent=2))
        return 1
    except (CannotRead, OSError) as exc:
        print(f"mission_from_plan: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
