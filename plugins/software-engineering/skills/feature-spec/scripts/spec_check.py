#!/usr/bin/env python3
"""Check an epic or feature file before it goes into the repository: the item template and the rules beyond it.

Usage: python3 spec_check.py FILE [--where docs/product/features/<item>.md] [--repo REPO] [--lang en|sr]

FILE is the draft (in the scratch folder until the person's yes). The check runs doc_check.py --template item from
beside this script, then what the template cannot say (ADRs 0016, 0020):
- the `Level:` line above the first section names `epic` or `feature` and quotes its rule, `by the rule "..."`; the
  architecture level has no item file (its decision is an ADR) and a task lives only in the tracker, so both are
  problems; a rule that is not the ADR 0020 rule of its level (boundary.py beside this script) is a warning;
- the line carries `Tracker:`, where tracker.py writes the item's own link later;
- every acceptance criterion is `criterion: the test that proves it`, with a test named;
- the Plan table is there with its four columns and no rows: ticket-split fills it;
- no path that exists only on one machine (`/home/...`, `/Users/...`, `/tmp/...`, `C:\\Users\\...`);
- with --where: the place is `docs/product/features/<item>.md`; with --repo too, a file already there is a warning.

JSON on stdout: `ok`, `level`, `rule`, `criteria` [{criterion, test}] (the record's `facts.criteria`), `plan_rows`,
`problems`, `warnings`, and the doc_check result. Exit 0 when nothing is wrong, 1 on a problem, 2 when FILE cannot be
read. Read-only, standard library only.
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

from acceptance_test import evidence_kind

LEVEL_LINE = re.compile(r"\b(?:Level|Nivo):\s*([A-Za-z]+)\s*,\s*(?:by the rule|po pravilu)\s*[\"“„]([^\"”“]+)[\"”“]")
LOCAL_PATH = re.compile(r"/home/\w|/Users/\w|(?<![\w.])/tmp/|[A-Z]:\\Users\\")
WHERE = re.compile(r"^docs/product/features/[a-z0-9][a-z0-9-]*\.md$")
CRITERIA = {"acceptance criteria", "kriterijumi prihvatanja"}
COLUMNS = ["child", "level", "tracker", "status"]
COLUMNS_SR = ["dete", "nivo", "tracker", "status"]
ITEM_LEVELS = {"epic", "feature"}


def sibling(name: str) -> ModuleType | None:
    path = Path(__file__).resolve().parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"spec_check_{name}", path) if path.is_file() else None
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def squash(text: str) -> str:
    text = re.sub(r"[*_`]", "", text)
    return re.sub(r"\s+", " ", text).strip().rstrip(".:").casefold()


def sections(lines: list[str]) -> dict[str, tuple[int, list[str]]]:
    """Each level-2 heading, squashed, with its first line number and the lines under it."""
    found: dict[str, tuple[int, list[str]]] = {}
    current: str | None = None
    fence = False
    for number, line in enumerate(lines, 1):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        if not fence and line.startswith("## "):
            current = squash(line[3:])
            found[current] = (number, [])
            continue
        if current is not None:
            found[current][1].append(line)
    return found


def split_criterion(text: str) -> tuple[str, str] | None:
    """`criterion: test` split at the last `: ` outside inline code; None when there is none."""
    masked = re.sub(r"`[^`]*`", lambda m: "x" * len(m.group(0)), text)
    cut = masked.rfind(": ")
    if cut < 0:
        return None
    return text[:cut].strip(), text[cut + 2 :].strip()


def criteria_of(body: list[str]) -> tuple[list[dict[str, str]], list[str]]:
    items: list[dict[str, str]] = []
    problems: list[str] = []
    for line in body:
        match = re.match(r"^\s*[-*+]\s+(.*)$", line)
        if not match:
            continue
        split = split_criterion(match.group(1))
        if split is None or not split[0] or not split[1]:
            problems.append(
                f"acceptance criterion without its test (`criterion: the test that proves it`): {line.strip()}"
            )
            continue
        items.append({"criterion": split[0], "test": split[1]})
        if evidence_kind(split[1]) == "unspecified":
            problems.append(
                f"acceptance criterion needs a named test, a check command, or a named manual case "
                f"with an action and expected result: {split[0]}"
            )
    if not items and not problems:
        problems.append("no acceptance criterion: each is `criterion: the test that proves it`")
    return items, problems


def plan_table(body: list[str]) -> tuple[list[str], int] | None:
    """(header cells, rows) of the first table under ## Plan, or None."""
    rows = [line for line in body if line.strip().startswith("|")]
    if len(rows) < 2:
        return None
    header = [squash(c) for c in rows[0].strip().strip("|").split("|")]
    return header, len(rows) - 2


