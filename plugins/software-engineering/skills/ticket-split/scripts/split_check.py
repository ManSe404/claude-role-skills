#!/usr/bin/env python3
"""Check a split, of a feature into tasks or of an epic into features: the work-item plan tracker.py reads, held to the
level rules of ADR 0020.

Usage: python3 split_check.py PLAN.json --repo REPO [--item-draft FILE]

PLAN.json is the work-item plan (work-items-schema.json) the skill wrote. The check never writes anything and never
calls a tracker. The mode comes from the item the plan's item file describes (item_key, else the first top item):
`epic` when it is an epic, else `feature`. It runs, from beside this script:
- tracker.py's own checks: the schema, unique keys, a parent of a higher level, every task body passing doc_check.py
  --template task-ticket with its title as the H1, and the item file with its `Tracker:` line and Plan table (in REPO,
  or in --item-draft when the file waits for the person's yes);
- the task rule (boundary.py): every path a task's "What it touches" names lies in one deployable; a task names at
  least one path; the contract surfaces a task touches are listed as a warning, because a task adds no contract beyond
  the one its feature file defines;
- the shape of the plan: parents come before their children, a task's parent is a feature, each level rule is the ADR
  0020 rule of its level (a warning otherwise), two tasks that touch the same file (a warning: build them in order),
  and a task that names more than ten paths (a warning: big for one pull request);
- in the epic mode, the feature rule instead: the split names features and no tasks (each feature's tasks come from
  its own plan once this one is approved, ADR 0011); a feature's parent is the epic; each feature's body has the
  sections of the task ticket with its title as the H1 and names its item file, docs/product/features/<feature>.md,
  under "What it touches"; the other paths it names lie in one deployable (work across several is an epic, ADR 0020);
  two features that touch the same file are a warning. A feature may add a contract, so its surfaces are listed, not
  warned about.

JSON on stdout: `ok`, `mode`, `problems`, `warnings`, `order` (the keys, parents first), `tasks` (each with what it
touches, its deployables and contract surfaces; in the epic mode, empty), `features` (the same for each feature, with
its item file; in the feature mode, empty), `overlaps` and `summary` (`ok`, `mode` and how many problems, warnings,
features, tasks and overlaps: what the record keeps as `facts.split_check`). Exit 0 when nothing is wrong, 1 on a
problem, 2 on a usage error or an unreadable file. Read-only, standard library only.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from typing import Any

BIG = 10
ITEM_FILES = "docs/product/features/"
TICKET_TEMPLATE = "task-ticket"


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


def mode_of(plan: Any) -> str:
    """epic when the item the plan's item file describes is an epic (item_key, else the first top item)."""
    anchor = next((i for i in plan.items if i.key == plan.item_key), None) if plan.item_key else None
    anchor = anchor or next((i for i in plan.items if i.parent is None), None)
    return "epic" if anchor is not None and anchor.level == "epic" else "feature"


def feature_body_problems(tracker: ModuleType, plan: Any) -> list[str]:
    """Each feature body to be sent has the task ticket's sections and its title as the H1 (tracker.py checks tasks)."""
    checker = tracker.needed("doc_check")
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="split-check-") as scratch:
        for item in plan.items:
            if item.level != "feature" or item.id is not None:
                continue
            body = Path(scratch) / f"{item.key}.md"
            body.write_text(item.body, encoding="utf-8")
            result = checker.check(body, TICKET_TEMPLATE, None, checker.templates_dir())
            problems += tracker.task_problems(checker, item, result)
    return problems


def touched(boundary: ModuleType, repo: Path, paths: list[str]) -> dict[str, Any]:
    return boundary.describe(repo, paths) if paths else {"paths": [], "summary": {"deployables": []}}


def touches(facts: dict[str, Any]) -> list[dict[str, Any]]:
    return [{k: p[k] for k in ("path", "exists", "lines", "deployable", "contracts", "tests")} for p in facts["paths"]]


