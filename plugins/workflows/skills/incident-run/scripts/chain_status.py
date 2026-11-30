#!/usr/bin/env python3
"""Where a chain of skills stands in one pages folder: each step's newest page, date, verdict, findings and open items.

Usage:
    python3 chain_status.py --folder DIR --steps codebase-map,code-audit,... [--since YYYY-MM-DD]
    python3 chain_status.py --run RUN_FOLDER [--steps codebase-map,code-audit,...] [--since YYYY-MM-DD]

JSON on stdout; read-only; standard library only. A page is <skill>-<YYYY-MM-DD>.json in the folder and the newest
wins. Each page is checked with the render_page.py beside this script, so a page that would not render is reported,
not trusted. A page older than --since is stale, which counts as missing. Exit 2 when the folder does not exist.
A step whose skill writes step records instead of a page (record-format.md, "Moving a skill to records") has no page:
for it the newest record of that skill in the folder's runs, runs/<run-id>/records/NN-<skill>.json, stands in, read
as with --run below and listed as the step's `record`. When a skill has both, an old page from before it moved and a
record, the newer wins by its day, and on the same day the record.

With --run, the steps are read from a run folder's step records instead (ADRs 0012, 0019): records/NN-<skill>.json,
the highest step of a skill winning, so a step run again counts once. The steps default to the plan's
(records/00-plan.json), else to the records in the folder. A record is checked with the record_check.py beside this
script when it is there (`checked`); its date is the day it ended; its open items are its own `open`. A record that is
blocked or needs approval is `waiting`, and the run is done when no step is missing or waiting. Exit 2 when the folder
has no run.json.

Single source: shared/chain_status.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

NAME = re.compile(r"^(?P<skill>.+)-(?P<date>\d{4}-\d{2}-\d{2})\.json$")
RECORD = re.compile(r"^(?P<step>\d{2})-(?P<skill>.+)\.json$")
SEVERITIES = ("high", "medium", "low", "info")
WAITING = ("blocked", "needs-approval")
# What this script reads from a record when record_check.py is not beside it to check the whole record.
RECORD_FIELDS = ("run", "step", "skill", "ended", "findings", "open", "verdict", "status")


def renderer() -> Any:
    """The render_page.py beside this script, for its validate()."""
    path = Path(__file__).resolve().parent / "render_page.py"
    spec = importlib.util.spec_from_file_location("render_page", path)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def newest(folder: Path, skill: str) -> Path | None:
    """The newest page of a skill in the folder, by the date in its name, then by modification time."""
    pages = []
    for path in folder.glob(f"{skill}-????-??-??.json"):
        match = NAME.match(path.name)
        if match and match.group("skill") == skill:
            pages.append((match.group("date"), path.stat().st_mtime, path))
    return max(pages)[2] if pages else None


def count(items: list[dict[str, Any]]) -> dict[str, int]:
    """Findings by severity, and the high ones still open (a finding without a status is open)."""
    counts = dict.fromkeys(SEVERITIES, 0)
    counts["open_high"] = 0
    for item in items:
        counts[item["severity"]] += 1
        if item["severity"] == "high" and item.get("status", "open") == "open":
            counts["open_high"] += 1
    return counts


def findings(page: dict[str, Any]) -> dict[str, int]:
    items = [
        item
        for section in page.get("sections", [])
        for block in section.get("blocks", [])
        if block.get("type") == "findings"
        for item in block.get("items", [])
    ]
    return count(items)


def describe(path: Path, since: str | None, render: Any) -> dict[str, Any]:
    match = NAME.match(path.name)
    out: dict[str, Any] = {
        "page": str(path),
        "file": path.name,
        "date": match.group("date") if match else "",
        "html": path.with_suffix(".html").is_file(),
        "note": path.with_suffix(".md").is_file(),
    }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        out.update(valid=False, problems=[str(exc)], stale=False)
        return out
    problems = render.validate(data)
    out["valid"] = not problems
    out["problems"] = problems[:5]
    if problems:
        out["stale"] = False
        return out
    meta = data.get("meta", {})
    if isinstance(meta.get("date"), str):
        out["date"] = meta["date"]
    out["title"] = data["title"]
    verdict = data.get("verdict")
    out["verdict"] = {"tone": verdict.get("tone", "info"), "text": verdict["text"]} if verdict else None
    out["findings"] = findings(data)
    facts = data.get("facts") if isinstance(data.get("facts"), dict) else {}
    out["open"] = [item for item in facts.get("open", []) if isinstance(item, str)]
    out["stale"] = bool(since and out["date"] < since)
    return out


def newest_record(folder: Path, skill: str) -> tuple[Path, str, str] | None:
    """The newest record of a skill in the runs of a pages folder, by the time it ended: its path, run id and day."""
    found: list[tuple[str, str, Path, str]] = []
    for path in folder.glob(f"runs/*/records/??-{skill}.json"):
        match = RECORD.match(path.name)
        if not match or match.group("skill") != skill or match.group("step") == "00":
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            run = json.loads((path.parent.parent / "run.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data, run = {}, {}
        ended = str(data.get("ended", "")) if isinstance(data, dict) else ""
        run_id = str(run.get("run", "")) if isinstance(run, dict) else ""
        found.append((ended, path.parent.parent.name, path, run_id))
    if not found:
        return None
    ended, _, path, run_id = max(found)
    return path, run_id, ended[:10]


def newer(page: Path | None, record: tuple[Path, str, str] | None) -> tuple[Path | None, tuple[Path, str, str] | None]:
    """Of a skill's newest page and newest record, the one to read: the later day, the record on the same day."""
    if page is None or record is None:
        return page, record
    match = NAME.match(page.name)
    return (page, None) if match and match.group("date") > record[2] else (None, record)