def check(path: Path, where: str | None, repo: Path | None, lang: str | None) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    problems: list[str] = []
    warnings: list[str] = []
    doc = sibling("doc_check")
    result: dict[str, Any] | None = None
    if doc is None:
        warnings.append("doc_check.py is not beside spec_check.py: the template was not checked")
    else:
        result = doc.check(path, "item", lang, doc.templates_dir())
        problems += [
            f"template: {p['message']}" + (f" (line {p['line']})" if p["line"] else "") for p in result["problems"]
        ]
        warnings += [
            f"template: {w['message']}" + (f" (line {w['line']})" if w["line"] else "") for w in result["warnings"]
        ]
    head = []
    for line in lines:
        if line.startswith("## "):
            break
        head.append(line)
    level = rule = None
    match = LEVEL_LINE.search("\n".join(head))
    if match is None:
        problems.append('no `Level: <epic or feature>, by the rule "<rule>"` line above the first section')
    else:
        level, rule = match.group(1).casefold(), match.group(2).strip()
        if level == "architecture":
            problems.append(
                "the architecture level has no item file: its decision is an ADR, and the epics it creates carry the "
                "label arhitektura and link it (ADR 0016)"
            )
        elif level == "task":
            problems.append("a task lives only in the tracker and its pull request, never as a file (ADR 0016)")
        elif level not in ITEM_LEVELS:
            problems.append(f"level {level!r}: an item file is an epic or a feature")
        boundary = sibling("boundary")
        if boundary is not None and level in ITEM_LEVELS:
            wanted = next(r["rule"] for r in boundary.rules() if r["level"] == level)
            if squash(rule) != squash(wanted):
                warnings.append(f'the rule quoted is not the ADR 0020 rule of the {level} level: "{wanted}"')
    if not any("Tracker:" in line for line in head):
        problems.append("no `Tracker:` above the first section: tracker.py writes the item's own link there")
    found = sections(lines)
    criteria: list[dict[str, str]] = []
    body = next((found[k][1] for k in found if k in CRITERIA), None)
    if body is not None:
        criteria, more = criteria_of(body)
        problems += more
    plan_rows = 0
    if "plan" in found:
        table = plan_table(found["plan"][1])
        if table is None:
            problems.append("no table under ## Plan: ticket-split and tracker.py fill it")
        else:
            header, plan_rows = table
            if header not in (COLUMNS, COLUMNS_SR):
                warnings.append(f"the Plan table's columns are {header}, not Child, Level, Tracker, Status")
            if plan_rows:
                problems.append(f"the Plan table has {plan_rows} row(s): it stays empty until ticket-split fills it")
    for number, line in enumerate(lines, 1):
        if LOCAL_PATH.search(line):
            problems.append(f"a path that exists only on one machine (line {number}): use a repository-relative path")
    if where is not None:
        if not WHERE.match(where):
            problems.append(f"--where {where}: an item file is docs/product/features/<item>.md")
        elif repo is not None and (repo / where).exists():
            warnings.append(f"{where} exists already: the draft replaces it after the yes")
    return {
        "file": str(path),
        "where": where,
        "ok": not problems,
        "level": level,
        "rule": rule,
        "criteria": criteria,
        "plan_rows": plan_rows,
        "problems": problems,
        "warnings": warnings,
        "template": None if result is None else {k: result[k] for k in ("lang", "headings")},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", type=Path, help="the epic or feature file to check")
    parser.add_argument("--where", help="its place in the repository, docs/product/features/<item>.md")
    parser.add_argument("--repo", type=Path, help="the repository, to say whether the place is taken")
    parser.add_argument("--lang", choices=("en", "sr"), help="the language of the headings (default: detected)")
    args = parser.parse_args(argv)
    try:
        result = check(args.file, args.where, args.repo, args.lang)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"spec_check: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
