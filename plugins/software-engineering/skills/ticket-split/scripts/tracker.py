#!/usr/bin/env python3
"""Write an approved plan of work items to the tracker through gh or az, and write the ids back (ADR 0021).

Usage: python3 tracker.py plan PLAN.json [--repo DIR] [--profile NAME | --profile-json FILE] [--org URL]
                               [--links-later]
       python3 tracker.py apply PLAN.json --approved-by NAME [--repo DIR] [--profile NAME | --profile-json FILE]
                                [--org URL] [--timeout SECONDS] [--links-later]
       python3 tracker.py links PLAN.json --repo DIR
       python3 tracker.py status PLAN.json

Single source: shared/tracker.py and shared/work-items-schema.json; never edit a copy under a skill
(tools/sync_shared.py). A skill takes it by naming `scripts/tracker.py` in its SKILL.md; record_check.py, doc_check.py
with the templates, and profile.py with its default and schema travel with it, because it imports them.

The model plans the work items and the person approves them; this script writes exactly that plan. PLAN.json follows
work-items-schema.json: `item_file`, the epic or feature file (docs/product/features/<item>.md, relative to --repo);
optional `item_key`, the item that file describes, whose link goes to the file's `Tracker:` line while its children get
a row each in the file's Plan table (without item_key, the plan's top items do; deeper items stay in the state file);
and `items`, each with `key`, `level` (epic, feature or task: the architecture level has no work item, ADR 0016),
`title`, `body` (Markdown from the templates), optional `parent` (the key of an item of a higher level), `labels`
(beyond the level's own), `level_rule` (the rule that set the level, ADR 0020) and optional `id` (the item exists
already: it is neither created nor linked, and its children are linked to it). Every task body
must pass doc_check.py --template task-ticket with the title as its H1. The H1 leaves the body when it is sent, and a
body that does not quote its level rule gets the line `Level: <level>, by the rule "<rule>".` at its end.

The tracker comes from the repository profile (ADRs 0018, 0025): profile.py beside this script merges the profile of
--repo (--profile NAME picks a named one), or --profile-json reads one saved before (profile.py's output, a run.json,
or a bare merged profile); without profile.py the built-in default applies (GitHub, locked).
- GitHub: `gh api`, run in --repo so that gh fills in {owner} and {repo} from its remote (or GH_REPO). The labels are
  listed once and the missing ones created; each issue gets the label of its level (tracker.types) and its own labels;
  a child is linked to its parent with the sub-issues API (the parent's number, the child's id).
- Azure DevOps: `az boards work-item create` with the type of its level (tracker.types), the body as HTML, the labels
  as tags, in tracker.project; then `az boards work-item relation add --relation-type parent`. --org names the
  organisation; without it az uses its configured default or the one it detects from the remote of --repo.

`plan` prints, parents first, what would be created and linked with the exact calls (an id not known yet shows as
<number of KEY> or <id of KEY>), and calls nothing. `apply` writes only when the profile allows it (tracker.write =
approved) and --approved-by names the person who approved the plan: a locked profile is refused before any call. Each
call is a list, never a shell, with stdin closed or a JSON body, and a timeout (default 60 s). After every call the
state file next to the plan (<plan>.state.json) records what exists: the id, the URL, whether the parent link is made,
and who approved each apply. A rerun skips what exists and continues where a broken run stopped; then the links go
into the item file. `status` reads the plan and its state file and says what exists and what is left; it calls nothing.

The item file is a document, so in a process it reaches the repository on the run's branch, written by the executor
write-docs (ADR 0013), after the person's yes at the level point. Then `apply --links-later` writes the work items
without the item file, which is not in --repo yet: it neither checks nor fills it, and the links wait in the state
file. `links` fills them in once the file is there: it checks the item file in --repo and writes each recorded item's
link into it, from the state file alone, with no profile and no tracker call; write-docs runs it in the run's worktree
before it commits the file.

Exit 0 when done (plan: the plan is valid; links: the file is filled, or nothing is recorded yet; status: always); 1 when the plan is invalid (schema, keys, parents, a task
body, the item file), with nothing called; 2 on a usage error or an unreadable file; 3 when the profile gives no
usable tracker (invalid, kind none, Azure DevOps without a project or types, a state file of another tracker); 4 when
the write is refused (tracker.write is locked); 5 when a tracker call failed, with what was written before it in the
state file and the item file. JSON on stdout; standard library only.
"""

from __future__ import annotations

import argparse
import copy
import datetime
import html
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

