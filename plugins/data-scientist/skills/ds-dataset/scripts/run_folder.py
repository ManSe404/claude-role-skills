#!/usr/bin/env python3
"""Make a run folder, add each step's record to it, and read where the run stands.

Usage:
    python3 run_folder.py new REPO PROCESS [--level L] [--profile-json FILE] [--git PATH] [--id RUN_ID]
    python3 run_folder.py add FOLDER RECORD.json
    python3 run_folder.py cost FOLDER STEP --tokens N [--money X] [--minutes M]
    python3 run_folder.py published FOLDER STEP --url URL
    python3 run_folder.py approve FOLDER --by WHO [--point plan|level|scope|merge] [--note TEXT]
    python3 run_folder.py status FOLDER
    python3 run_folder.py reply FOLDER
    python3 run_folder.py close FOLDER --status done|blocked|cancelled [--reason TEXT]
    python3 run_folder.py list REPO
    python3 run_folder.py tidy REPO|--all [--days N] [--dry-run]

A run is one folder, $CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/ (~/claude-pages when the variable is unset), holding
run.json and records/NN-<skill>.json. The run id is <YYYY-MM-DD-HHMM>-<process> in local time; a second run of the
same process started in the same minute gets -2 after it, a third -3.

- new: makes the folder and its records/, writes run.json with status planned and the schema version record_check.py
  writes to, and prints the run id, the folder and run.json. --level is the level the run works at;
  --profile-json is what profile.py printed, or {"name", "settings"}; without it the run records the profile name
  default and no settings. --git is the repository's working copy: run.json records the commit it is at (git rev-parse
  HEAD, with a timeout), so the report's header names it; when git cannot say (no repository, no commit, no git), the
  run records no commit and new warns. run.json never holds the path.
- add: checks the record or the plan with record_check.py beside this script and refuses it when the check fails, when
  it belongs to another run, when its step is already in the folder, when the run is closed, when it is priced in
  another currency than the records before it, or when its started or ended is later than the clock when it is added:
  a step reads both from the clock (date -Iseconds), and a time it worked out instead is refused, not corrected, so
  the step that wrote it fixes its own record. Then it writes it as records/NN-<skill>.json and updates run.json: the
  record files, the cost totals, and the status (a step that ends done leaves the run running; blocked and
  needs-approval carry over). A plan sets the run's level. A step record is refused while the run's plan waits for
  the person's approval, and so is a record of a step after one that a pending approval follows (the plan's note
  "After step NN"); a second plan is refused, except one that replaces a plan still waiting for
  approval before any step ran. Warnings: a record that reads a file the folder lacks, a step the plan does not have.
- cost: what a step spent, as its runner measured it, written into the step's record: a subagent cannot see its own
  usage, so a skill writes 0 tokens and the runner, which gets each subagent's usage with its answer, sets them after
  the step. --tokens replaces the record's tokens; --money and --minutes replace theirs only when given; the currency
  stays. The record is checked again and run.json's totals are summed again. Refused when the run is closed, when no
  record has that step, or when the step is the plan.
- published: the address of the pull request the runner opened from an executor's record, after the person's merge
  approval, written into that record's work.pull_request, so the report shows the pull request and
  not the one still waiting. Refused when the run is closed, when no record has that step, when the record has no
  work.publish (no pull request was written for the runner), when it already holds another address, or when the
  address is not an http(s) URL. The record is checked again.
- approve: the person's yes at one approval point of the plan, the plan point by default: marks the first
  pending approval of that point approved, with the time and who gave it, and rewrites the plan in place. The plan
  point also sets the plan's status to done and the run's to approved, so the runner may start; another point sets the
  run running again. Refused when the run has no plan, is closed, or the point has no pending approval.
- status: from the records, the last record, the next step it proposes, the plan's steps not yet recorded, the records
  still blocked or waiting for approval, the plan's pending approvals (each with the step it follows and whether that
  step is in, so it is due), the open items and the cost totals, each record checked again. The Markdown reply renders
  the digest (step verdicts and paths, high findings, open items, due approval notes and changes) and the handoff
  (publication and, on a block, the return to the planner). Both are also available as structured fields.
- reply: prints the reply field from status as plain Markdown, ending with the path for the run's summary.
- close: sets the run's final status and end time. A planned run needs a valid record for each step, a done result
  on the latest attempt and no pending approval to close done. A run closed done or cancelled takes no more records;
  one closed blocked reopens when a record is added. It prints the handoff and the reply of the closed run.
- list: the runs of a repository, newest first.
- tidy: what stays of a finished run is its output. A run closed done or cancelled more than --days ago (default 7)
  keeps run.json, summary.md and report.md; records/, gates.json, report.html, mission.toml, mission-status.txt and
  work-items.json go, and so does report.md when the run opened a pull request, because the pull request is then the
  output and its description carries the report. run.json records when (tidied) and the pull requests' addresses
  (pull_requests), so the run still says what it delivered. Open and blocked runs, runs already tidied and other files
  are left as they are. --all takes every repository under the pages folder; --dry-run lists what would go.

add, cost, published, approve and close print written true. When the file system refuses a write (a shell that may not
write files, as in an eval sandbox), they print ok false, written false and writes, each file's path and the content
it should hold, for a file tool to write; the check has passed, so this is not a refusal.

JSON on stdout except for reply. Exit 1 for a refused change, a write the file system refused, or a failed file check
by status or reply.
Exit 2 when the folder is not a run folder or a file cannot be read. Writes only inside the run folder, and replaces
each file whole; tidy deletes only the trail files named above, inside closed run folders; new --git only reads git.
Standard library only. CLAUDE_PAGES_DIR is read here and nowhere else in shared/.

Single source: shared/run_folder.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from typing import Any

# JSON input is untyped by nature; record_check.py vouches for every shape before this script reads it.
Json = Any

PAGES_VARIABLE = "CLAUDE_PAGES_DIR"
PAGES_DEFAULT = "claude-pages"  # under the home folder, as the skills use it today
RUN_FILE = "run.json"
RECORDS = "records"
LEVELS = ("architecture", "epic", "feature", "task")
FINAL = ("done", "blocked", "cancelled")
CLOSED = ("done", "cancelled")
WAITING = ("blocked", "needs-approval")
RUN_STATUS = {"done": "running", "blocked": "blocked", "needs-approval": "needs-approval"}
POINTS = ("plan", "level", "scope", "merge")
CURRENCY = "USD"
MAX_SAME_MINUTE = 99
REPO_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
RECORD_FILE = re.compile(r"^(?P<step>\d{2})-(?P<skill>[a-z0-9]+(?:-[a-z0-9]+)*)\.json$")
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
URL = re.compile(r"^https?://\S+$")
AFTER_STEP = re.compile(r"^After step (?P<step>\d{2})\b")  # how process_check.py places an approval after a step
GIT_TIMEOUT = 10  # seconds for git rev-parse
TIDY_DAYS = 7  # a closed run keeps its trail this long, then only its output
REPORT_FILE = "report.md"
TRAIL_FILES = ("gates.json", "report.html", "mission.toml", "mission-status.txt", "work-items.json")


class Refused(Exception):
    """A change the folder does not take, or a folder whose files fail their check: exit 1."""

    def __init__(self, problems: list[str], warnings: list[str] | None = None) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems
        self.warnings = warnings or []


class CannotRead(Exception):
    """Not a run folder, a file that cannot be read, or record_check.py missing: exit 2."""


# ---------------------------------------------------------------------------- settings and the checker


def pages_dir() -> Path:
    """$CLAUDE_PAGES_DIR, or ~/claude-pages when it is unset or empty."""
    value = os.environ.get(PAGES_VARIABLE, "")
    return (Path(value).expanduser() if value else Path.home() / PAGES_DEFAULT).resolve()


class Check:
    """record_check.py beside this script: the schema, the cross-checks and, with render_page.py there, the blocks."""

    def __init__(self) -> None:
        self.module = _beside("record_check.py")
        self.schemas = self.module.Schemas(self.module.schema_folder())
        self.renderer = self.module.renderer_beside()
        self.version = str(self.module.schema_version(self.schemas))

    def __call__(self, data: Json, kind: str, name: str) -> tuple[list[str], list[str]]:
        problems, warnings = self.module.check(data, kind, name, self.schemas, self.renderer)
        return list(problems), list(warnings)

    def kind(self, data: Json, name: str) -> str:
        return str(self.module.detect(data, name))


def _beside(name: str) -> ModuleType:
    path = Path(__file__).resolve().parent / name
    spec = importlib.util.spec_from_file_location(path.stem, path) if path.is_file() else None
    if spec is None or spec.loader is None:
        raise CannotRead(f"{name} is not beside {Path(__file__).name}; it checks every record")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------- files


def _read(path: Path) -> Json:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CannotRead(f"{path}: {exc}") from exc


def _write(path: Path, text: str) -> None:
    """Replace path whole: a temporary file beside it, then a rename, so a reader never sees half a file."""
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(text)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


Writes = list[dict[str, str]]


def _save(path: Path, text: str, unwritten: Writes) -> None:
    """Write path whole; when the file system refuses (a shell that may not write files, as in an eval sandbox), keep
    the path and the text in unwritten, so the caller can write them with a file tool."""
    try:
        _write(path, text)
    except OSError as exc:
        unwritten.append({"path": str(path), "content": text, "error": str(exc)})


def _saved(result: dict[str, Any], unwritten: Writes) -> dict[str, Any]:
    """The result with written true, or with ok false, written false and the writes a file tool still has to make."""
    if not unwritten:
        return {**result, "written": True}
    problems = [f"{Path(w['path']).name}: not written ({w['error']})" for w in unwritten]
    return {
        **result,
        "ok": False,
        "written": False,
        "writes": [{"path": w["path"], "content": w["content"]} for w in unwritten],
        "problems": [*problems, "the file system refused: write each of writes (content to path) with a file tool"],
    }


def _dump(data: Json) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def _time(value: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))


def _stamp(now: datetime.datetime) -> str:
    return now.isoformat(timespec="seconds")


def head_commit(path: Path) -> tuple[str | None, str]:
    """The commit a working copy is at (git rev-parse HEAD, with a timeout); None and the reason when git cannot say."""
    try:
        done = subprocess.run(
            ["git", "-C", str(path), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT,
            check=False,
        )
    except FileNotFoundError:
        return None, "git is not installed"
    except subprocess.TimeoutExpired:
        return None, f"git rev-parse took longer than {GIT_TIMEOUT} s"
    except OSError as exc:
        return None, f"git could not run: {exc}"
    commit = done.stdout.strip()
    if done.returncode != 0 or not COMMIT.match(commit):
        said = (done.stderr.strip().splitlines() or ["no commit"])[0]
        return None, f"{path.name or path}: not a git working copy with a commit ({said})"
    return commit, ""


def approved(plan: Json) -> bool:
    """Whether the person approved the plan: its approval point `plan` has the status approved."""
    approvals = plan.get("approvals", []) if isinstance(plan, dict) else []
    return any(isinstance(a, dict) and a.get("point") == "plan" and a.get("status") == "approved" for a in approvals)


def pending_approvals(plan: Json, done_steps: set[str]) -> list[dict[str, Any]]:
    """The plan's pending approvals: each point, the step it follows (from the note process_check.py writes, "After
    step NN"; none for the plan itself), and whether it is due, that step being in the run."""
    pending = []
    for approval in plan.get("approvals", []) if isinstance(plan, dict) else []:
        if not isinstance(approval, dict) or approval.get("status") != "pending":
            continue
        note = approval.get("note", "")
        match = AFTER_STEP.match(str(note))
        after = match.group("step") if match else None
        pending.append(
            {"point": approval.get("point"), "note": note, "after": after, "due": after is None or after in done_steps}
        )
    return pending


