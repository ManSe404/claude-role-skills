#!/usr/bin/env python3
"""Check a feature's split into tasks: the work-item plan tracker.py reads, held to the task rule of ADR 0020.

Usage: python3 split_check.py PLAN.json --repo REPO [--item-draft FILE]

PLAN.json is the work-item plan (work-items-schema.json) the skill wrote. The check never writes anything and never
calls a tracker. It runs, from beside this script:
- tracker.py's own checks: the schema, unique keys, a parent of a higher level, every task body passing doc_check.py
  --template task-ticket with its title as the H1, and the item file with its `Tracker:` line and Plan table (in REPO,
  or in --item-draft when the file waits for the person's yes);
- the task rule (boundary.py): every path a task's "What it touches" names lies in one deployable; a task names at
  least one path; the contract surfaces a task touches are listed as a warning, because a task adds no contract beyond
  the one its feature file defines;
- the shape of the plan: parents come before their children, a task's parent is a feature, each level rule is the ADR
  0020 rule of its level (a warning otherwise), two tasks that touch the same file (a warning: build them in order),
  and a task that names more than ten paths (a warning: big for one pull request).

JSON on stdout: `ok`, `problems`, `warnings`, `order` (the keys, parents first), `tasks` (each with what it touches,
its deployables and contract surfaces) and `overlaps`. Exit 0 when nothing is wrong, 1 on a problem, 2 on a usage
error or an unreadable file. Read-only, standard library only.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

BIG = 10


class UsageError(Exception):
    pass


def sibling(name: str) -> ModuleType:
    path = Path(__file__).resolve().parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"split_check_{name}", path) if path.is_file() else None
    if spec is None or spec.loader is None:
        raise UsageError(f"{name}.py is not beside split_check.py; run tools/sync_shared.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[*_`]", "", text)).strip().rstrip(".:").casefold()


def order_problems(raw: list[dict[str, Any]]) -> list[str]:
    keys = {i.get("key") for i in raw}
    seen: set[str] = set()
    problems: list[str] = []
    for n, item in enumerate(raw):
        parent = item.get("parent")
        if parent in keys and parent not in seen:
            problems.append(f"plan.items[{n}]: its parent {parent!r} comes after it; write parents first")
        seen.add(str(item.get("key")))
    return problems


def item_draft_problems(tracker: ModuleType, draft: Path, plan: Any) -> list[str]:
    lines = draft.read_text(encoding="utf-8").splitlines()
    problems: list[str] = []
    if plan.item_key is not None and tracker.tracker_line(lines) is None:
        problems.append(f"--item-draft: {draft.name} has no `Tracker:` line above its first section")
    if tracker.plan_table(lines) is None:
        problems.append(f"--item-draft: {draft.name} has no table under ## Plan for the children")
    return problems


def check(plan_path: Path, repo: Path, draft: Path | None) -> dict[str, Any]:
    tracker = sibling("tracker")
    boundary = sibling("boundary")
    try:
        raw = json.loads(plan_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"cannot read {plan_path}: {exc}") from exc
    try:
        plan, problems = tracker.load_plan(plan_path)
    except tracker.UsageError as exc:
        raise UsageError(str(exc)) from exc
    warnings: list[str] = []
    if plan is None:
        return {"plan": str(plan_path), "ok": False, "problems": problems, "warnings": [], "order": [], "tasks": []}
    problems += tracker.body_problems(plan)
    problems += item_draft_problems(tracker, draft, plan) if draft else tracker.item_file_problems(plan, repo.resolve())
    problems += order_problems(raw.get("items", []))
    rules = {r["level"]: r["rule"] for r in boundary.rules()}
    by_key = {i.key: i for i in plan.items}
    tasks: list[dict[str, Any]] = []
    owners: dict[str, list[str]] = {}
    for item in plan.items:
        if squash(rules[item.level]) not in squash(item.level_rule):
            warnings.append(
                f'{item.key}: the level rule is not the ADR 0020 rule of a {item.level}: "{rules[item.level]}"'
            )
        if item.level != "task":
            continue
        parent = by_key.get(item.parent) if item.parent else None
        if parent is None or parent.level != "feature":
            problems.append(f"{item.key}: a task's parent is the feature it belongs to")
        paths = [p["path"] for p in boundary.paths_in_ticket(item.body)]
        if not paths and item.id is None:
            problems.append(f"{item.key}: What it touches names no file, module or contract by its path")
        facts: dict[str, Any] = (
            boundary.describe(repo, paths) if paths else {"paths": [], "summary": {"deployables": []}}
        )
        reached: list[str] = facts["summary"]["deployables"]
        if len(reached) > 1:
            problems.append(
                f"{item.key}: it reaches {len(reached)} deployables ({', '.join(reached)}); a task is one pull request "
                "in one deployable (ADR 0020): split it, or the work is a feature or an epic"
            )
        surfaces = [
            f"{p['path']}:{c['line']}" if c["line"] else p["path"] for p in facts["paths"] for c in p["contracts"]
        ]
        if surfaces:
            warnings.append(
                f"{item.key}: touches contract surfaces ({', '.join(surfaces[:6])}); the contract must be the one the "
                "feature file defines, and a new one goes back to feature-spec"
            )
        if len(paths) > BIG:
            warnings.append(f"{item.key}: names {len(paths)} paths, big for one pull request")
        for path in paths:
            owners.setdefault(path, []).append(item.key)
        tasks.append(
            {
                "key": item.key,
                "title": item.title,
                "parent": item.parent,
                "deployables": reached,
                "touches": [
                    {k: p[k] for k in ("path", "exists", "lines", "deployable", "contracts", "tests")}
                    for p in facts["paths"]
                ],
            }
        )
    overlaps = [{"path": path, "tasks": keys} for path, keys in sorted(owners.items()) if len(keys) > 1]
    for overlap in overlaps:
        warnings.append(
            f"{' and '.join(overlap['tasks'])} both touch {overlap['path']}: build them one after the other"
        )
    return {
        "plan": str(plan_path),
        "ok": not problems,
        "problems": problems,
        "warnings": warnings,
        "order": [i.key for i in plan.items],
        "tasks": tasks,
        "overlaps": overlaps,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("plan", type=Path, help="the work-item plan, work-items-schema.json")
    parser.add_argument("--repo", type=Path, required=True, help="the repository the tasks change")
    parser.add_argument("--item-draft", type=Path, help="the item file while it waits for the yes, outside REPO")
    args = parser.parse_args(argv)
    try:
        if not args.repo.is_dir():
            raise UsageError(f"not a folder: {args.repo}")
        result = check(args.plan, args.repo, args.item_draft)
    except (UsageError, OSError, UnicodeDecodeError) as exc:
        print(f"split_check: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