SCHEMA_FILE = "work-items-schema.json"
TASK_TEMPLATE = "task-ticket"
RANK = {"epic": 3, "feature": 2, "task": 1}
DEFAULT_TRACKER: dict[str, Any] = {
    "kind": "github",
    "project": "",
    "write": "locked",
    "types": {"epic": "epic", "feature": "feature", "task": "task"},
}
DEFAULT_TIMEOUT = 60.0
GH_REPO = "repos/{owner}/{repo}"
ERROR_CHARS = 600
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
LIST_ITEM = re.compile(r"^\s*(?:([-*+])|(\d+)[.)])\s+(.*)$")
SEPARATOR = re.compile(r"^:?-+:?$")
INLINE_CODE = re.compile(r"`([^`]+)`")
BOLD = re.compile(r"\*\*([^*]+)\*\*")
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
# The columns of the item file's Plan table, found by their header, else at the template's place.
DEFAULT_COLUMNS = (("child", 0), ("level", 1), ("tracker", 2), ("status", 3))
EXIT_INVALID, EXIT_USAGE, EXIT_PROFILE, EXIT_LOCKED, EXIT_CALL = 1, 2, 3, 4, 5

Entries = dict[str, dict[str, Any]]


class UsageError(Exception):
    """A wrong option, or a file the script cannot read: exit 2 with the message on stderr."""


class ProfileProblem(Exception):
    """The profile gives no usable tracker: exit 3 with what profile.py or the file said."""

    def __init__(self, message: str, detail: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.detail = detail


@dataclass(frozen=True)
class Call:
    """One tracker call: the argument list and the JSON body sent on stdin, if any."""

    argv: tuple[str, ...]
    stdin: dict[str, Any] | None = None

    def as_json(self) -> dict[str, Any]:
        return {"argv": list(self.argv), "stdin": self.stdin}


class CallFailed(Exception):
    """A tracker call that did not start, timed out, failed or answered something unreadable: exit 5."""

    def __init__(self, call: Call, message: str) -> None:
        super().__init__(message)
        self.call = call


@dataclass(frozen=True)
class Item:
    key: str
    level: str
    title: str
    body: str
    parent: str | None
    labels: tuple[str, ...]
    level_rule: str
    id: int | None


@dataclass(frozen=True)
class Plan:
    path: Path
    item_file: str
    item_key: str | None
    items: tuple[Item, ...]  # parents first


# ---------------------------------------------------------------------------- the files beside the script


def sibling(name: str) -> ModuleType | None:
    """The NAME.py beside this script (shared/, or scripts/ in a skill), or None when it is not there."""
    path = Path(__file__).resolve().parent / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"tracker_{name}", path) if path.is_file() else None
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # a dataclass looks its module up while it is being defined
    spec.loader.exec_module(module)
    return module


def needed(name: str) -> ModuleType:
    module = sibling(name)
    if module is None:
        raise UsageError(f"{name}.py is not beside tracker.py; run tools/sync_shared.py")
    return module


def schema_file() -> Path:
    here = Path(__file__).resolve().parent
    for candidate in (here / SCHEMA_FILE, here.parent / "references" / SCHEMA_FILE):
        if candidate.is_file():
            return candidate
    raise UsageError(f"{SCHEMA_FILE} is neither beside tracker.py nor in ../references")


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"cannot read {path}: {exc}") from exc


def stamp(now: datetime.datetime | None = None) -> str:
    return (now or datetime.datetime.now(datetime.UTC)).astimezone().isoformat(timespec="seconds")


def unique(values: Iterable[str]) -> list[str]:
    """The values in order, each once, compared without case (GitHub label names ignore case)."""
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value.casefold() not in seen:
            seen.add(value.casefold())
            result.append(value)
    return result


def squash(text: str) -> str:
    """Text compared loosely: Markdown marks and links dropped, whitespace collapsed, without case."""
    text = LINK.sub(r"\1", text)
    return re.sub(r"\s+", " ", re.sub(r"[*_`]", "", text)).strip().rstrip(".").casefold()


# ---------------------------------------------------------------------------- the plan


