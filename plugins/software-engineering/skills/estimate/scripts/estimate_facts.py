#!/usr/bin/env python3
"""Give each task a range of days with its basis: the size of what it touches, the history of similar changes, and
the unknowns, with what the data cannot say marked.

Usage: python3 estimate_facts.py REPO --plan PLAN.json [--prs PRS.json] [--months N]
       python3 estimate_facts.py REPO --task KEY=PATH[,PATH...] [--task ...] [--prs PRS.json] [--months N]

The tasks come from a work-item plan (ticket-split's, work-items-schema.json: each task's "What it touches", read by
boundary.py beside this script, with `(new)` and "read, not changed" marks) or from --task. Read-only, standard
library only, JSON on stdout; every git call has a timeout, and nothing goes online.

- Size: per path its kind (code, test, doc, other), lines now, the tests that name it, its contract surfaces
  (boundary.py) and how many modules import it (code_graph.py beside this script, when it is there). A path only read
  counts for context, not for size. The size table of references/ranges.md gives the range by what the task changes:
  documents only, tests only, one or two code files, three to five, six or more.
- History: the changes of the --months (default 24) before the last commit, and how long each took from its first
  commit to its merge: a merge commit (its branch's first author date to the merge), a commit whose author date and
  commit date differ (a rebase or cherry-pick keeps the author date), or a pull request from a saved export, --prs,
  the JSON of `gh pr list --state merged --json number,title,createdAt,mergedAt,files,commits`. A commit
  whose two dates are equal says nothing about how long it took. Similar changes share a file with the task, else a
  folder; with three or more known durations the range is their middle half (25th to 75th percentile), in days.
- Unknowns widen the high end by half each: a changed code file no test names, a new code file, a contract surface in
  a changed code file, a changed module three or more modules import.
- `cannot_say` lists what the data cannot tell: how long a change took when no duration is known, who does the work,
  waiting for review, a decision or another team, and pull requests when no export was given.

Exit 0, or 2 on a usage error or an unreadable file.
"""

from __future__ import annotations

import argparse
import datetime
import importlib.util
import json
import statistics
import subprocess
import sys
from pathlib import Path, PurePosixPath
from types import ModuleType
from typing import Any

GIT_TIMEOUT = 60
MAX_MERGES = 300
DOC_SUFFIXES = {".md", ".rst", ".txt", ".adoc"}
CODE_SUFFIXES = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".cs",
    ".java",
    ".kt",
    ".go",
    ".rb",
    ".php",
    ".sql",
}
SIZE_TABLE: list[tuple[str, float, float]] = [
    ("documents only", 0.25, 0.5),
    ("tests only", 0.5, 1.0),
    ("one or two code files", 1.0, 2.0),
    ("three to five code files", 2.0, 4.0),
    ("six or more code files", 4.0, 8.0),
]
WIDEN = 0.5
FAN_IN = 3
KNOWN_MINIMUM = 3


class UsageError(Exception):
    pass


def sibling(name: str) -> ModuleType | None:
    """NAME.py beside this script, or None when it is not there."""
    path = Path(__file__).resolve().parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"estimate_facts_{name}", path) if path.is_file() else None
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def need(name: str) -> ModuleType:
    module = sibling(name)
    if module is None:
        raise UsageError(f"{name}.py is not beside estimate_facts.py; run tools/sync_shared.py")
    return module


def git(repo: Path, *args: str) -> str:
    try:
        done = subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=GIT_TIMEOUT, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout if done.returncode == 0 else ""


def when(text: str) -> datetime.datetime | None:
    try:
        return datetime.datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except ValueError:
        return None


def kind_of(path: str, boundary: ModuleType) -> str:
    suffix = PurePosixPath(path).suffix.lower()
    if boundary.is_test(path):
        return "test"
    if suffix in DOC_SUFFIXES:
        return "doc"
    return "code" if suffix in CODE_SUFFIXES else "other"


# ---------------------------------------------------------------------------- history