def record_files(folder: Path) -> list[Path]:
    """The record files in records/, in step order; anything not named NN-<skill>.json is not a record."""
    records = folder / RECORDS
    return sorted(p for p in records.glob("*.json") if RECORD_FILE.match(p.name)) if records.is_dir() else []


def read_run(folder: Path, check: Check) -> dict[str, Any]:
    """run.json of a run folder, refused when it fails its check."""
    path = folder / RUN_FILE
    if not path.is_file():
        raise CannotRead(f"{folder}: not a run folder (no {RUN_FILE})")
    data = _read(path)
    problems, _ = check(data, "run", RUN_FILE)
    if problems:
        raise Refused([f"{RUN_FILE}: {p}" for p in problems])
    result: dict[str, Any] = data
    return result


def totals(costs: list[Json]) -> tuple[dict[str, Any], list[str]]:
    """The sum of the costs, and the problem when they are priced in more than one currency."""
    currencies = sorted({str(c.get("currency", CURRENCY)) for c in costs})
    total = {
        "tokens": sum(int(c["tokens"]) for c in costs),
        "money": round(sum(float(c["money"]) for c in costs), 6),
        "currency": currencies[0] if len(currencies) == 1 else CURRENCY,
        "minutes": round(sum(float(c["minutes"]) for c in costs), 2),
    }
    problems = (
        [f"cost: the records are priced in {', '.join(currencies)}; a run sums one"] if len(currencies) > 1 else []
    )
    return total, problems