def load_plan(path: Path) -> tuple[Plan | None, list[str]]:
    """The plan, parents first, and what the schema and the cross-checks find; None when the schema fails."""
    data = read_json(path)
    checker = needed("record_check")
    schema = schema_file()
    schemas = checker.Schemas(schema.parent)
    problems: list[str] = list(schemas.problems(data, {"$ref": schema.name}, "plan", schemas.document(schema.name)))
    if problems:
        return None, problems
    items = [
        Item(
            key=i["key"],
            level=i["level"],
            title=i["title"],
            body=i["body"],
            parent=i.get("parent"),
            labels=tuple(i["labels"]),
            level_rule=i["level_rule"],
            id=i.get("id"),
        )
        for i in data["items"]
    ]
    keys: dict[str, Item] = {}
    for n, item in enumerate(items):
        if item.key in keys:
            problems.append(f"plan.items[{n}].key: {item.key!r} appears twice")
        keys[item.key] = item
    for n, item in enumerate(items):
        parent = keys.get(item.parent) if item.parent is not None else None
        if item.parent is not None and parent is None:
            problems.append(f"plan.items[{n}].parent: the plan has no item {item.parent!r}")
        elif parent is not None and RANK[parent.level] <= RANK[item.level]:
            problems.append(
                f"plan.items[{n}].parent: the parent of a {item.level} is of a higher level, "
                f"not the {parent.level} {parent.key!r}"
            )
    item_key = data.get("item_key")
    if item_key is not None and item_key not in keys:
        problems.append(f"plan.item_key: the plan has no item {item_key!r}")
    ordered = tuple(sorted(items, key=lambda i: -RANK[i.level]))  # stable: the plan's order within a level
    return Plan(path, data["item_file"], item_key, ordered), problems


def first_title(checker: ModuleType, text: str) -> str | None:
    for _, level, heading in checker.document_headings(checker.outside_fences(text.splitlines())):
        if level == 1:
            return str(heading).strip()
    return None


def body_problems(plan: Plan) -> list[str]:
    """Every task body to be sent must pass the task-ticket template and carry its title as the H1."""
    checker = needed("doc_check")
    folder = checker.templates_dir()
    problems: list[str] = []
    with tempfile.TemporaryDirectory(prefix="tracker-") as scratch:
        for item in plan.items:
            if item.level != "task" or item.id is not None:
                continue
            body = Path(scratch) / f"{item.key}.md"  # doc_check reads a file; the body is checked as it was planned
            body.write_text(item.body, encoding="utf-8")
            problems += task_problems(checker, item, checker.check(body, TASK_TEMPLATE, None, folder))
    return problems


def task_problems(checker: ModuleType, item: Item, result: dict[str, Any]) -> list[str]:
    where = f"plan.items[{item.key}].body"
    problems: list[str] = []
    for problem in result["problems"]:
        line = f" (line {problem['line']})" if problem["line"] else ""
        problems.append(f"{where}: {problem['message']}{line}")
    title = first_title(checker, item.body)
    if title is not None and title != item.title.strip():
        problems.append(f"{where}: the H1 {title!r} is not the title {item.title!r}")
    return problems


def outgoing_body(item: Item) -> str:
    """The body as it is sent: without the H1 that is the title, and quoting the level rule."""
    lines = item.body.strip("\n").splitlines()
    first = HEADING.match(lines[0]) if lines else None
    if first and len(first.group(1)) == 1 and first.group(2).strip() == item.title.strip():
        lines = lines[1:]
        while lines and not lines[0].strip():
            lines = lines[1:]
    text = "\n".join(lines).strip()
    if squash(item.level_rule) not in squash(text):
        text += f'\n\nLevel: {item.level}, by the rule "{item.level_rule}".'
    return text.strip() + "\n"


# ---------------------------------------------------------------------------- the item file


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def row(values: list[str]) -> str:
    return "| " + " | ".join(values) + " |"


def plan_table(lines: list[str]) -> tuple[int, int] | None:
    """(first, end) of the table under `## Plan`: its header, separator and rows; None when there is none."""
    in_plan = False
    for i, line in enumerate(lines):
        heading = HEADING.match(line)
        if heading:
            if in_plan:
                return None
            in_plan = len(heading.group(1)) == 2 and squash(heading.group(2)) == "plan"
            continue
        if in_plan and line.strip().startswith("|"):
            end = i
            while end < len(lines) and lines[end].strip().startswith("|"):
                end += 1
            return (i, end) if end - i >= 2 else None
    return None


def tracker_line(lines: list[str]) -> int | None:
    """The line with `Tracker:` above the first section, where the item file links its own work item."""
    for i, line in enumerate(lines):
        if line.startswith("## "):
            return None
        if "Tracker:" in line:
            return i
    return None


def rows_of(plan: Plan) -> list[Item]:
    """The items the file's Plan table lists: the children of item_key, or the plan's top items when it has none."""
    return [i for i in plan.items if i.parent == plan.item_key and i.key != plan.item_key]


def item_file_path(plan: Plan, repo: Path) -> Path:
    return (repo / plan.item_file).resolve()