def commits(repo: Path, months: int) -> list[dict[str, Any]]:
    """Every commit of the window before HEAD: hash, author and commit dates, parents, and files with lines changed."""
    head = when(git(repo, "log", "-1", "--format=%cI"))
    if head is None:
        return []
    since = (head - datetime.timedelta(days=round(months * 30.44))).isoformat()
    out = git(repo, "log", f"--since={since}", "--format=\x1e%H\x1f%aI\x1f%cI\x1f%P", "--numstat")
    found: dict[str, dict[str, Any]] = {}
    for chunk in out.split("\x1e"):
        lines = chunk.strip("\n").splitlines()
        if not lines or "\x1f" not in lines[0]:
            continue
        sha, authored, committed, parents = lines[0].split("\x1f")
        entry = found.setdefault(
            sha,
            {"sha": sha, "authored": authored, "committed": committed, "parents": parents.split(), "files": {}},
        )
        for line in lines[1:]:
            parts = line.split("\t")
            if len(parts) == 3:
                added, deleted, path = parts
                lines_changed = int(added) + int(deleted) if added.isdigit() and deleted.isdigit() else 0
                entry["files"][path] = max(entry["files"].get(path, 0), lines_changed)
    return list(found.values())


def hours_between(start: datetime.datetime | None, end: datetime.datetime | None) -> float | None:
    if start is None or end is None or end <= start:
        return None
    return round((end - start).total_seconds() / 3600, 1)


def changes_from_git(repo: Path, months: int) -> list[dict[str, Any]]:
    """A change per merge (its branch's commits) and per commit outside a merged branch, with its duration if known."""
    every = commits(repo, months)
    by_sha = {c["sha"]: c for c in every}
    in_branch: set[str] = set()
    changes: list[dict[str, Any]] = []
    for merge in [c for c in every if len(c["parents"]) > 1][:MAX_MERGES]:
        branch = git(repo, "rev-list", f"{merge['parents'][0]}..{merge['parents'][1]}").split()
        in_branch.update(branch)
        members = [by_sha[s] for s in branch if s in by_sha]
        files: dict[str, int] = {}
        for member in members:
            for path, count in member["files"].items():
                files[path] = files.get(path, 0) + count
        starts = [d for d in (when(m["authored"]) for m in members) if d is not None]
        changes.append(
            {
                "source": "merge",
                "id": merge["sha"][:7],
                "files": files,
                "hours": hours_between(min(starts) if starts else None, when(merge["committed"])),
            }
        )
    for commit in every:
        if len(commit["parents"]) > 1 or commit["sha"] in in_branch:
            continue
        changes.append(
            {
                "source": "commit",
                "id": commit["sha"][:7],
                "files": dict(commit["files"]),
                "hours": hours_between(when(commit["authored"]), when(commit["committed"])),
            }
        )
    return changes


def changes_from_prs(path: Path) -> list[dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, list):
        raise UsageError(f"{path}: a saved `gh pr list --json` export is a list of pull requests")
    changes: list[dict[str, Any]] = []
    for pr in data:
        if not isinstance(pr, dict) or not pr.get("mergedAt"):
            continue
        firsts = [when(str(c.get("authoredDate", ""))) for c in pr.get("commits") or [] if isinstance(c, dict)]
        starts = [d for d in firsts if d is not None] or [d for d in [when(str(pr.get("createdAt", "")))] if d]
        files = {
            str(f.get("path")): int(f.get("additions", 0) or 0) + int(f.get("deletions", 0) or 0)
            for f in pr.get("files") or []
            if isinstance(f, dict) and f.get("path")
        }
        changes.append(
            {
                "source": "pr",
                "id": f"#{pr.get('number')}",
                "files": files,
                "hours": hours_between(min(starts) if starts else None, when(str(pr["mergedAt"]))),
            }
        )
    return changes