def status(folder: Path, steps: list[str], since: str | None) -> dict[str, Any]:
    render = renderer()
    checker: Checker | None = None
    result: list[dict[str, Any]] = []
    for skill in steps:
        page, record = newer(newest(folder, skill), newest_record(folder, skill))
        entry: dict[str, Any] = {"skill": skill}
        if page is not None:
            entry.update(describe(page, since, render))
        elif record is not None:
            checker = checker or record_checker()
            entry.update(page=None, **describe_record(record[0], record[1], since, checker))
        else:
            entry.update(page=None, valid=False, stale=False)
        result.append(entry)
    missing = [
        e["skill"] for e in result if (e.get("page") is None and not e.get("record")) or not e["valid"] or e["stale"]
    ]
    bad = [e["skill"] for e in result if e.get("verdict") and e["verdict"]["tone"] == "bad"]
    return {"folder": str(folder), "since": since, "steps": result, "missing": missing, "bad": bad, "done": not missing}


# ---------------------------------------------------------------------------- a run folder's records


Checker = Callable[[Any, str], list[str]]


def record_checker() -> Checker | None:
    """A record's full check by the record_check.py beside this script; None where it was not copied."""
    path = Path(__file__).resolve().parent / "record_check.py"
    spec = importlib.util.spec_from_file_location("record_check", path) if path.is_file() else None
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    schemas = module.Schemas(module.schema_folder())
    blocks = module.renderer_beside()

    def check(data: Any, name: str) -> list[str]:
        return [str(p) for p in module.check(data, "record", name, schemas, blocks)[0]]

    return check


def check_record(data: Any, name: str, checker: Checker | None) -> list[str]:
    if checker is not None:
        return checker(data, name)
    if not isinstance(data, dict):
        return ["not a step record"]
    return [f"record.{key}: missing" for key in RECORD_FIELDS if key not in data]


def describe_record(path: Path, run_id: str, since: str | None, checker: Checker | None) -> dict[str, Any]:
    match = RECORD.match(path.name)
    out: dict[str, Any] = {"record": str(path), "file": path.name, "step": match.group("step") if match else ""}
    out["checked"] = checker is not None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        out.update(valid=False, problems=[str(exc)], stale=False)
        return out
    problems = check_record(data, path.name, checker)
    if not problems and data["run"] != run_id:
        problems = [f"record.run: {data['run']} is another run"]
    out["valid"] = not problems
    out["problems"] = problems[:5]
    if problems:
        out["stale"] = False
        return out
    out["date"] = str(data["ended"])[:10]
    out["status"] = data["status"]
    verdict = data["verdict"]
    out["verdict"] = {"tone": verdict.get("tone", "info"), "text": verdict["text"]}
    out["findings"] = count([item for item in data["findings"] if isinstance(item, dict)])
    out["open"] = [item for item in data["open"] if isinstance(item, str)]
    out["next"] = data.get("next")
    out["stale"] = bool(since and out["date"] < since)
    return out


def run_status(folder: Path, steps: list[str] | None, since: str | None) -> dict[str, Any]:
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    run_id = str(run.get("run", "")) if isinstance(run, dict) else ""
    records = folder / "records"
    files = sorted(p for p in records.glob("??-*.json") if RECORD.match(p.name)) if records.is_dir() else []
    by_skill: dict[str, Path] = {}  # the highest step of each skill, the plan left out
    for path in files:
        match = RECORD.match(path.name)
        if match and match.group("step") != "00":
            by_skill[match.group("skill")] = path
    if steps is None:
        plan = next((p for p in files if p.name.startswith("00-")), None)
        planned = json.loads(plan.read_text(encoding="utf-8")).get("steps") if plan else None
        if isinstance(planned, list):
            steps = [str(s["skill"]) for s in planned if isinstance(s, dict) and "skill" in s]
        else:
            steps = list(by_skill)
    checker = record_checker()
    result: list[dict[str, Any]] = []
    for skill in steps:
        entry: dict[str, Any] = {"skill": skill}
        if skill in by_skill:
            entry.update(describe_record(by_skill[skill], run_id, since, checker))
        else:
            entry.update(record=None, valid=False, stale=False)
        result.append(entry)
    missing = [e["skill"] for e in result if e["record"] is None or not e["valid"] or e["stale"]]
    bad = [e["skill"] for e in result if e.get("verdict") and e["verdict"]["tone"] == "bad"]
    waiting = [e["skill"] for e in result if e.get("status") in WAITING]
    return {
        "folder": str(folder),
        "run": run_id,
        "since": since,
        "steps": result,
        "missing": missing,
        "bad": bad,
        "waiting": waiting,
        "done": not missing and not waiting,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--folder", type=Path, help="the pages folder of one repository or project")
    where.add_argument("--run", type=Path, help="a run folder: read its step records instead of pages")
    parser.add_argument("--steps", help="the skills of the chain, in order, comma-separated (with --run: the plan's)")
    parser.add_argument("--since", help="a page or record dated before this YYYY-MM-DD is stale")
    args = parser.parse_args(argv)
    steps = [s.strip() for s in args.steps.split(",") if s.strip()] if args.steps else None
    if args.run is not None:
        if not (args.run / "run.json").is_file():
            print(f"{args.run}: not a run folder (no run.json)", file=sys.stderr)
            return 2
        try:
            result = run_status(args.run, steps, args.since)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"{args.run}: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    if steps is None:
        parser.error("--steps is required with --folder")
    if not args.folder.is_dir():
        print(f"{args.folder}: not a folder", file=sys.stderr)
        return 2
    print(json.dumps(status(args.folder, steps, args.since), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