def epic_items(
    boundary: ModuleType, repo: Path, plan: Any, owners: dict[str, list[str]]
) -> tuple[list[str], list[Any]]:
    """The problems of an epic's split and the description of each feature (the feature rule of ADR 0020)."""
    problems: list[str] = []
    features: list[dict[str, Any]] = []
    epic = next((i for i in plan.items if i.key == plan.item_key), None) if plan.item_key else None
    epic = epic or next(i for i in plan.items if i.parent is None)
    for item in plan.items:
        if item.level == "task":
            problems.append(
                f"{item.key}: an epic's split names its features, not tasks; each feature's tasks come from its own "
                "plan (plan-feature) once this one is approved (ADR 0011)"
            )
            continue
        if item.level != "feature":
            continue
        if item.parent != epic.key:
            problems.append(f"{item.key}: a feature's parent is the epic it belongs to, {epic.key}")
        named = [p["path"] for p in boundary.paths_in_ticket(item.body)]
        files = [p for p in named if p.startswith(ITEM_FILES) and p.endswith(".md")]
        if not files and item.id is None:
            problems.append(
                f"{item.key}: What it touches names no item file ({ITEM_FILES}<feature>.md, marked (new)); "
                "feature-spec writes it in the feature's own plan"
            )
        paths = [p for p in named if p not in files]
        facts = touched(boundary, repo, paths)
        reached: list[str] = facts["summary"]["deployables"]
        if len(reached) > 1:
            problems.append(
                f"{item.key}: it reaches {len(reached)} deployables ({', '.join(reached)}); work across several "
                "deployables is an epic (ADR 0020): make a feature per deployable"
            )
        for path in paths:
            owners.setdefault(path, []).append(item.key)
        features.append(
            {
                "key": item.key,
                "title": item.title,
                "parent": item.parent,
                "item_file": files[0] if files else None,
                "deployables": reached,
                "touches": touches(facts),
            }
        )
    return problems, features


def _with_summary(result: dict[str, Any]) -> dict[str, Any]:
    """Add the short result the record keeps as facts.split_check: the verdict and how many of each, no lists."""
    counts = {key: len(result[key]) for key in ("problems", "warnings", "features", "tasks", "overlaps")}
    return {**result, "summary": {"ok": result["ok"], "mode": result["mode"], **counts}}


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
        out = {"plan": str(plan_path), "ok": False, "mode": None, "problems": problems, "warnings": []}
        return _with_summary({**out, "order": [], "tasks": [], "features": [], "overlaps": []})
    mode = mode_of(plan)
    problems += tracker.body_problems(plan)
    problems += item_draft_problems(tracker, draft, plan) if draft else tracker.item_file_problems(plan, repo.resolve())
    problems += order_problems(raw.get("items", []))
    rules = {r["level"]: r["rule"] for r in boundary.rules()}
    by_key = {i.key: i for i in plan.items}
    tasks: list[dict[str, Any]] = []
    features: list[dict[str, Any]] = []
    owners: dict[str, list[str]] = {}
    for item in plan.items:
        if squash(rules[item.level]) not in squash(item.level_rule):
            warnings.append(
                f'{item.key}: the level rule is not the ADR 0020 rule of a {item.level}: "{rules[item.level]}"'
            )
    if mode == "epic":
        problems += feature_body_problems(tracker, plan)
        found, features = epic_items(boundary, repo, plan, owners)
        problems += found
    for item in plan.items:
        if item.level != "task" or mode == "epic":
            continue
        parent = by_key.get(item.parent) if item.parent else None
        if parent is None or parent.level != "feature":
            problems.append(f"{item.key}: a task's parent is the feature it belongs to")
        paths = [p["path"] for p in boundary.paths_in_ticket(item.body)]
        if not paths and item.id is None:
            problems.append(f"{item.key}: What it touches names no file, module or contract by its path")
        facts = touched(boundary, repo, paths)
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
                "touches": touches(facts),
            }
        )
    overlaps = [{"path": path, "tasks": keys} for path, keys in sorted(owners.items()) if len(keys) > 1]
    for overlap in overlaps:
        warnings.append(
            f"{' and '.join(overlap['tasks'])} both touch {overlap['path']}: build them one after the other"
        )
    return _with_summary(
        {
            "plan": str(plan_path),
            "ok": not problems,
            "mode": mode,
            "problems": problems,
            "warnings": warnings,
            "order": [i.key for i in plan.items],
            "tasks": tasks,
            "features": features,
            "overlaps": overlaps,
        }
    )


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