def spread(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        low = high = ordered[0]
    else:
        quarters = statistics.quantiles(ordered, n=4, method="inclusive")
        low, high = quarters[0], quarters[2]
    return {
        "min": round(ordered[0], 2),
        "p25": round(low, 2),
        "median": round(statistics.median(ordered), 2),
        "p75": round(high, 2),
        "max": round(ordered[-1], 2),
    }


def similar(changes: list[dict[str, Any]], paths: list[str]) -> dict[str, Any]:
    """The changes that share a file with the task, and those that share a folder, with their durations in days."""
    files = set(paths)
    folders = {str(PurePosixPath(p).parent) for p in paths}

    def summary(group: list[dict[str, Any]]) -> dict[str, Any]:
        known = [c["hours"] / 24 for c in group if c["hours"] is not None]
        return {
            "changes": len(group),
            "ids": [c["id"] for c in group][:12],
            "known": len(known),
            "days": spread(known),
            "files_median": statistics.median([len(c["files"]) for c in group]) if group else None,
            "lines_median": statistics.median([sum(c["files"].values()) for c in group]) if group else None,
        }

    same_files = [c for c in changes if files & set(c["files"])]
    same_folder = [
        c for c in changes if c not in same_files and folders & {str(PurePosixPath(f).parent) for f in c["files"]}
    ]
    return {"same_files": summary(same_files), "same_folder": summary(same_folder)}


# ---------------------------------------------------------------------------- one task


def bucket(touches: list[dict[str, Any]]) -> tuple[str, float, float]:
    changed = [t for t in touches if not t["read_only"]]
    code = [t for t in changed if t["kind"] in ("code", "other")]
    if not code:
        if changed and all(t["kind"] == "doc" for t in changed):
            return SIZE_TABLE[0]
        return SIZE_TABLE[1]
    if len(code) <= 2:
        return SIZE_TABLE[2]
    return SIZE_TABLE[3] if len(code) <= 5 else SIZE_TABLE[4]


def unknowns_of(touches: list[dict[str, Any]]) -> list[dict[str, str]]:
    found: list[dict[str, str]] = []
    adds_tests = any(t["kind"] == "test" and not t["read_only"] for t in touches)
    for t in touches:
        if t["read_only"] or t["kind"] != "code":
            continue
        if not t["exists"]:
            found.append({"kind": "new code", "what": f"{t['path']} is new: no history says how it will go"})
            continue
        if not t["tests"]:
            extra = "; the task adds tests, so it builds the harness" if adds_tests else ""
            found.append({"kind": "no test", "what": f"no test names {t['path']}{extra}"})
        if t["contracts"]:
            lines = ", ".join(str(c["line"]) for c in t["contracts"][:4] if c["line"])
            found.append({"kind": "contract", "what": f"{t['path']} holds contract surfaces (lines {lines})"})
        if (t.get("fan_in") or 0) >= FAN_IN:
            found.append({"kind": "fan-in", "what": f"{t['fan_in']} modules import {t['path']}"})
    return found


def half(value: float) -> float:
    """Up to the next half day."""
    return float(int(value * 2 + 0.999)) / 2


def task_estimate(
    repo: Path, key: str, title: str, marked: list[dict[str, Any]], changes: list[dict[str, Any]], tools: dict[str, Any]
) -> dict[str, Any]:
    boundary = tools["boundary"]
    facts = boundary.describe(repo, [m["path"] for m in marked])
    touches: list[dict[str, Any]] = []
    for mark, fact in zip(marked, facts["paths"], strict=True):
        module = tools["modules"].get(fact["path"])
        touches.append(
            {
                "path": fact["path"],
                "exists": fact["exists"],
                "new": mark["new"] or not fact["exists"],
                "read_only": mark["read_only"],
                "kind": kind_of(fact["path"], boundary),
                "lines": fact["lines"],
                "tests": fact["tests"],
                "contracts": fact["contracts"],
                "fan_in": tools["fan_in"].get(module) if module else None,
                "changes": sum(1 for c in changes if fact["path"] in c["files"]),
            }
        )
    changed = [t for t in touches if not t["read_only"]]
    name, low, high = bucket(touches)
    history = similar(changes, [t["path"] for t in touches if t["exists"]])
    unknowns = unknowns_of(touches)
    cannot: list[str] = []
    best = history["same_files"] if history["same_files"]["known"] >= KNOWN_MINIMUM else history["same_folder"]
    if best["known"] >= KNOWN_MINIMUM and best["days"]:
        where = "share a file with it" if best is history["same_files"] else "share a folder with it"
        low, high = best["days"]["p25"], best["days"]["p75"]
        basis = f"the middle half of {best['known']} earlier changes that {where}, first commit to merge"
        source = "history"
    else:
        basis = f"the size table, {name}: a rule of thumb, not measured in this repository"
        source = "size"
        known = history["same_files"]["known"] + history["same_folder"]["known"]
        cannot.append(
            f"how long a change like this took here: {known} similar change(s) with a known duration, "
            f"fewer than {KNOWN_MINIMUM}"
        )
    widened = half(high * (1 + WIDEN * len(unknowns)))
    if unknowns:
        basis += f"; the high end widened by half for each of {len(unknowns)} unknown(s)"
    return {
        "key": key,
        "title": title,
        "touches": touches,
        "size": {
            "changed_files": len(changed),
            "code_files": sum(1 for t in changed if t["kind"] in ("code", "other")),
            "test_files": sum(1 for t in changed if t["kind"] == "test"),
            "doc_files": sum(1 for t in changed if t["kind"] == "doc"),
            "new_files": sum(1 for t in changed if t["new"]),
            "lines_now": sum(t["lines"] for t in changed),
            "contracts": sum(len(t["contracts"]) for t in changed),
            "bucket": name,
        },
        "history": history,
        "unknowns": unknowns,
        "range": {
            "low": round(low, 2),
            "high": max(widened, round(low, 2)),
            "unit": "days",
            "basis": basis,
            "from": source,
        },
        "cannot_say": cannot,
    }


# ---------------------------------------------------------------------------- input


def tasks_from_plan(path: Path, boundary: ModuleType) -> list[tuple[str, str, list[dict[str, Any]]]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"cannot read {path}: {exc}") from exc
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise UsageError(f"{path}: a work-item plan has `items`")
    found = []
    for item in items:
        if isinstance(item, dict) and item.get("level") == "task":
            marked = boundary.paths_in_ticket(str(item.get("body", "")))
            found.append((str(item.get("key")), str(item.get("title", "")), marked))
    return found


def tasks_from_args(values: list[str]) -> list[tuple[str, str, list[dict[str, Any]]]]:
    found = []
    for value in values:
        key, _, paths = value.partition("=")
        if not key or not paths:
            raise UsageError(f"--task {value!r}: give KEY=PATH[,PATH...]")
        marked = [{"path": p.strip(), "new": False, "read_only": False} for p in paths.split(",") if p.strip()]
        found.append((key, key, marked))
    return found


def module_facts(repo: Path) -> tuple[dict[str, str], dict[str, int]]:
    """The module of each file and each module's fan-in, from code_graph.py when it is beside this script."""
    graph_module = sibling("code_graph")
    if graph_module is None:
        return {}, {}
    graph, result = graph_module.analyse(repo, 0, [], False)
    return dict(graph.files), {str(m["name"]): int(m["fan_in"]) for m in result["modules"]}


def estimate(
    repo: Path, tasks: list[tuple[str, str, list[dict[str, Any]]]], prs: Path | None, months: int
) -> dict[str, Any]:
    boundary = need("boundary")
    modules, fan_in = module_facts(repo)
    tools = {"boundary": boundary, "modules": modules, "fan_in": fan_in}
    changes = changes_from_git(repo, months)
    from_git = len(changes)
    if prs is not None:
        changes += changes_from_prs(prs)
    known = sum(1 for c in changes if c["hours"] is not None)
    results = [task_estimate(repo, key, title, marked, changes, tools) for key, title, marked in tasks]
    cannot = [
        "who does the work, and how well they know this code",
        "time spent waiting for a review, a decision or another team",
    ]
    if known == 0:
        cannot.insert(
            0,
            "how long any change took: no merge, no saved pull request and no commit whose author date differs from "
            "its commit date, so git cannot say when work on a change began",
        )
    if prs is None:
        cannot.append("pull requests: none were read; a saved `gh pr list` export goes in with --prs")
    if not modules:
        cannot.append("how many modules import each file: code_graph.py is not beside this script")
    return {
        "repo": repo.resolve().name,
        "history": {
            "months": months,
            "changes_from_git": from_git,
            "merges": sum(1 for c in changes if c["source"] == "merge"),
            "pull_requests": sum(1 for c in changes if c["source"] == "pr"),
            "known_durations": known,
        },
        "tasks": results,
        "total": {
            "low": round(sum(t["range"]["low"] for t in results), 2),
            "high": round(sum(t["range"]["high"] for t in results), 2),
            "unit": "days",
            "note": "the tasks one after the other, by one person; tasks on separate files can overlap",
        },
        "cannot_say": cannot,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo", type=Path, help="the repository")
    parser.add_argument("--plan", type=Path, help="a work-item plan (ticket-split's)")
    parser.add_argument("--task", action="append", default=[], help="KEY=PATH[,PATH...], instead of a plan")
    parser.add_argument("--prs", type=Path, help="a saved `gh pr list --state merged --json ...` export")
    parser.add_argument("--months", type=int, default=24, help="how far back the history goes (default 24)")
    args = parser.parse_args(argv)
    try:
        if not args.repo.is_dir():
            raise UsageError(f"not a folder: {args.repo}")
        boundary = need("boundary")
        if args.plan is None and not args.task:
            raise UsageError("give --plan PLAN.json or at least one --task KEY=PATH")
        tasks = tasks_from_plan(args.plan, boundary) if args.plan else []
        tasks += tasks_from_args(args.task)
        if not tasks:
            raise UsageError("no task to estimate: the plan holds no item of the level task")
        result = estimate(args.repo, tasks, args.prs, args.months)
    except UsageError as exc:
        print(f"estimate_facts: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