def item_file_problems(plan: Plan, repo: Path) -> list[str]:
    path = item_file_path(plan, repo)
    if not path.is_relative_to(repo):
        return [f"plan.item_file: {plan.item_file} is outside the repository"]
    if not path.is_file():
        return [f"plan.item_file: {plan.item_file} is not a file in the repository"]
    lines = path.read_text(encoding="utf-8").splitlines()
    problems: list[str] = []
    if plan.item_key is not None and tracker_line(lines) is None:
        problems.append(f"plan.item_file: {plan.item_file} has no `Tracker:` line above its first section")
    if rows_of(plan) and plan_table(lines) is None:
        problems.append(f"plan.item_file: {plan.item_file} has no table under ## Plan for the children")
    return problems


def link_text(entry: dict[str, Any], kind: str) -> str:
    text = f"#{entry['id']}" if kind == "github" else f"{entry.get('type', '')} {entry['id']}".strip()
    return f"[{text}]({entry['url']})" if entry.get("url") else text


def fill_item_file(text: str, plan: Plan, entries: Entries, kind: str) -> tuple[str, list[str]]:
    """The item file with each written item's link: the Tracker line for item_key, a Plan row for the others."""
    lines = text.split("\n")
    written: list[str] = []
    anchor = entries.get(plan.item_key) if plan.item_key else None
    index = tracker_line(lines)
    if anchor is not None and index is not None:
        before, _, after = lines[index].partition("Tracker:")
        stop = "." if after.rstrip().endswith(".") else ""
        lines[index] = f"{before}Tracker: {link_text(anchor, kind)}{stop}"
        written.append(str(plan.item_key))
    found = plan_table(lines)
    if found is not None:
        first, end = found
        header = cells(lines[first])
        names = [squash(h) for h in header]
        column = {name: names.index(name) if name in names else default for name, default in DEFAULT_COLUMNS}
        rows = [cells(line) for line in lines[first + 2 : end] if "{{" not in line]
        for item in rows_of(plan):
            entry = entries.get(item.key)
            if entry is None:
                continue
            match = next((r for r in rows if r and squash(r[0]) in (squash(item.title), squash(item.key))), None)
            if match is None:
                match = [""] * len(header)
                for name, value in (("child", item.title), ("level", item.level), ("status", "planned")):
                    if column[name] < len(match):
                        match[column[name]] = value
                rows.append(match)
            while len(match) <= column["tracker"]:
                match.append("")
            match[column["tracker"]] = link_text(entry, kind)
            written.append(item.key)
        lines[first + 2 : end] = [row(r) for r in rows]
    return "\n".join(lines), written


def write_back(plan: Plan, repo: Path, entries: Entries, kind: str) -> dict[str, Any]:
    path = item_file_path(plan, repo)
    text = path.read_text(encoding="utf-8")
    new, written = fill_item_file(text, plan, entries, kind)
    if new != text:
        path.write_text(new, encoding="utf-8")
    return {"file": plan.item_file, "changed": new != text, "written": written}


# ---------------------------------------------------------------------------- Markdown to HTML for Azure DevOps


def inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = INLINE_CODE.sub(r"<code>\1</code>", out)
    out = BOLD.sub(r"<strong>\1</strong>", out)
    return LINK.sub(lambda m: f'<a href="{m.group(2).replace(chr(34), "&quot;")}">{m.group(1)}</a>', out)