def _earlier(path: Path) -> dict[str, Any]:
    """A record already in the folder, refused when it is no longer readable (status says what is wrong with it)."""
    try:
        data = _read(path)
    except CannotRead:
        data = None
    cost = data.get("cost") if isinstance(data, dict) else None
    numbers = isinstance(cost, dict) and all(
        isinstance(cost.get(k), (int, float)) and not isinstance(cost.get(k), bool)
        for k in ("tokens", "money", "minutes")
    )
    if not isinstance(data, dict) or not numbers:
        raise Refused([f"{RECORDS}/{path.name}: unreadable or without a cost; run status to see what is wrong"])
    result: dict[str, Any] = data
    return result


# ---------------------------------------------------------------------------- the commands


def new_run(
    root: Path,
    repo: str,
    process: str,
    level: str | None,
    profile: Json,
    now: datetime.datetime,
    check: Check,
    git: Path | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Make <root>/<repo>/runs/<run-id>/ with records/ and run.json, status planned, and the commit git names.

    run_id fixes the folder's name (YYYY-MM-DD-HHMM-<process>) for a fixture or a test, so a grader can name a record's
    path; it is refused when that folder exists. Without it the name comes from the clock.
    """
    problems = []
    if not REPO_NAME.match(repo):
        problems.append(f"repo: {repo!r} must be the repository's name, not a path (letters, digits, '.', '_', '-')")
    if not NAME.match(process):
        problems.append(f"process: {process!r} must be a template or skill name, lower-case words joined by '-'")
    if run_id is not None and not re.fullmatch(rf"\d{{4}}-\d{{2}}-\d{{2}}-\d{{4}}-{re.escape(process)}", run_id):
        problems.append(f"id: {run_id!r} must be YYYY-MM-DD-HHMM-{process}")
    if problems:
        raise Refused(problems)
    base = run_id or f"{now:%Y-%m-%d-%H%M}-{process}"
    run: dict[str, Any] = {"schema": check.version, "run": base, "process": process, "repo": repo}
    warnings: list[str] = []
    if git is not None:
        commit, why = head_commit(git)
        if commit:
            run["commit"] = commit
        else:
            warnings.append(f"commit: not recorded, {why}")
    if level:
        run["level"] = level
    run.update(profile=profile, status="planned", started=_stamp(now), records=[], cost=totals([])[0])
    problems, _ = check(run, "run", RUN_FILE)
    if problems:
        raise Refused(problems)
    runs = root / repo / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    for n in range(1, 2 if run_id else MAX_SAME_MINUTE + 1):
        name = base if n == 1 else f"{base}-{n}"
        try:
            (runs / name).mkdir()
        except FileExistsError:
            continue
        break
    else:
        if run_id:
            raise Refused([f"id: {base} exists"])
        raise Refused([f"run: {MAX_SAME_MINUTE} runs of {process} already started at {now:%Y-%m-%d %H:%M}"])
    folder = runs / name
    run["run"] = name
    (folder / RECORDS).mkdir()
    _write(folder / RUN_FILE, _dump(run))
    return {
        "ok": True,
        "run": name,
        "folder": str(folder),
        "run_json": str(folder / RUN_FILE),
        "commit": run.get("commit"),
        "warnings": warnings,
    }


def add_record(folder: Path, source: Path, check: Check, now: datetime.datetime | None = None) -> dict[str, Any]:
    """Check a record or plan, write it as records/NN-<skill>.json and update run.json."""
    now = now or datetime.datetime.now().astimezone()
    run = read_run(folder, check)
    if run["status"] in CLOSED:
        raise Refused([f"run: closed as {run['status']}; it takes no more records"])
    try:
        text = source.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise CannotRead(f"{source}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise Refused([f"record: not JSON: {exc}"]) from exc
    kind = check.kind(data, source.name)
    if kind == "run":
        raise Refused(["record: this is a run.json, not a step record or a plan"])
    named = isinstance(data, dict) and isinstance(data.get("step"), str) and isinstance(data.get("skill"), str)
    name = f"{data['step']}-{data['skill']}.json" if named else source.name
    problems, warnings = check(data, kind, name)
    if problems:
        raise Refused(problems, warnings)

    records = folder / RECORDS
    target = records / name
    in_place = source.resolve() == target.resolve()
    if data["run"] != run["run"]:
        problems.append(f"{kind}.run: {data['run']} is another run; this folder is {run['run']}")
    problems += [
        f"{kind}.{field}: {data[field]} is later than the clock, {_stamp(now)}: read it from the clock with "
        "`date -Iseconds` when the step starts (started) and when it writes the record (ended), never work it out"
        for field in ("started", "ended")
        if _time(data[field]) > now
    ]
    if source.resolve().parent == records.resolve() and not in_place:
        problems.append(f"{kind}: {source.name} lies in {RECORDS}/ under another name than {name}; write it elsewhere")
    others = [p for p in record_files(folder) if p.resolve() != source.resolve()]
    replaced: Path | None = None
    for path in others:
        if path.name[:2] != data["step"]:
            continue
        if kind == "plan" and len(others) == 1 and not approved(_earlier(path)):
            replaced = path  # a plan still waiting for approval, before any step ran: the new plan replaces it
            warnings.append(f"plan: replaces {RECORDS}/{path.name}, which was still waiting for approval")
            continue
        problems.append(f"{kind}.step: step {data['step']} is already in the run, {RECORDS}/{path.name}")
    if replaced is not None:
        others.remove(replaced)
    if in_place and name in run.get("records", []):
        problems.append(f"{kind}: {RECORDS}/{name} is already added")
    for read in data["input"]["reads"]:
        if not (records / read).is_file():
            warnings.append(f"{kind}.input.reads: {read} is not in {RECORDS}/")
    earlier = {p.name: _earlier(p) for p in others}
    plan = next((d for f, d in earlier.items() if f.startswith("00-")), None)
    if kind == "record" and plan is not None and not approved(plan):
        problems.append("record: the plan waits for the person's approval; run_folder.py approve first")
    if kind == "record" and plan is not None and approved(plan):
        for waits in pending_approvals(plan, set()):
            point, after = waits["point"], waits["after"]
            if after is not None and data["step"] > after:
                problems.append(
                    f"record: the {point} approval after step {after} waits for the person;"
                    f" run_folder.py approve --point {point} first"
                )
    if kind == "record" and plan is not None:
        planned = {s.get("step"): s.get("skill") for s in plan.get("steps", []) if isinstance(s, dict)}
        if data["step"] not in planned:
            warnings.append(f"record.step: the plan has no step {data['step']}")
        elif planned[data["step"]] != data["skill"]:
            warnings.append(f"record.skill: the plan gives step {data['step']} to {planned[data['step']]}")
    cost, currency_problems = totals([*(d["cost"] for d in earlier.values()), data["cost"]])
    problems += currency_problems
    if problems:
        raise Refused(problems, warnings)

    run["records"] = sorted({*earlier, name})
    run["cost"] = cost
    run["status"] = RUN_STATUS[data["status"]]
    run.pop("blocked_reason", None)
    run.pop("ended", None)  # a run closed blocked reopens
    if kind == "plan" and run.get("level") != data["level"]["name"]:
        if "level" in run:
            warnings.append(f"run.level: {run['level']} becomes {data['level']['name']}, the level the plan set")
        run["level"] = data["level"]["name"]
    run_problems, _ = check(run, "run", RUN_FILE)
    if run_problems:
        raise Refused([f"{RUN_FILE}: {p}" for p in run_problems], warnings)
    unwritten: Writes = []
    if not in_place:
        _save(target, text, unwritten)
    if replaced is not None and replaced.resolve() != target.resolve():
        try:
            replaced.unlink()
        except OSError as exc:
            warnings.append(f"plan: {RECORDS}/{replaced.name} could not be removed ({exc}); remove it by hand")
    _save(folder / RUN_FILE, _dump(run), unwritten)
    result = {
        "ok": True,
        "kind": kind,
        "record": str(target),
        "run_json": str(folder / RUN_FILE),
        "status": run["status"],
        "records": run["records"],
        "cost": cost,
        "warnings": warnings,
    }
    return _saved(result, unwritten)


def set_cost(
    folder: Path, step: str, tokens: int, money: float | None, minutes: float | None, check: Check
) -> dict[str, Any]:
    """Write what a step spent, as the runner measured it, into its record, and sum run.json's totals again."""
    run = read_run(folder, check)
    if run["status"] in CLOSED:
        raise Refused([f"run: closed as {run['status']}; its records stay as they are"])
    if not re.fullmatch(r"\d{2}", step):
        raise Refused([f"cost: step {step!r} must be the record's two digits"])
    if step == "00":
        raise Refused(["cost: step 00 is the plan; its cost is the planner's, not a step's"])
    if tokens < 0 or (money is not None and money < 0) or (minutes is not None and minutes < 0):
        raise Refused(["cost: tokens, money and minutes are never negative"])
    paths = [p for p in record_files(folder) if p.name[:2] == step]
    if not paths:
        raise Refused([f"cost: no record of step {step} in {RECORDS}/; the step adds its record first"])
    path = paths[-1]
    data = _read(path)
    if not isinstance(data, dict) or not isinstance(data.get("cost"), dict):
        raise Refused([f"{RECORDS}/{path.name}: not a step record with a cost"])
    kind = check.kind(data, path.name)
    before = dict(data["cost"])
    data["cost"]["tokens"] = tokens
    if money is not None:
        data["cost"]["money"] = round(money, 6)
    if minutes is not None:
        data["cost"]["minutes"] = round(minutes, 2)
    problems, warnings = check(data, kind, path.name)
    others = [_earlier(p) for p in record_files(folder) if p != path]
    total, currency_problems = totals([*(d["cost"] for d in others), data["cost"]])
    problems += currency_problems
    if problems:
        raise Refused([f"{RECORDS}/{path.name}: {p}" for p in problems], warnings)
    run["cost"] = total
    run_problems, _ = check(run, "run", RUN_FILE)
    if run_problems:
        raise Refused([f"{RUN_FILE}: {p}" for p in run_problems], warnings)
    unwritten: Writes = []
    _save(path, _dump(data), unwritten)
    _save(folder / RUN_FILE, _dump(run), unwritten)
    result = {"ok": True, "record": str(path), "before": before, "cost": data["cost"], "run_cost": total}
    return _saved({**result, "warnings": warnings}, unwritten)


def set_published(folder: Path, step: str, url: str, check: Check) -> dict[str, Any]:
    """Write the address of the pull request the runner opened into the executor's record (work.pull_request)."""
    run = read_run(folder, check)
    if run["status"] in CLOSED:
        raise Refused([f"run: closed as {run['status']}; its records stay as they are"])
    if not re.fullmatch(r"\d{2}", step) or step == "00":
        raise Refused([f"published: step {step!r} must be the two digits of an executor's record, not the plan"])
    url = url.strip()
    if not URL.match(url):
        raise Refused([f"published: {url!r} is not the pull request's http(s) address"])
    paths = [p for p in record_files(folder) if p.name[:2] == step]
    if not paths:
        raise Refused([f"published: no record of step {step} in {RECORDS}/; the executor adds its record first"])
    path = paths[-1]
    data = _read(path)
    work = data.get("work") if isinstance(data, dict) else None
    if not isinstance(work, dict) or not isinstance(work.get("publish"), dict):
        raise Refused(
            [f"{RECORDS}/{path.name}: no work.publish; only an executor's record holds a pull request for the runner"]
        )
    before = work.get("pull_request")
    if before not in (None, url):
        raise Refused([f"{RECORDS}/{path.name}: work.pull_request is already {before}; a step opens one pull request"])
    work["pull_request"] = url
    problems, warnings = check(data, check.kind(data, path.name), path.name)
    if problems:
        raise Refused([f"{RECORDS}/{path.name}: {p}" for p in problems], warnings)
    unwritten: Writes = []
    _save(path, _dump(data), unwritten)
    return _saved({"ok": True, "record": str(path), "step": step, "pull_request": url, "warnings": warnings}, unwritten)


def approve(folder: Path, by: str, point: str, note: str, now: datetime.datetime, check: Check) -> dict[str, Any]:
    """Mark the first pending approval of a point approved, in the plan, and move the run on."""
    run = read_run(folder, check)
    if run["status"] in CLOSED:
        raise Refused([f"run: closed as {run['status']}; nothing to approve"])
    if not by.strip():
        raise Refused(["approve: --by names who approved"])
    path = next((p for p in record_files(folder) if p.name.startswith("00-")), None)
    if path is None:
        raise Refused(["approve: the run has no plan (records/00-*.json); the planner adds it first"])
    plan = _read(path)
    problems, _ = check(plan, "plan", path.name)
    if problems:
        raise Refused([f"{RECORDS}/{path.name}: {p}" for p in problems])
    pending = next((a for a in plan["approvals"] if a["point"] == point and a["status"] == "pending"), None)
    if pending is None:
        given = [a["status"] for a in plan["approvals"] if a["point"] == point]
        state = f"already {', '.join(given)}" if given else "not in the plan"
        raise Refused([f"approve: the approval point {point} is {state}; nothing pending"])
    pending["status"] = "approved"
    pending["at"] = _stamp(now)
    pending["note"] = " ".join(x for x in (pending.get("note", ""), f"Approved by {by.strip()}.", note.strip()) if x)
    if point == "plan":
        plan["status"] = "done"
    problems, _ = check(plan, "plan", path.name)
    run["status"] = "approved" if point == "plan" else "running"
    run.pop("blocked_reason", None)
    run.pop("ended", None)  # a run closed blocked reopens
    run_problems, _ = check(run, "run", RUN_FILE)
    problems += [f"{RUN_FILE}: {p}" for p in run_problems]
    if problems:
        raise Refused(problems)
    unwritten: Writes = []
    _save(path, _dump(plan), unwritten)
    _save(folder / RUN_FILE, _dump(run), unwritten)
    result = {"ok": True, "run": run["run"], "point": point, "plan": str(path), "status": run["status"]}
    return _saved({**result, "at": pending["at"]}, unwritten)


def _digest(good: list[tuple[str, str, Json]], approvals: list[dict[str, Any]], complete: bool) -> dict[str, Any]:
    """The checked step results in record order and the evidence the person needs at a stop."""
    steps = []
    locations = []
    for name, kind, data in good:
        if kind != "record":
            continue
        steps.append(
            {
                "step": data["step"],
                "skill": data["skill"],
                "status": data["status"],
                "verdict": data["verdict"]["text"],
                "record": f"{RECORDS}/{name}",
                "high": [finding for finding in data["findings"] if finding["severity"] == "high"],
                "open": data["open"],
            }
        )
        if work := data.get("work"):
            done = "rolled back" if work.get("rolled_back") else f"{len(work['files'])} file(s) changed"
            locations.append(f"{work['branch']} ({done})")
    if locations:
        changes = f"The checkout is unchanged; executor work is only on {', '.join(dict.fromkeys(locations))}."
    else:
        changes = "No step recorded a change to the repository." if complete else "Repository changes unverified."
    return {
        "steps": steps,
        "approvals": approvals,
        "changes": f"{changes} The run wrote only to its run folder.",
    }


def _handoff(
    folder: Path, run: Json, good: list[tuple[str, str, Json]], waiting: list[str], names: set[str], complete: bool
) -> dict[str, str]:
    """What this run published, and who takes over, from checked records including a block that add could not save."""
    plans = [data for name, kind, data in good if kind == "plan" and name in names]
    plan = plans[0] if len(plans) == 1 else None
    merge_states = [a["status"] for a in plan["approvals"] if a["point"] == "merge"] if plan else []
    # Before authorization the runner cannot publish. After it, a missing URL could be an interrupted publication.
    work_records = [(name, data["work"]) for name, _, data in good if "work" in data]
    proposed = any("publish" in work and not work.get("pull_request") for _, work in work_records)
    before_publish = plan is not None and "approved" not in merge_states and (bool(merge_states) or not proposed)
    receipts = [(name, work) for name, work in work_records if work.get("pull_request")]
    pushed = opened = merged = "no" if complete and before_publish and not receipts else "unverified"
    verified = [work for name, work in receipts if name in names and URL.fullmatch(work["pull_request"])]
    if verified:
        opened = "yes (" + ", ".join(dict.fromkeys(work["pull_request"] for work in verified)) + ")"
        if any("publish" in work for work in verified):  # published writes the URL after the commands succeed
            pushed = "yes"
    publication = f"Pushed: {pushed}. Pull request opened: {opened}. Merged: {merged}."
    if "pending" in merge_states and run.get("status") not in CLOSED:
        publication += " The pull request waits for the person's merge approval."
    elif proposed and not merge_states and run.get("status") not in CLOSED:
        publication += " Opening the pull request requires the person's merge approval (unverified)."
    result = {"publication": publication}
    if run.get("status") in CLOSED:
        return result
    reason = run.get("blocked_reason")
    blockers = [reason] if run.get("status") == "blocked" and isinstance(reason, str) else []
    for name, _, data in good:
        if name in waiting and data["status"] == "blocked":
            reason = " ".join([data.get("verdict", {}).get("text", ""), *data["open"]]).strip() or "unverified"
            blockers.append(f"Step {data['step']} ({data['skill']}): {reason}")
    if blockers or run.get("status") == "blocked":
        result.update(
            blocker="\n".join(blockers) or "Blocking step and reason: unverified.",
            next=f"/workflows:plan {shlex.quote(str(folder.resolve()))}",
            decision=(
                "The run went back to the planner, which proposes a follow-up run; nothing more runs until your yes."
            ),
        )
    return result


def _reply(folder: Path, digest: dict[str, Any], handoff: dict[str, str]) -> str:
    """Render the checked facts once so each runner can pass on the same complete account."""
    rows = []
    findings = []
    items: list[str] = []
    for step in digest["steps"]:
        cells = (
            re.sub(r"\r\n?|\n", " ", step[k]).replace("|", r"\|")
            for k in ("step", "skill", "status", "verdict", "record")
        )
        rows.append("| " + " | ".join(cells) + " |")
        label = f"Step {step['step']} ({step['skill']})"
        for finding in step["high"]:
            where = finding["where"]
            place = where.get("file", where.get("document"))
            if "line" in where:
                place = f"{place}:{where['line']}"
            title = finding["title"].removesuffix(".")
            findings.append(f"- {label}: {title}. {finding['evidence']} ({place})")
        items.extend(f"- {label}: {item}" for item in step["open"])

    paragraphs = []
    if "blocker" in handoff:
        paragraphs.extend([f"Blocked: {handoff['blocker']}", f"Next: `{handoff['next']}`", handoff["decision"]])
    paragraphs.extend([handoff["publication"], digest["changes"]])
    approvals = [f"- {a['point']}: {a['note']}" for a in digest["approvals"] if a["due"]]
    if approvals:
        paragraphs.append("### Waiting for your approval\n\n" + "\n".join(approvals))
    if rows:
        paragraphs.append(
            "\n".join(["| Step | Skill | Status | Verdict | Record |", "| --- | --- | --- | --- | --- |", *rows])
        )
    for heading, bullets in (("High findings", findings), ("Open", items)):
        if bullets:
            paragraphs.append(f"### {heading}\n\n" + "\n".join(bullets))
    paragraphs.append(f"Summary: `{folder.resolve() / 'summary.md'}`")
    return "\n\n".join(paragraphs)


def run_status(folder: Path, check: Check, saved: Json = None) -> dict[str, Any]:
    """Where the run stands, from its records, each checked again; `saved` stands in for a run.json that could not
    be written, so the reply still carries the hand-back."""
    path = folder / RUN_FILE
    if not path.is_file():
        raise CannotRead(f"{folder}: not a run folder (no {RUN_FILE})")
    run = _read(path) if saved is None else saved
    problems = [f"{RUN_FILE}: {p}" for p in check(run, "run", RUN_FILE)[0]]
    run = run if isinstance(run, dict) else {}
    entries: list[dict[str, Any]] = []
    good: list[tuple[str, str, Json]] = []  # (file, kind, data) of the records that pass
    for record in record_files(folder):
        entry: dict[str, Any] = {"file": record.name}
        try:
            data = json.loads(record.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            errs, kind = [f"not JSON: {exc}"], "record"
        else:
            kind = check.kind(data, record.name)
            errs = ["a run.json, not a step record or a plan"] if kind == "run" else check(data, kind, record.name)[0]
            if not errs and data["run"] != run.get("run"):
                errs = [f"{kind}.run: {data['run']} is another run"]
        entry.update(kind=kind, valid=not errs)
        if errs:
            problems += [f"{RECORDS}/{record.name}: {e}" for e in errs]
        else:
            verdict = data.get("verdict")
            entry.update(step=data["step"], skill=data["skill"], status=data["status"], ended=data["ended"])
            entry["verdict"] = {"tone": verdict.get("tone", "info"), "text": verdict["text"]} if verdict else None
            if work := data.get("work"):
                entry.update(publish="publish" in work, pull_request=work.get("pull_request", ""))
            good.append((record.name, kind, data))
        entries.append(entry)

    last = good[-1] if good else None
    plan = next((d for _, k, d in good if k == "plan"), None)
    done_steps = {d["step"] for _, _, d in good}
    later_skills: dict[str, str] = {}  # skill -> its highest step
    for _, _, data in good:
        later_skills[data["skill"]] = data["step"]
    waiting = [f for f, _, d in good if d["status"] in WAITING and later_skills[d["skill"]] == d["step"]]
    cost, currency_problems = totals([d["cost"] for _, _, d in good])
    problems += currency_problems
    registered = run.get("records")
    names = {name for name in registered if isinstance(name, str)} if isinstance(registered, list) else set()
    valid_names = {name for name, _, _ in good}
    complete = not problems and names <= valid_names
    approvals = pending_approvals(plan, done_steps)
    digest = _digest(good, approvals, complete)
    handoff = _handoff(folder, run, good, waiting, names, complete)
    return {
        "ok": not problems,
        "run": run.get("run", folder.name),
        "folder": str(folder),
        "repo": run.get("repo"),
        "process": run.get("process"),
        "level": run.get("level"),
        "status": run.get("status"),
        "started": run.get("started"),
        "ended": run.get("ended"),
        "records": entries,
        "last": {"file": last[0], "step": last[2]["step"], "skill": last[2]["skill"], "status": last[2]["status"]}
        if last
        else None,
        "next": {**last[2]["next"], "from": last[0]} if last and "next" in last[2] else None,
        "remaining": [s for s in plan["steps"] if f"{s['step']}-{s['skill']}.json" not in valid_names] if plan else [],
        "waiting": waiting,
        "handoff": handoff,
        "digest": digest,
        "reply": _reply(folder, digest, handoff),
        "approvals": approvals,
        "open": [{"file": f, "item": item} for f, _, d in good for item in d["open"]],
        "cost": cost,
        "estimate": plan.get("estimate") if plan else None,
        "problems": problems,
    }


def _check_done(run: Json, state: dict[str, Any]) -> None:
    """Refuse done while an approved step has no finished record. A run of one skill has no plan and nothing to miss."""
    plans = [name for name in run.get("records", []) if name.startswith("00-")]
    if not any(r["file"].startswith("00-") for r in state["records"]):
        if plans:
            raise Refused([f"run: {', '.join(plans)} is in run.json but not in {RECORDS}/; put the plan back first"])
        return
    problems = list(state["problems"])
    if points := [a["point"] for a in state["approvals"]]:
        problems.append(
            f"run: the {', '.join(points)} approval waits for the person; approve it first, or leave the run open"
        )
    unfinished = [f"{s['step']} {s['skill']} (no valid record)" for s in state["remaining"]]
    unfinished.extend(
        f"{r['step']} {r['skill']} ({r['status']})"
        for r in state["records"]
        if r["kind"] == "record" and r["file"] in state["waiting"]
    )
    if unfinished:
        problems.append(
            f"run: unfinished steps: {', '.join(sorted(unfinished))}. Run them, close as blocked with --reason,"
            " or take the plan back to the planner."
        )
    if problems:
        raise Refused(problems)


def close_run(
    folder: Path, status: str, now: datetime.datetime, check: Check, reason: str | None = None
) -> dict[str, Any]:
    """Set the run's final status and its end time."""
    run = read_run(folder, check)
    if run["status"] in CLOSED:
        raise Refused([f"run: already closed as {run['status']}"])
    run["status"] = status
    if reason is not None:
        if status != "blocked" or not reason.strip():
            raise Refused(["close: --reason describes the blocking step and reason for --status blocked"])
        run["blocked_reason"] = reason.strip()
    elif status != "blocked":
        run.pop("blocked_reason", None)
    run["ended"] = _stamp(now)
    problems, _ = check(run, "run", RUN_FILE)
    if problems:
        raise Refused([f"{RUN_FILE}: {p}" for p in problems])
    state = run_status(folder, check, run)
    if status == "done":
        _check_done(run, state)
    path = folder / RUN_FILE
    result: dict[str, Any] = {
        "ok": True,
        "run": run["run"],
        "status": status,
        "ended": run["ended"],
        "run_json": str(path),
    }
    unwritten: Writes = []
    _save(path, _dump(run), unwritten)
    return _saved({**result, "handoff": state["handoff"], "reply": state["reply"]}, unwritten)


def list_runs(root: Path, repo: str, check: Check) -> dict[str, Any]:
    """The runs of a repository, newest first; a run whose run.json fails its check is listed with its problems."""
    if not REPO_NAME.match(repo):
        raise Refused([f"repo: {repo!r} must be the repository's name, not a path"])
    runs = root / repo / "runs"
    found: list[tuple[float, str, dict[str, Any]]] = []
    for folder in sorted(runs.iterdir()) if runs.is_dir() else []:
        if not (folder / RUN_FILE).is_file():
            continue
        entry: dict[str, Any] = {"run": folder.name, "folder": str(folder)}
        try:
            data = _read(folder / RUN_FILE)
        except CannotRead as exc:
            data, problems = {}, [str(exc)]
        else:
            problems = check(data, "run", RUN_FILE)[0]
        data = data if isinstance(data, dict) else {}
        for key in ("run", "process", "level", "status", "started", "ended"):
            if key in data:
                entry[key] = data[key]
        entry["records"] = len(record_files(folder))
        if problems:
            entry["problems"] = problems
        try:
            when = _time(str(data["started"])).timestamp()
        except (KeyError, ValueError):
            when = 0.0
        found.append((when, folder.name, entry))
    found.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return {"repo": repo, "runs_folder": str(runs), "runs": [entry for _, _, entry in found]}


def _pull_requests(folder: Path) -> list[str]:
    """The addresses of the pull requests a run opened, from its executors' records, in step order."""
    found: list[str] = []
    for path in record_files(folder):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        work = data.get("work") if isinstance(data, dict) else None
        url = work.get("pull_request") if isinstance(work, dict) else None
        if isinstance(url, str) and URL.fullmatch(url) and url not in found:
            found.append(url)
    return found


def _tidy_one(folder: Path, cutoff: datetime.datetime, now: datetime.datetime, check: Check, *, dry_run: bool) -> Json:
    """One run reduced to its output when it is closed and ended before cutoff; None when it is left as it is."""
    data = _read(folder / RUN_FILE)
    if check(data, "run", RUN_FILE)[0] or data["status"] not in CLOSED or "tidied" in data or "ended" not in data:
        return None
    if _time(data["ended"]) > cutoff:
        return None
    pull_requests = _pull_requests(folder)
    trail = [name for name in TRAIL_FILES if (folder / name).is_file()]
    if pull_requests and (folder / REPORT_FILE).is_file():
        trail.append(REPORT_FILE)  # the pull request is the output; its description carries the report
    if (folder / RECORDS).is_dir():
        trail.insert(0, f"{RECORDS}/")
    data["tidied"] = _stamp(now)
    if pull_requests:
        data["pull_requests"] = pull_requests
    problems, _ = check(data, "run", RUN_FILE)
    if problems:
        raise Refused([f"{folder.name}/{RUN_FILE}: {p}" for p in problems])
    if not dry_run:
        _write(folder / RUN_FILE, _dump(data))  # first, so a run whose records are gone still says why
        for name in trail:
            path = folder / name.rstrip("/")
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    kept = sorted(p.name + ("/" if p.is_dir() else "") for p in folder.iterdir()) if not dry_run else None
    return {"run": folder.name, "removed": trail, "pull_requests": pull_requests, "kept": kept}


def tidy_runs(
    root: Path, repo: str | None, days: int, now: datetime.datetime, check: Check, *, dry_run: bool = False
) -> dict[str, Any]:
    """Reduce the runs closed done or cancelled more than `days` ago to their output: run.json, summary.md and, when
    no pull request carries the work, report.md. The records, the gates and the rest of the trail go."""
    if days < 0:
        raise Refused(["tidy: --days is zero or more"])
    if repo is not None and not REPO_NAME.match(repo):
        raise Refused([f"repo: {repo!r} must be the repository's name, not a path"])
    repos = [repo] if repo else sorted(p.name for p in root.iterdir() if (p / "runs").is_dir()) if root.is_dir() else []
    cutoff = now - datetime.timedelta(days=days)
    tidied: list[Json] = []
    problems: list[str] = []
    left = 0
    for name in repos:
        runs = root / name / "runs"
        for folder in sorted(runs.iterdir()) if runs.is_dir() else []:
            if not (folder / RUN_FILE).is_file():
                continue
            try:
                entry = _tidy_one(folder, cutoff, now, check, dry_run=dry_run)
            except (CannotRead, Refused, OSError) as exc:
                problems.append(f"{name}/{folder.name}: {exc}")
                continue
            if entry is None:
                left += 1
            else:
                tidied.append({"repo": name, **entry})
    return {
        "ok": not problems,
        "dry_run": dry_run,
        "days": days,
        "tidied": tidied,
        "left": left,
        "problems": problems,
    }


def _profile(path: Path | None) -> Json:
    """run.json's profile: from what profile.py printed, from {"name", "settings"}, or the name default alone."""
    if path is None:
        return {"name": "default"}
    data = _read(path)
    if isinstance(data, dict) and "name" in data and "profile" in data:
        return {"name": data["name"], "settings": data["profile"]}
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new", help="make a run folder with run.json, status planned")
    new.add_argument("repo", help="the repository's name, the folder under $CLAUDE_PAGES_DIR")
    new.add_argument("process", help="the process template, or the skill for a run of one skill")
    new.add_argument("--level", choices=LEVELS, help="the level the run works at")
    new.add_argument("--profile-json", type=Path, metavar="FILE", help="the profile as profile.py printed it")
    new.add_argument("--git", type=Path, metavar="PATH", help="the repository's working copy: record its commit")
    new.add_argument(
        "--id",
        dest="run_id",
        metavar="RUN_ID",
        help="a fixed run id, YYYY-MM-DD-HHMM-<process>, for a fixture or a test",
    )
    add = commands.add_parser("add", help="check a record or the plan and add it to the run")
    add.add_argument("folder", type=Path, help="the run folder")
    add.add_argument("record", type=Path, help="the record or plan JSON")
    spent = commands.add_parser("cost", help="write what a step spent, as the runner measured it, into its record")
    spent.add_argument("folder", type=Path, help="the run folder")
    spent.add_argument("step", help="the step's two digits")
    spent.add_argument("--tokens", type=int, required=True, help="the subagent's total tokens, from its Agent result")
    spent.add_argument("--money", type=float, help="what the step cost, when the runner knows it")
    spent.add_argument("--minutes", type=float, help="how long the step ran, when the runner measured it")
    opened = commands.add_parser("published", help="write the address of the pull request the runner opened")
    opened.add_argument("folder", type=Path, help="the run folder")
    opened.add_argument("step", help="the executor's step, two digits")
    opened.add_argument("--url", required=True, help="the pull request's address, as gh pr create printed it")
    approval = commands.add_parser("approve", help="record the person's yes at an approval point of the plan")
    approval.add_argument("folder", type=Path, help="the run folder")
    approval.add_argument("--by", required=True, help="who approved: the person, by name or role")
    approval.add_argument("--point", choices=POINTS, default="plan", help="the approval point (default: plan)")
    approval.add_argument("--note", default="", help="what the person said with the yes")
    status = commands.add_parser("status", help="where the run stands, from its records")
    status.add_argument("folder", type=Path, help="the run folder")
    reply = commands.add_parser("reply", help="print the run's reply as plain Markdown")
    reply.add_argument("folder", type=Path, help="the run folder")
    close = commands.add_parser("close", help="set the run's final status")
    close.add_argument("folder", type=Path, help="the run folder")
    close.add_argument("--status", required=True, choices=FINAL)
    close.add_argument("--reason", help="the step and reason when the runner blocks outside a step record")
    listing = commands.add_parser("list", help="the runs of a repository, newest first")
    listing.add_argument("repo", help="the repository's name")
    tidy = commands.add_parser("tidy", help="reduce the closed runs to their output once they are old enough")
    tidy.add_argument("repo", nargs="?", help="the repository's name; every repository with --all")
    tidy.add_argument("--all", action="store_true", help="every repository under $CLAUDE_PAGES_DIR")
    tidy.add_argument("--days", type=int, default=TIDY_DAYS, help=f"days after the run closed (default {TIDY_DAYS})")
    tidy.add_argument("--dry-run", action="store_true", help="say what would go and change nothing")
    args = parser.parse_args(argv)
    if args.command == "tidy" and (args.repo is None) == (not args.all):
        parser.error("tidy takes a repository's name or --all, not both")
    now = datetime.datetime.now().astimezone()
    try:
        check = Check()
        if args.command == "new":
            profile = _profile(args.profile_json)
            result = new_run(
                pages_dir(), args.repo, args.process, args.level, profile, now, check, args.git, args.run_id
            )
        elif args.command == "add":
            result = add_record(args.folder, args.record, check, now)
        elif args.command == "cost":
            result = set_cost(args.folder, args.step, args.tokens, args.money, args.minutes, check)
        elif args.command == "published":
            result = set_published(args.folder, args.step, args.url, check)
        elif args.command == "approve":
            result = approve(args.folder, args.by, args.point, args.note, now, check)
        elif args.command in ("status", "reply"):
            result = run_status(args.folder, check)
        elif args.command == "close":
            result = close_run(args.folder, args.status, now, check, args.reason)
        elif args.command == "tidy":
            result = tidy_runs(pages_dir(), args.repo, args.days, now, check, dry_run=args.dry_run)
        else:
            result = list_runs(pages_dir(), args.repo, check)
    except Refused as exc:
        print(
            json.dumps({"ok": False, "problems": exc.problems, "warnings": exc.warnings}, ensure_ascii=False, indent=2)
        )
        return 1
    except (CannotRead, OSError) as exc:
        print(f"run_folder: {exc}", file=sys.stderr)
        return 2
    print(result["reply"] if args.command == "reply" else json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