def to_html(markdown: str) -> str:
    """The small subset of Markdown the templates use, as HTML: Azure DevOps keeps a description as HTML."""
    out: list[str] = []
    para: list[str] = []
    items: list[str] = []
    rows: list[list[str]] = []
    fence: list[str] | None = None
    tag = "ul"

    def flush() -> None:
        if para:
            out.append("<p>" + "<br>".join(inline(p) for p in para) + "</p>")
        if items:
            out.append(f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{tag}>")
        if rows:
            head = "<tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr>"
            body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
            out.append(f"<table>{head}{body}</table>")
        para.clear()
        items.clear()
        rows.clear()

    for line in markdown.splitlines():
        stripped = line.strip()
        if fence is not None:
            if stripped.startswith(("```", "~~~")):
                out.append("<pre><code>" + html.escape("\n".join(fence), quote=False) + "</code></pre>")
                fence = None
            else:
                fence.append(line)
            continue
        heading = HEADING.match(stripped)
        listed = LIST_ITEM.match(line)
        if stripped.startswith(("```", "~~~")):
            flush()
            fence = []
        elif not stripped:
            flush()
        elif heading:
            flush()
            level = len(heading.group(1))
            out.append(f"<h{level}>{inline(heading.group(2))}</h{level}>")
        elif stripped.startswith("|"):
            if para or items:
                flush()
            if not all(SEPARATOR.match(c) for c in cells(stripped)):
                rows.append(cells(stripped))
        elif listed:
            kind = "ul" if listed.group(1) else "ol"
            if para or rows or (items and kind != tag):
                flush()
            tag = kind
            items.append(listed.group(3))
        elif items and line[:1] in (" ", "\t"):
            items[-1] += " " + stripped
        else:
            if items or rows:
                flush()
            para.append(stripped)
    if fence is not None:
        out.append("<pre><code>" + html.escape("\n".join(fence), quote=False) + "</code></pre>")
    flush()
    return "\n".join(out)


# ---------------------------------------------------------------------------- the profile


def tracker_in(data: Any, source: str) -> dict[str, Any]:
    """The tracker settings from profile.py's output, a run.json (profile.settings) or a bare merged profile."""
    profile = data
    if isinstance(profile, dict) and isinstance(profile.get("profile"), dict):
        profile = profile["profile"]
        if isinstance(profile.get("settings"), dict):
            profile = profile["settings"]
    tracker = profile.get("tracker") if isinstance(profile, dict) else None
    if not isinstance(tracker, dict) or not all(isinstance(tracker.get(k), str) for k in ("kind", "project", "write")):
        raise ProfileProblem(f"{source} holds no tracker with kind, project and write")
    types = tracker.get("types")
    if types is None and tracker["kind"] == "azure-devops":
        raise ProfileProblem(f"{source}: Azure DevOps needs tracker.types, the work item type of each level (ADR 0025)")
    types = {**DEFAULT_TRACKER["types"], **(types or {})}
    if not all(isinstance(types.get(level), str) and types[level].strip() for level in RANK):
        raise ProfileProblem(f"{source}: tracker.types needs a non-empty name for epic, feature and task")
    return {"kind": tracker["kind"], "project": tracker["project"], "write": tracker["write"], "types": types}


def tracker_settings(repo: Path, profile_json: Path | None, profile_name: str | None) -> dict[str, Any]:
    """The tracker of REPO's profile, and where it came from."""
    if profile_json is not None:
        settings = tracker_in(read_json(profile_json), str(profile_json))
        return {**settings, "from": {"from": "profile-json", "file": str(profile_json)}}
    module = sibling("profile")
    if module is None:
        return {**copy.deepcopy(DEFAULT_TRACKER), "from": {"from": "built-in", "reason": "profile.py is not beside"}}
    try:
        resolved: dict[str, Any] = module.resolve(repo, profile_name)
    except module.ProfileError as exc:
        raise ProfileProblem(
            "the repository profile is not valid", {"status": "invalid", "errors": exc.errors}
        ) from exc
    except module.UnknownRemote as exc:
        raise ProfileProblem("no profile matches the repository's remote", exc.as_json()) from exc
    except FileNotFoundError as exc:
        return {**copy.deepcopy(DEFAULT_TRACKER), "from": {"from": "built-in", "reason": str(exc)}}
    settings = tracker_in(resolved, "the merged profile")
    set_by = {k: v for k, v in resolved["sources"].items() if k.startswith("tracker.")}
    source = {"from": "profile", "name": resolved["name"], "chosen_by": resolved["chosen_by"], "set_by": set_by}
    return {**settings, "from": source}


def check_usable(settings: dict[str, Any]) -> None:
    if settings["kind"] not in ("github", "azure-devops"):
        raise ProfileProblem(f"the profile names no tracker this script writes to (tracker.kind = {settings['kind']})")
    if settings["kind"] == "azure-devops" and not settings["project"].strip():
        raise ProfileProblem("tracker.project is empty: Azure DevOps needs the project that holds the work items")


# ---------------------------------------------------------------------------- the calls


def gh_list_labels() -> Call:
    return Call(("gh", "api", f"{GH_REPO}/labels", "--paginate", "--jq", ".[].name"))


def gh_create_label(name: str) -> Call:
    return Call(("gh", "api", "--method", "POST", f"{GH_REPO}/labels", "--input", "-"), {"name": name})


def gh_labels(item: Item, settings: dict[str, Any]) -> list[str]:
    return unique([settings["types"][item.level], *item.labels])


def create_call(item: Item, settings: dict[str, Any], org: str | None) -> Call:
    if settings["kind"] == "github":
        body = {"title": item.title, "body": outgoing_body(item), "labels": gh_labels(item, settings)}
        return Call(("gh", "api", "--method", "POST", f"{GH_REPO}/issues", "--input", "-"), body)
    argv = ["az", "boards", "work-item", "create", "--title", item.title, "--type", settings["types"][item.level]]
    argv += ["--description", to_html(outgoing_body(item)), "--project", settings["project"], "--output", "json"]
    if item.labels:
        argv += ["--fields", "System.Tags=" + "; ".join(unique(item.labels))]
    if org:
        argv += ["--org", org]
    return Call(tuple(argv))


def link_call(item: Item, entries: Entries, settings: dict[str, Any], org: str | None) -> Call:
    """The call that makes ITEM a child of its parent; an id not known yet is a placeholder (only `plan` shows it)."""
    assert item.parent is not None
    child = entries.get(item.key, {})
    parent = entries.get(item.parent, {})
    if settings["kind"] == "github":
        number = parent.get("id", f"<number of {item.parent}>")
        path = f"{GH_REPO}/issues/{number}/sub_issues"
        return Call(
            ("gh", "api", "--method", "POST", path, "--input", "-"),
            {"sub_issue_id": child.get("api_id", f"<id of {item.key}>")},
        )
    argv = ["az", "boards", "work-item", "relation", "add", "--id", str(child.get("id", f"<id of {item.key}>"))]
    argv += ["--relation-type", "parent", "--target-id", str(parent.get("id", f"<id of {item.parent}>"))]
    argv += ["--output", "json"]
    if org:
        argv += ["--org", org]
    return Call(tuple(argv))


def run_call(call: Call, cwd: Path, timeout: float) -> str:
    """Run one call without a shell and return its stdout; raise CallFailed when it does not end with exit 0."""
    feed: dict[str, Any] = {"stdin": subprocess.DEVNULL}
    if call.stdin is not None:
        feed = {"input": json.dumps(call.stdin, ensure_ascii=False)}
    try:
        done = subprocess.run(
            list(call.argv), capture_output=True, text=True, timeout=timeout, cwd=cwd, check=False, **feed
        )
    except subprocess.TimeoutExpired as exc:
        raise CallFailed(call, f"timed out after {timeout:g} s") from exc
    except OSError as exc:
        raise CallFailed(call, f"{call.argv[0]} cannot start: {exc.strerror or exc}") from exc
    out, err = str(done.stdout), str(done.stderr)
    if done.returncode != 0:
        said = (err.strip() or out.strip())[-ERROR_CHARS:]
        raise CallFailed(call, f"exit {done.returncode}: {said}")
    return out


def created_entry(call: Call, answer: str, item: Item, settings: dict[str, Any]) -> dict[str, Any]:
    """What the state file keeps of a created item, read from the tracker's answer."""
    try:
        data = json.loads(answer)
    except json.JSONDecodeError as exc:
        raise CallFailed(call, f"the answer is not JSON: {answer[:ERROR_CHARS]}") from exc
    if settings["kind"] == "github":
        if not isinstance(data, dict) or not isinstance(data.get("number"), int) or not isinstance(data.get("id"), int):
            raise CallFailed(call, "the answer has no issue number and id")
        return {"id": data["number"], "api_id": data["id"], "url": data.get("html_url")}
    if not isinstance(data, dict) or not isinstance(data.get("id"), int):
        raise CallFailed(call, "the answer has no work item id")
    links = data.get("_links")
    page = links.get("html", {}).get("href") if isinstance(links, dict) else None
    return {"id": data["id"], "type": settings["types"][item.level], "url": page or data.get("url")}


# ---------------------------------------------------------------------------- the state file


def state_path(plan_path: Path) -> Path:
    return plan_path.with_name(f"{plan_path.stem}.state.json")


def load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"items": {}, "approvals": []}
    data = read_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("items"), dict):
        raise UsageError(f"{path} is not a state file of tracker.py")
    data.setdefault("approvals", [])
    return data


def save_state(path: Path, state: dict[str, Any]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def entries_of(plan: Plan, state: dict[str, Any]) -> Entries:
    """What exists: the state file's items, and the plan's items that carry an id."""
    entries: Entries = {k: dict(v) for k, v in state["items"].items() if isinstance(v, dict)}
    for item in plan.items:
        if item.id is not None and item.key not in entries:
            entries[item.key] = {"id": item.id, "existing": True, "linked": True}
    return entries


def left_to_do(item: Item, entries: Entries) -> list[str]:
    entry = entries.get(item.key)
    if entry is None:
        return ["create", "link"] if item.parent else ["create"]
    return ["link"] if item.parent and not entry.get("linked") else []


# ---------------------------------------------------------------------------- the commands


def plan_command(plan: Plan, settings: dict[str, Any], org: str | None) -> dict[str, Any]:
    entries = entries_of(plan, load_state(state_path(plan.path)))
    to_create = [i for i in plan.items if i.key not in entries]
    label_calls: list[dict[str, Any]] = []
    if settings["kind"] == "github" and to_create:
        wanted = unique(label for item in to_create for label in gh_labels(item, settings))
        label_calls = [gh_list_labels().as_json()]
        label_calls += [{**gh_create_label(name).as_json(), "when": "the label is missing"} for name in wanted]
    steps = []
    for item in plan.items:
        left = left_to_do(item, entries)
        calls = [create_call(item, settings, org).as_json()] if "create" in left else []
        calls += [link_call(item, entries, settings, org).as_json()] if "link" in left else []
        steps.append(
            {
                "key": item.key,
                "level": item.level,
                "title": item.title,
                "parent": item.parent,
                "tracker_name": settings["types"][item.level],
                "action": left[0] if left else "skip",
                "id": entries.get(item.key, {}).get("id"),
                "calls": calls,
            }
        )
    writable = settings["write"] == "approved"
    return {
        "status": "ok",
        "command": "plan",
        "plan": str(plan.path),
        "state": str(state_path(plan.path)),
        "tracker": settings,
        "apply": "allowed with --approved-by NAME" if writable else "refused: tracker.write is locked in the profile",
        "item_file": plan.item_file,
        "labels": label_calls,
        "steps": steps,
    }


def apply_command(
    plan: Plan,
    settings: dict[str, Any],
    repo: Path,
    approved_by: str,
    org: str | None,
    timeout: float,
    links_later: bool = False,
) -> tuple[dict[str, Any], int]:
    path = state_path(plan.path)
    state = load_state(path)
    recorded = (state.get("tracker"), state.get("project"))
    if recorded[0] is not None and recorded != (settings["kind"], settings["project"]):
        raise ProfileProblem(
            f"{path} records items of {recorded[0]} (project {recorded[1]!r}), but the profile names "
            f"{settings['kind']} (project {settings['project']!r}): ids of one tracker mean nothing in another"
        )
    state.update(plan=plan.path.name, tracker=settings["kind"], project=settings["project"])
    state["approvals"].append({"by": approved_by, "at": stamp()})
    save_state(path, state)
    entries = entries_of(plan, state)
    actions: list[dict[str, Any]] = []
    failed: dict[str, Any] | None = None
    try:
        to_create = [i for i in plan.items if i.key not in entries]
        if settings["kind"] == "github" and to_create:
            have = {name.casefold() for name in run_call(gh_list_labels(), repo, timeout).split()}
            for name in unique(label for item in to_create for label in gh_labels(item, settings)):
                if name.casefold() not in have:
                    run_call(gh_create_label(name), repo, timeout)
                    actions.append({"action": "label", "name": name})
        for item in plan.items:
            entry = entries.get(item.key)
            if entry is None:
                call = create_call(item, settings, org)
                entry = {**created_entry(call, run_call(call, repo, timeout), item, settings), "created": stamp()}
                entry["linked"] = item.parent is None
                entries[item.key] = state["items"][item.key] = entry
                save_state(path, state)
                actions.append({"action": "create", "key": item.key, "id": entry["id"], "url": entry.get("url")})
            else:
                actions.append({"action": "skip", "key": item.key, "id": entry["id"]})
            if item.parent is not None and not entry.get("linked"):
                run_call(link_call(item, entries, settings, org), repo, timeout)
                entry["linked"] = True
                state["items"][item.key] = entry
                save_state(path, state)
                actions.append({"action": "link", "key": item.key, "parent": item.parent})
    except CallFailed as exc:
        failed = {"call": list(exc.call.argv), "message": str(exc)}
        save_state(path, state)
    if links_later:
        written: dict[str, Any] = {"file": plan.item_file, "changed": False, "written": [], "later": True}
    else:
        written = write_back(plan, repo, entries, settings["kind"])
    left = {i.key: todo for i in plan.items if (todo := left_to_do(i, entries))}
    result = {
        "status": "failed" if failed else "done",
        "command": "apply",
        "plan": str(plan.path),
        "state": str(path),
        "approved_by": approved_by,
        "tracker": settings,
        "actions": actions,
        "item_file": written,
        "left": left,
    }
    if failed:
        result["failed"] = failed
    return result, EXIT_CALL if failed else 0


def links_command(plan: Plan, repo: Path) -> tuple[dict[str, Any], int]:
    """The recorded items' links written into the item file, from the state file alone; nothing is called."""
    problems = item_file_problems(plan, repo)
    if problems:
        return {"status": "invalid", "command": "links", "problems": problems}, EXIT_INVALID
    path = state_path(plan.path)
    state = load_state(path)
    kind = state.get("tracker")
    if not state["items"] or kind is None:
        written = {"file": plan.item_file, "changed": False, "written": []}
        note = "nothing is recorded yet: tracker.py apply has not written an item, so the file keeps no link"
        return {"status": "done", "command": "links", "state": str(path), "item_file": written, "note": note}, 0
    written = write_back(plan, repo, entries_of(plan, state), str(kind))
    result = {"status": "done", "command": "links", "state": str(path), "tracker": kind, "item_file": written}
    return result, 0


def status_command(plan: Plan) -> dict[str, Any]:
    path = state_path(plan.path)
    state = load_state(path)
    entries = entries_of(plan, state)
    items = []
    for item in plan.items:
        entry = entries.get(item.key, {})
        left = left_to_do(item, entries)
        items.append(
            {
                "key": item.key,
                "level": item.level,
                "title": item.title,
                "id": entry.get("id"),
                "url": entry.get("url"),
                "left": left,
            }
        )
    done = sum(1 for i in items if not i["left"])
    overall = "complete" if done == len(items) else "partial" if state["items"] else "not-started"
    return {
        "status": overall,
        "command": "status",
        "plan": str(plan.path),
        "state": str(path),
        "tracker": state.get("tracker"),
        "approvals": state["approvals"],
        "done": done,
        "total": len(items),
        "items": items,
    }


def parser() -> argparse.ArgumentParser:
    main_parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = main_parser.add_subparsers(dest="command", required=True)
    plan_file = argparse.ArgumentParser(add_help=False)
    plan_file.add_argument("plan", type=Path, help="the work-item plan (work-items-schema.json)")
    where = argparse.ArgumentParser(add_help=False)
    where.add_argument("--repo", type=Path, default=Path("."), help="the repository (default: here)")
    chosen = where.add_mutually_exclusive_group()
    chosen.add_argument("--profile", metavar="NAME", help="the named profile to use instead of the remote's")
    chosen.add_argument("--profile-json", type=Path, metavar="FILE", help="a profile saved before, or a run.json")
    where.add_argument("--org", metavar="URL", help="Azure DevOps: the organisation URL, passed to az as --org")
    later = argparse.ArgumentParser(add_help=False)
    later.add_argument(
        "--links-later",
        action="store_true",
        help="the item file is written later on the run's branch: neither check nor fill it; `links` does",
    )
    commands.add_parser("plan", parents=[plan_file, where, later], help="print what apply would create; call nothing")
    apply = commands.add_parser(
        "apply", parents=[plan_file, where, later], help="write the approved plan to the tracker"
    )
    links = commands.add_parser("links", parents=[plan_file], help="write the recorded links into the item file")
    links.add_argument("--repo", type=Path, required=True, help="the repository or worktree that holds the item file")
    apply.add_argument("--approved-by", required=True, metavar="NAME", help="the person who approved the plan")
    apply.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="seconds per call (default: 60)")
    commands.add_parser("status", parents=[plan_file], help="what exists and what is left; call nothing")
    return main_parser


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        plan, problems = load_plan(args.plan)
        if plan is None or (args.command == "status" and problems):
            result, code = {"status": "invalid", "command": args.command, "problems": problems}, EXIT_INVALID
        elif args.command == "status":
            result, code = status_command(plan), 0
        elif args.command == "links":
            if problems:
                result, code = {"status": "invalid", "command": "links", "problems": problems}, EXIT_INVALID
            elif not args.repo.resolve().is_dir():
                raise UsageError(f"{args.repo} is not a folder")
            else:
                result, code = links_command(plan, args.repo.resolve())
        else:
            repo = args.repo.resolve()
            if not repo.is_dir():
                raise UsageError(f"{args.repo} is not a folder")
            settings = tracker_settings(repo, args.profile_json, args.profile)
            check_usable(settings)
            problems += body_problems(plan) + ([] if args.links_later else item_file_problems(plan, repo))
            if problems:
                result, code = {"status": "invalid", "command": args.command, "problems": problems}, EXIT_INVALID
            elif args.command == "plan":
                result, code = plan_command(plan, settings, args.org), 0
            elif settings["write"] != "approved":
                reason = (
                    "tracker.write is locked in the profile: nothing is written to the tracker. Set "
                    'write = "approved" in the profile that should allow it, then apply the approved plan again.'
                )
                result, code = (
                    {"status": "refused", "command": "apply", "reason": reason, "tracker": settings},
                    EXIT_LOCKED,
                )
            elif not args.approved_by.strip():
                raise UsageError("--approved-by names the person who approved the plan")
            elif not args.timeout > 0:
                raise UsageError("--timeout must be more than 0 seconds")
            else:
                result, code = apply_command(
                    plan, settings, repo, args.approved_by.strip(), args.org, args.timeout, args.links_later
                )
    except UsageError as exc:
        print(f"tracker: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except ProfileProblem as exc:
        result, code = {"status": "profile-error", "message": str(exc), "profile_error": exc.detail}, EXIT_PROFILE
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
