#!/usr/bin/env python3
"""Render the report of a run from its records: report.md always, report.html at the architecture and epic level.

Usage:
    python3 report.py RUN_FOLDER [--html auto|yes|no] [--summary FILE|-] [--lang en|sr]

RUN_FOLDER is a run folder (ADR 0019): run.json, records/00-plan.json and records/NN-<skill>.json, and gates.json when
the gates ran. Every file is checked with record_check.py beside this script, with render_page.py beside it too, so
the blocks of every record's section have their cross-references checked here, at report time. Then one report model
is built and drawn twice by render_page.py: as Markdown (report.md) and, with --html yes, or --html auto (the default)
when the run's level is architecture or epic, as one self-contained HTML page (report.html), both in the run folder
(ADRs 0014, 0022).

The sections come from report-templates.json beside this script: the base of the plan's family (assessment, decision
and plan, execution, documentation), the sections of the run's level that fit the family, each naming the record
fields it reads, and the section template of each step's skill. Problem and approach is always first and the records
always last; Changes, Conflicts, Decisions and security and Problem appear only when the records hold data for them
(Problem: a step blocked, a gate at its limit, or a change taken back, work.rolled_back, ADR 0026). A run without a
plan is a run of one skill: the header, the problem and approach, its section and the records.

The language is the profile's language.reports in run.json (docs follows language.docs), or --lang; English when
neither says. Every word the report writes itself comes from the templates in that language (labels, nouns, and the
words render_page.py writes around a page); the content of the records stays as it was written.

The model writes only the summary and the recommendation: --summary FILE is that text, drawn at the top, and
--summary - reads it from standard input. This script keeps the text as summary.md in the run folder (unless FILE is
that file already), before it checks the records, so a refused run keeps it for the next try: the runner hands the
text over through a shell command and never needs a file tool, which Claude Code refuses to a subagent writing a report
file. Without it the report says the summary is not written yet. Every number comes from a record, and the same
records give the same report, byte for byte: nothing in it depends on the clock or on where the run folder lies.

JSON on stdout: {"md": path, "html": path or null, "summary": path or null, "lang": the language, "note": one line
with the link, for the person's notes}. Exit 1 with {"ok": false, "problems": [...]} when a file of the run fails its
check; exit 2 when the folder is not a run folder or a file cannot be read. Writes only summary.md, report.md and
report.html in the run folder. Standard library only.

Single source: shared/report.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from typing import Any

# JSON input is untyped by nature; record_check.py vouches for every shape before this script reads it, except the
# free `facts` keys a level area reads, which are read defensively.
Json = Any

TEMPLATES_FILE = "report-templates.json"
PAGE_SCHEMA = "page-schema.json"
RUN_FILE = "run.json"
RECORDS = "records"
GATES_FILE = "gates.json"
MARKDOWN, HTML, SUMMARY = "report.md", "report.html", "summary.md"
RECORD_FILE = re.compile(r"^(?P<step>\d{2})-(?P<skill>[a-z0-9]+(?:-[a-z0-9]+)*)\.json$")
HTML_LEVELS = ("architecture", "epic")
LANGUAGES = ("en", "sr")
DEFAULT_LANGUAGE = "en"
FOLLOW_DOCS = "docs"
SEVERITIES = ("high", "medium", "low", "info")
TONE_RANK = {"ok": 0, "info": 1, "warn": 2, "bad": 3}
STATUS_TONE = {"done": "ok", "needs-approval": "warn", "blocked": "bad"}
CLOSED = ("done", "blocked", "cancelled")
CURRENCY = "USD"
FAILURE_LIMIT = 3
WORK_VIEWS = ("work", "work.tests", "work.pull_request")


class Refused(Exception):
    """A file of the run that fails its check: exit 1."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


class CannotRead(Exception):
    """Not a run folder, a file that cannot be read, or a script or file missing beside this one: exit 2."""


# ---------------------------------------------------------------------------- the scripts and files beside this one


def _beside(name: str) -> ModuleType:
    path = Path(__file__).resolve().parent / name
    spec = importlib.util.spec_from_file_location(path.stem, path) if path.is_file() else None
    if spec is None or spec.loader is None:
        raise CannotRead(f"{name} is not beside {Path(__file__).name}; the report needs it")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reference(name: str) -> Json:
    """A JSON file shipped with this script: shared/ in the repository, references/ in a skill."""
    here = Path(__file__).resolve().parent
    for candidate in (here / name, here.parent / "references" / name):
        if candidate.is_file():
            return _read(candidate)
    raise CannotRead(f"{name} is neither beside {Path(__file__).name} nor in ../references")


def templates() -> Json:
    """report-templates.json: the bases, the level sections, the section templates and the words."""
    return reference(TEMPLATES_FILE)


def _read(path: Path) -> Json:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CannotRead(f"{path}: {exc}") from exc


# ---------------------------------------------------------------------------- the language and its words


def language(run: Json, asked: str | None = None) -> str:
    """--lang, else the profile's language.reports in run.json (docs: language.docs), else English."""
    if asked:
        return asked
    settings = run.get("profile", {}).get("settings", {}) if isinstance(run, dict) else {}
    chosen = settings.get("language", {}) if isinstance(settings, dict) else {}
    reports = chosen.get("reports") if isinstance(chosen, dict) else None
    if reports == FOLLOW_DOCS:
        reports = chosen.get("docs")
    return str(reports) if reports in LANGUAGES else DEFAULT_LANGUAGE


def plural_form(count: int, forms: list[str]) -> str:
    """The form of a counted word: two forms are one and other (English); three are one, few and many (Serbian:
    1, 21 zapis; 2-4, 22-24 zapisa; 0, 5-20, 25 zapisa)."""
    if len(forms) == 2:
        return forms[0] if count == 1 else forms[1]
    if count % 10 == 1 and count % 100 != 11:
        return forms[0]
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return forms[1]
    return forms[2]


class Words:
    """The words the report writes itself, in one language, from report-templates.json."""

    def __init__(self, tpl: Json, lang: str) -> None:
        self.lang = lang
        self.labels: dict[str, Json] = tpl["labels"]
        self.nouns: dict[str, Json] = tpl["nouns"]
        self.renderer_words: dict[str, Json] = tpl["renderer"]

    def __call__(self, key: str, **values: Any) -> str:
        """A label, with its placeholders filled."""
        return self.text(self.labels[key]).format(**values)

    def text(self, value: Json) -> str:
        """An en/sr pair in this language; a plain string as it is."""
        return str(value[self.lang]) if isinstance(value, dict) else str(value)

    def count(self, number: int, noun: str) -> str:
        """A number with its counted word: 1 record, 2 records; 1 zapis, 2 zapisa, 5 zapisa."""
        return f"{number:,} {plural_form(number, list(self.nouns[noun][self.lang]))}"

    def tone(self, tone: str) -> str:
        """The label of a verdict's tone, as render_page.py draws it in this language."""
        return self.text(self.renderer_words[f"tone.{tone}"])

    def renderer(self) -> dict[str, str]:
        """render_page.py's own words in this language."""
        return {key: self.text(value) for key, value in self.renderer_words.items()}


# ---------------------------------------------------------------------------- the run, checked


class Run:
    """A run folder read and checked: run.json, the plan, the step records in step order, gates.json."""

    def __init__(self, folder: Path, renderer: ModuleType) -> None:
        self.folder = folder
        if not (folder / RUN_FILE).is_file():
            raise CannotRead(f"{folder}: not a run folder (no {RUN_FILE})")
        checker = _beside("record_check.py")
        schemas = checker.Schemas(checker.schema_folder())
        problems: list[str] = []
        self.data: Json = _read(folder / RUN_FILE)
        problems += [f"{RUN_FILE}: {p}" for p in checker.check(self.data, "run", RUN_FILE, schemas, renderer)[0]]
        self.plan: Json = None
        self.plan_file = ""
        self.records: list[tuple[str, Json]] = []
        records = folder / RECORDS
        for path in sorted(records.glob("*.json")) if records.is_dir() else []:
            if not RECORD_FILE.match(path.name):
                continue
            data = _read(path)
            kind = checker.detect(data, path.name)
            errs = (
                ["a run.json, not a step record or a plan"]
                if kind == "run"
                else list(checker.check(data, kind, path.name, schemas, renderer)[0])
            )
            if not errs and isinstance(self.data, dict) and data["run"] != self.data.get("run"):
                errs = [f"{kind}.run: {data['run']} is another run"]
            if not errs and kind == "plan" and self.plan is not None:
                errs = [f"plan: a second plan; {self.plan_file} is the plan of this run"]
            problems += [f"{RECORDS}/{path.name}: {e}" for e in errs]
            if errs:
                continue
            if kind == "plan":
                self.plan, self.plan_file = data, path.name
            else:
                self.records.append((path.name, data))
        if problems:
            raise Refused(problems)
        self.gates: Json = _read(folder / GATES_FILE) if (folder / GATES_FILE).is_file() else None

    @property
    def level(self) -> str | None:
        level = self.data.get("level") or (self.plan["level"]["name"] if self.plan else None)
        return str(level) if level else None

    @property
    def costs(self) -> list[Json]:
        return ([self.plan["cost"]] if self.plan else []) + [r["cost"] for _, r in self.records]

    def gate_entries(self) -> list[tuple[str, Json]]:
        """(command, entry) of gates.json, when it holds the shape gates.py writes."""
        gates = self.gates.get("gates") if isinstance(self.gates, dict) else None
        if not isinstance(gates, dict):
            return []
        return [(str(c), e) for c, e in gates.items() if isinstance(e, dict) and isinstance(e.get("failures"), int)]

    def gate_limit(self) -> int:
        limit = self.gates.get("limit") if isinstance(self.gates, dict) else None
        return limit if isinstance(limit, int) and not isinstance(limit, bool) and limit > 0 else FAILURE_LIMIT

    def rolled_back(self) -> list[tuple[str, Json]]:
        """The records whose change was taken back (work.rolled_back, ADR 0026)."""
        return [(n, r) for n, r in self.records if "rolled_back" in r.get("work", {})]

    def test_results(self) -> dict[str, str]:
        """The last result of every test command the records ran, in step order."""
        return {t["command"]: t["result"] for _, r in self.records for t in r.get("work", {}).get("tests", [])}


# ---------------------------------------------------------------------------- small pieces of text


def _where(place: Json) -> str:
    path = place.get("file", place.get("document", ""))
    return f"{path}:{place['line']}" if "line" in place else str(path)


def _number(value: float) -> str:
    return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"


def _money(costs: list[Json]) -> str:
    totals: dict[str, float] = {}
    for cost in costs:
        currency = str(cost.get("currency", CURRENCY))
        totals[currency] = totals.get(currency, 0.0) + float(cost["money"])
    return "; ".join(f"{c} {v:,.2f}" for c, v in sorted(totals.items())) or f"{CURRENCY} 0.00"


def _cost_text(w: Words, costs: list[Json]) -> str:
    tokens = sum(int(c["tokens"]) for c in costs)
    minutes = sum(float(c["minutes"]) for c in costs)
    return w("cost_text", money=_money(costs), tokens=w.count(tokens, "token"), minutes=_number(round(minutes, 2)))


def _chapter_id(record: Json) -> str:
    return f"step-{record['step']}-{record['skill']}"


def _step_link(record: Json) -> str:
    return f"[{record['step']}](#{_chapter_id(record)})"


def _source(name: str) -> str:
    return f"[{name}]({RECORDS}/{name})"


def _code(value: str) -> str:
    return f"`{value}`"


def _finding(w: Words, finding: Json, record: Json | None = None) -> Json:
    """A record's finding as an item of the page's findings block; a guess carries its tag."""
    where = _where(finding["where"])
    if record is not None:
        where += w("finding.at_step", step=record["step"], skill=record["skill"])
    item: Json = {"severity": finding["severity"], "title": finding["title"], "where": where}
    evidence = finding["evidence"] + (f" [{w('guess_tag')}]" if finding["tag"] == "guess" else "")
    item["evidence"] = evidence
    for key in ("fix", "status", "reason"):
        if key in finding:
            item[key] = finding[key]
    return item


def _counts(findings: list[Json]) -> dict[str, int]:
    counts = {s: 0 for s in SEVERITIES}
    for finding in findings:
        counts[finding["severity"]] += 1
    return counts


def _facts_text(w: Words, facts: Json) -> list[list[Json]]:
    """A record's facts as label: value pairs: a number or a line as it is, a list by its length."""
    pairs: list[list[Json]] = []
    for key, value in facts.items():
        if isinstance(value, bool):
            value = w("yes") if value else w("no")
        elif isinstance(value, list):
            value = w.count(len(value), "item")
        elif isinstance(value, dict):
            value = ", ".join(str(k) for k in value) or w("empty")
        elif value is None:
            value = w("none")
        pairs.append([key.replace("_", " "), value])
    return pairs


def _items(record: Json, key: str) -> list[Json]:
    """The items of a record's fact that a level area reads as a table: the objects of a list, nothing else."""
    value = record["facts"].get(key)
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _holds(record: Json, field: str) -> bool:
    """Whether a record holds data for one field a level area reads."""
    work = record.get("work", {})
    if field == "work":
        return "work" in record
    if field == "work.tests":
        return bool(work.get("tests"))
    if field == "work.pull_request":
        return "pull_request" in work or "publish" in work
    return field.startswith("facts.") and bool(_items(record, field.split(".", 1)[1]))


# ---------------------------------------------------------------------------- the sections


class Report:
    """One report model of a run: the page JSON that render_page.py draws as Markdown and as HTML."""

    def __init__(self, run: Run, tpl: Json, renderer: ModuleType, summary: str | None, lang: str = "en") -> None:
        self.run = run
        self.tpl = tpl
        self.renderer = renderer
        self.summary = summary
        self.w = Words(tpl, lang)
        self.findings = [(r, f) for _, r in run.records for f in r["findings"]]
        family = run.plan["family"] if run.plan else None
        self.base_missing = family is not None and family not in tpl["bases"]
        self.base_name: str | None = None
        if run.plan is None:
            self.base = tpl["single"]
        else:
            self.base_name = family if family in tpl["bases"] else "assessment"
            self.base = tpl["bases"][self.base_name]

    def col(self, *names: str) -> list[Json]:
        """Column names, in the report's language."""
        return [self.w(f"col.{name}") for name in names]

    # -- the page

    def page(self) -> Json:
        w, run = self.w, self.run.data
        sections: list[Json] = []
        for entry in self.base["sections"]:
            sections += self.part(entry)
        meta: dict[str, Json] = {
            w("meta.run"): run["run"],
            w("meta.process"): run["process"],
            w("meta.level"): self.run.level or w("not_set"),
            w("meta.repository"): run["repo"],
            w("meta.date"): run["started"][:10],
            w("meta.commit"): run.get("commit", w("not_recorded")),
            w("meta.status"): run["status"],
            w("meta.cost"): _money(self.run.costs),
        }
        tones = [r["verdict"].get("tone", "info") for _, r in self.run.records]
        tone = max(tones, key=lambda t: TONE_RANK[t]) if tones and self.summary else "info"
        count = len(self.run.records) + (1 if self.run.plan else 0)
        return {
            "skill": "report",
            "title": self.title(),
            "subtitle": self.intro(count),
            "meta": meta,
            "verdict": {"text": self.summary or w("no_summary"), "tone": tone},
            "stats": self.stats(),
            "sections": sections,
            "footer": w("footer", records=w.count(count, "record"), run=run["run"], guess=w("guess_tag")),
        }

    def title(self) -> str:
        run = self.run.data
        if self.run.plan is None and self.run.records:
            name = self.run.records[0][1]["section"]["title"]
        else:
            name = run["process"].replace("-", " ").capitalize()
        return self.w("title", name=name, repo=run["repo"])

    def intro(self, count: int) -> str:
        w, run = self.w, self.run.data
        if self.run.plan is None:
            skills = ", ".join(_code(r["skill"]) for _, r in self.run.records) or w("intro.nothing_yet")
            what = w("intro.single", skills=skills)
        else:
            what = w("intro.process", family=self.run.plan["family"], level=self.run.plan["level"]["name"])
        records = w.count(count, "record")
        steps = w.count(len(self.run.records), "step")
        made = w("intro.made_plan", records=records, steps=steps) if self.run.plan else records
        return w("intro", run=run["run"], what=what, made=made)

    def stats(self) -> list[Json]:
        w = self.w
        findings = [f for _, f in self.findings]
        counts = _counts(findings)
        guesses = sum(1 for f in findings if f["tag"] == "guess")
        open_items = sum(len(r["open"]) for _, r in self.run.records) + (
            len(self.run.plan["open"]) if self.run.plan else 0
        )
        costs = self.run.costs
        stats: list[Json] = []
        if self.run.plan:
            statuses = {r["status"] for _, r in self.run.records}
            tone = "bad" if "blocked" in statuses else "warn" if "needs-approval" in statuses else "info"
            value = w("stat.steps_value", done=len(self.run.records), planned=len(self.run.plan["steps"]))
            stats.append({"label": w("stat.steps"), "value": value, "note": w("stat.steps_note"), "tone": tone})
        stats += [
            {"label": w("stat.high"), "value": counts["high"], "tone": "bad" if counts["high"] else "ok"},
            {
                "label": w("stat.findings"),
                "value": len(findings),
                "note": f"{w.count(len(findings) - guesses, 'fact')}, {w.count(guesses, 'guess')}",
            },
            {"label": w("stat.open"), "value": open_items, "tone": "warn" if open_items else "ok"},
        ]
        cost: Json = {"label": w("stat.cost"), "value": _money(costs)}
        if self.run.plan and "estimate" in self.run.plan:
            cost["note"] = w("stat.estimate", money=_money([self.run.plan["estimate"]]))
        minutes = sum(float(c["minutes"]) for c in costs)
        tokens = sum(int(c["tokens"]) for c in costs)
        time = {
            "label": w("stat.time"),
            "value": w("minutes", minutes=_number(round(minutes, 2))),
            "note": w.count(tokens, "token"),
        }
        return [*stats, cost, time]

    def part(self, entry: Json) -> list[Json]:
        """The sections one entry of the base gives: none, one, or several (the level sections, the chapters)."""
        name, always = entry["part"], entry["when"] == "always"
        title = self.w.text(entry.get("title") or self.tpl["parts"][name].get("title", ""))
        if name == "problem":
            return [self.problem()]
        if name == "level":
            return self.level_sections()
        if name == "chapters":
            return [self.chapter(file, record) for file, record in self.run.records]
        if name == "records":
            return [self.records()]
        builders = {
            "decisions-and-security": self.decisions_and_security,
            "findings": self.findings_section,
            "changes": self.changes,
            "conflicts": self.conflicts,
            "postmortem": self.postmortem,
        }
        section = builders[name](always)
        if section is None:
            return []
        section["title"] = title
        if entry.get("intro"):
            section["intro"] = self.w.text(entry["intro"])
        return [section]

    # -- problem and approach

    def problem(self) -> Json:
        w, plan = self.w, self.run.plan
        title = w.text(self.tpl["parts"]["problem"]["title"])
        blocks: list[Json] = []
        if plan is None:
            first = self.run.records[0][1] if self.run.records else None
            blocks.append(
                {"type": "text", "text": w("asked", ask=first["input"]["ask"] if first else w("no_record_yet"))}
            )
            approach: list[list[Json]] = []
            for _, record in self.run.records:
                value = w("kv.skill_value", skill=record["skill"], version=record["version"], step=record["step"])
                approach.append([w("kv.skill"), value])
            approach += [
                [w("kv.run"), w("kv.run_alone")],
                [w("kv.level"), self.run.level or w("not_set")],
                [w("kv.profile"), self.run.data["profile"]["name"]],
                [w("kv.spent"), _cost_text(w, self.run.costs)],
            ]
            blocks.append({"type": "kv", "title": w("approach"), "items": approach})
            return {"id": "problem-and-approach", "title": title, "blocks": blocks}
        template, level = plan["template"], plan["level"]
        blocks.append({"type": "text", "text": w("asked", ask=plan["input"]["ask"])})
        chosen = w(f"chosen.{template['chosen_by']}")
        approach = [
            [w("kv.process"), f"`{template['name']}`, {chosen}: {template['why']}"],
            [w("kv.family"), plan["family"]],
            [w("kv.level"), f"{level['name']}: {level['rule']}"],
            [w("kv.profile"), self.run.data["profile"]["name"]],
        ]
        if "estimate" in plan:
            approach.append([w("kv.estimate"), _cost_text(w, [plan["estimate"]])])
        approach.append([w("kv.spent"), _cost_text(w, self.run.costs)])
        blocks.append({"type": "kv", "title": w("approach"), "items": approach})
        if self.base_missing:
            text = w("base_missing", file=TEMPLATES_FILE, family=plan["family"])
            blocks.append({"type": "callout", "tone": "warn", "text": text})
        blocks.append(self.steps_table())
        blocks.append(self.deviations())
        if plan["gates"]:
            rows = [[g["name"], g["after"], f"`{g['check']}`"] for g in plan["gates"]]
            columns = self.col("gate", "after", "check")
            blocks.append({"type": "table", "title": w("gates"), "columns": columns, "rows": rows})
        entries = self.run.gate_entries()
        if entries:
            rows = [
                [f"`{c}`", e.get("name", ""), e.get("runs", ""), e["failures"], e.get("last", "")] for c, e in entries
            ]
            gate_title = w("gate_results", file=GATES_FILE, failures=w.count(self.run.gate_limit(), "failure"))
            columns = self.col("command", "gate", "runs", "failures", "last")
            blocks.append({"type": "table", "title": gate_title, "columns": columns, "rows": rows})
        rows = [[a["point"], a["status"], a.get("at", ""), a.get("note", "")] for a in plan["approvals"]]
        columns = self.col("point", "status", "at", "note")
        blocks.append({"type": "table", "title": w("approvals"), "columns": columns, "rows": rows})
        if plan["open"]:
            blocks.append({"type": "list", "title": w("plan_open"), "items": list(plan["open"])})
        return {"id": "problem-and-approach", "title": title, "blocks": blocks}

    def steps_table(self) -> Json:
        w, plan = self.w, self.run.plan
        recorded = {r["step"]: r for _, r in self.run.records}
        closed = self.run.data["status"] in CLOSED
        rows: list[tuple[str, list[Json]]] = []
        planned = set()
        for step in plan["steps"]:
            planned.add(step["step"])
            record = recorded.get(step["step"])
            if record is None:
                cell, status = step["step"], w("not_run") if closed else w("not_run_yet")
            elif record["skill"] != step["skill"]:
                cell, status = _step_link(record), w("ran_instead", status=record["status"], skill=record["skill"])
            else:
                cell, status = _step_link(record), record["status"]
            reads = ", ".join(step["reads"]) or w("nothing")
            row = [cell, f"`{step['skill']}`", step.get("phase", ""), step.get("parallel", ""), reads, status]
            rows.append((step["step"], row))
        for _, record in self.run.records:
            if record["step"] not in planned:
                reads = ", ".join(record["input"]["reads"]) or w("nothing")
                status = w("not_in_plan", status=record["status"])
                rows.append((record["step"], [_step_link(record), f"`{record['skill']}`", "", "", reads, status]))
        return {
            "type": "table",
            "title": w("steps"),
            "columns": self.col("step", "skill", "phase", "parallel", "reads", "status"),
            "rows": [row for _, row in sorted(rows, key=lambda r: r[0])],
        }

    def deviations(self) -> Json:
        w, plan = self.w, self.run.plan
        rows: list[list[Json]] = [
            [d["action"], f"`{d['skill']}`", f"`{d['replaces']}`" if "replaces" in d else "", d["why"]]
            for d in plan["deviations"]
        ]
        by_step = {s["step"]: s for s in plan["steps"]}
        recorded = {r["step"]: r for _, r in self.run.records}
        seen: dict[str, str] = {}  # skill -> its first step in this run
        for _, record in self.run.records:
            step = by_step.get(record["step"])
            if step is None:
                earlier = seen.get(record["skill"])
                why = w("dev.second_run", skill=record["skill"], step=earlier) if earlier else w("dev.added")
                rows.append(["add", f"`{record['skill']}`", "", why])
            elif step["skill"] != record["skill"]:
                rows.append(["swap", f"`{record['skill']}`", f"`{step['skill']}`", w("dev.swapped")])
            seen.setdefault(record["skill"], record["step"])
        status = self.run.data["status"]
        if status in CLOSED:
            why = w(f"dev.drop.{status}")
            rows += [["drop", f"`{s['skill']}`", "", why] for s in plan["steps"] if s["step"] not in recorded]
        if not rows:
            return {"type": "text", "title": w("deviations"), "text": w("dev.none")}
        columns = self.col("action", "skill", "replaces", "why")
        return {"type": "table", "title": w("deviations"), "columns": columns, "rows": rows}

    # -- the base and situational sections

    def decisions_and_security(self, always: bool) -> Json | None:
        w = self.w
        decisions = [(r, d) for _, r in self.run.records for d in r["decisions"]]
        high = [(r, f) for r, f in self.findings if f["severity"] == "high"]
        if not decisions and not high and not always:
            return None
        blocks: list[Json] = []
        if decisions:
            rows = [
                [d["title"], d["chosen"], d.get("because", ""), d.get("adr", ""), _step_link(r)] for r, d in decisions
            ]
            columns = self.col("decision", "chosen", "because", "adr", "step")
            blocks.append({"type": "table", "title": w("decisions"), "columns": columns, "rows": rows})
        if high:
            items = [_finding(w, f, r) for r, f in high]
            blocks.append({"type": "findings", "title": w("high_lifted"), "items": items})
        if not blocks:
            blocks.append({"type": "text", "text": w("no_decision_no_high")})
        return {"id": "decisions-and-security", "intro": w("decisions.intro"), "blocks": blocks}

    def findings_section(self, always: bool) -> Json | None:
        w = self.w
        if not self.findings and not always:
            return None
        if not self.run.records:
            return {"id": "findings", "blocks": [{"type": "text", "text": w("no_record_yet")}]}
        rows: list[list[Json]] = []
        totals = [0] * 6
        for _, record in self.run.records:
            counts = _counts(record["findings"])
            guesses = sum(1 for f in record["findings"] if f["tag"] == "guess")
            numbers = [*(counts[s] for s in SEVERITIES), len(record["findings"]) - guesses, guesses]
            totals = [a + b for a, b in zip(totals, numbers, strict=True)]
            rows.append([_step_link(record), f"`{record['skill']}`", *numbers])
        rows.append([w("total"), "", *totals])
        columns = self.col("step", "skill", "high", "medium", "low", "info", "facts", "guesses")
        blocks: list[Json] = [{"type": "table", "columns": columns, "rows": rows}]
        if not self.findings:
            blocks.insert(0, {"type": "text", "text": w("nothing_found")})
        return {"id": "findings", "intro": w("findings.intro"), "blocks": blocks}

    def changes(self, always: bool) -> Json | None:
        w = self.w
        work = [(r, r["work"]) for _, r in self.run.records if "work" in r]
        if not work and not always:
            return None
        if not work:
            return {"id": "changes", "blocks": [{"type": "text", "text": w("no_change")}]}
        rows: list[list[Json]] = []
        tests: list[list[Json]] = []
        files: set[str] = set()
        for record, done in work:
            results = [t["result"] for t in done["tests"]]
            summary = ", ".join(f"{results.count(r)} {r}" for r in ("pass", "fail", "error") if r in results)
            rows.append(
                [
                    _step_link(record),
                    f"`{record['skill']}`",
                    f"`{done['branch']}`",
                    f"`{done['commit']}`" if "commit" in done else "",
                    len(done["files"]),
                    summary or w("none"),
                    self.pull_request_of(done),
                ]
            )
            tests += [
                [_step_link(record), f"`{t['command']}`", t["result"], t.get("summary", "")] for t in done["tests"]
            ]
            files.update(done["files"])
        folders: dict[str, int] = {}
        for name in files:
            parts = Path(name).parts
            folder = parts[0] if len(parts) > 1 else w("top_level")
            folders[folder] = folders.get(folder, 0) + 1
        columns = self.col("step", "skill", "branch", "commit", "files", "tests", "pull_request")
        blocks: list[Json] = [
            {"type": "table", "columns": columns, "rows": rows},
            {
                "type": "table",
                "title": w("files_by_folder", files=w.count(len(files), "file")),
                "columns": self.col("folder", "files"),
                "rows": [[f"`{f}`", n] for f, n in sorted(folders.items())],
            },
        ]
        if tests:
            columns = self.col("step", "command", "result", "summary")
            blocks.append({"type": "table", "title": w("tests"), "columns": columns, "rows": tests})
        rolled = self.run.rolled_back()
        if rolled:
            rows = []
            for _, record in rolled:
                done, back = record["work"], record["work"]["rolled_back"]
                change = f"`{done['commit']}`" if "commit" in done else ""
                rows.append([_step_link(record), f"`{record['skill']}`", change, f"`{back['commit']}`", back["at"]])
                rows[-1].append(back["why"])
            columns = self.col("step", "skill", "change", "taken_back_by", "at", "why")
            blocks.append({"type": "table", "title": w("rolled_back"), "columns": columns, "rows": rows})
        return {"id": "changes", "intro": w("changes.intro"), "blocks": blocks}

    def conflict_rows(self) -> list[list[Json]]:
        """Where the records disagree: the same place with another severity or cause, and a gate's last result."""
        w = self.w
        files = {r["step"]: name for name, r in self.run.records}
        places: dict[tuple[str, str, int], list[tuple[Json, Json]]] = {}
        for record, finding in self.findings:
            where = finding["where"]
            key = ("file" if "file" in where else "document", _where(where), where.get("line", 0))
            places.setdefault(key, []).append((record, finding))
        rows: list[list[Json]] = []
        for (_, place, _), found in places.items():
            if len({r["step"] for r, _ in found}) < 2:
                continue
            what = []
            if len({f["severity"] for _, f in found}) > 1:
                what.append(w("on.severity"))
            if len({f["title"].strip().lower() for _, f in found}) > 1:
                what.append(w("on.cause"))
            if not what:
                continue
            says = "; ".join(
                w("says.finding", step=r["step"], skill=r["skill"], severity=f["severity"], title=f["title"])
                for r, f in found
            )
            sources = ", ".join(sorted({_source(files[r["step"]]) for r, _ in found}))
            rows.append([f"`{place}`", w("on.and").join(what), says, sources])
        latest: dict[str, tuple[str, Json, Json]] = {}
        for name, record in self.run.records:
            for test in record.get("work", {}).get("tests", []):
                latest[test["command"]] = (name, record, test)
        for command, entry in self.run.gate_entries():
            if command in latest and entry.get("last") and entry["last"] != latest[command][2]["result"]:
                name, record, test = latest[command]
                says = w(
                    "says.gate",
                    file=GATES_FILE,
                    last=entry["last"],
                    failures=w.count(entry["failures"], "failure"),
                    step=record["step"],
                    skill=record["skill"],
                    result=test["result"],
                )
                sources = f"[{GATES_FILE}]({GATES_FILE}), {_source(name)}"
                rows.append([w("gate_place", command=command), w("on.gate"), says, sources])
        return rows

    def conflicts(self, always: bool) -> Json | None:
        rows = self.conflict_rows()
        if not rows and not always:
            return None
        if not rows:
            return {"id": "conflicts", "blocks": [{"type": "text", "text": self.w("no_conflict")}]}
        columns = self.col("place", "disagree", "says", "records")
        table = {"type": "table", "columns": columns, "rows": rows}
        return {"id": "conflicts", "intro": self.w("conflicts.intro"), "blocks": [table]}

    def postmortem(self, always: bool) -> Json | None:
        w = self.w
        blocked = [(n, r) for n, r in self.run.records if r["status"] == "blocked"]
        rolled = self.run.rolled_back()
        limit = self.run.gate_limit()
        failed = [(c, e) for c, e in self.run.gate_entries() if e["failures"] >= limit]
        if not blocked and not failed and not rolled and not always:
            return None
        if not blocked and not failed and not rolled:
            return {"id": "problem", "blocks": [{"type": "text", "text": w("pm.none")}]}
        what = [w("pm.blocked", step=r["step"], skill=r["skill"]) for _, r in blocked]
        what += [w("pm.gate", command=c, times=w.count(e["failures"], "time"), limit=limit) for c, e in failed]
        for _, record in rolled:
            done = record["work"]
            back = done["rolled_back"]
            change = f" (`{done['commit']}`)" if "commit" in done else ""
            what.append(
                w(
                    "pm.rolled",
                    step=record["step"],
                    skill=record["skill"],
                    change=change,
                    at=back["at"],
                    commit=back["commit"],
                )
            )
        happened: list[list[Json]] = [[w("pm.what"), " ".join(what)]]
        if blocked:
            happened.append([w("pm.when"), blocked[0][1]["ended"]])
        elif rolled:
            happened.append([w("pm.when"), rolled[0][1]["work"]["rolled_back"]["at"]])
        happened.append([w("pm.run_status"), self.run.data["status"]])
        timeline: list[Json] = []
        if self.run.plan:
            approved = [a for a in self.run.plan["approvals"] if a["point"] == "plan" and a["status"] == "approved"]
            text = w("pm.approved_at", at=approved[0]["at"]) if approved and "at" in approved[0] else w("pm.the_plan")
            timeline.append(
                {"title": f"00 plan: {self.run.plan['status']}", "where": self.run.plan["ended"], "text": text}
            )
        for _, record in self.run.records:
            back = record.get("work", {}).get("rolled_back")
            if back:
                title = w("pm.rolled_title", step=record["step"], skill=record["skill"], commit=back["commit"])
                timeline.append({"title": title, "where": back["at"], "text": back["why"]})
            title = f"{record['step']} {record['skill']}: {record['status']}"
            timeline.append({"title": title, "where": record["ended"], "text": record["verdict"]["text"]})
        for command, entry in failed:
            timeline.append(
                {
                    "title": w("pm.gate_title", command=command, failures=w.count(entry["failures"], "failure")),
                    "where": str(self.run.gates.get("updated", GATES_FILE)),
                    "text": w("pm.last_result", last=entry.get("last", w("not_recorded"))),
                }
            )
        blocks: list[Json] = [
            {"type": "kv", "items": happened},
            {"type": "steps", "title": w("pm.timeline"), "items": timeline},
        ]
        for _, record in blocked:
            cause = record["verdict"]["text"]
            if record["open"]:
                cause += "\n\n" + w("pm.still_open", items=" ".join(record["open"]))
            title = w("pm.cause", step=record["step"])
            blocks.append({"type": "callout", "title": title, "tone": "bad", "text": cause})
        for _, record in rolled:
            title = w("pm.rolled_cause", step=record["step"])
            blocks.append(
                {"type": "callout", "title": title, "tone": "warn", "text": record["work"]["rolled_back"]["why"]}
            )
        stopped = {r["step"]: r for _, r in [*blocked, *rolled]}
        now = [
            w("pm.proposes", step=r["step"], skill=r["next"]["skill"], why=r["next"]["why"])
            for _, r in sorted(stopped.items())
            if "next" in r
        ]
        now.append(w("pm.back_to_planner"))
        blocks.append({"type": "list", "title": w("pm.what_now"), "items": now})
        return {"id": "problem", "intro": w("pm.intro"), "blocks": blocks}

    # -- the level sections and the chapters

    def level_sections(self) -> list[Json]:
        """The sections of the run's level that fit its family, each from the records that cover it."""
        w = self.w
        sections: list[Json] = []
        for area in self.tpl["levels"].get(self.run.level or "", []):
            if self.base_name not in area["families"]:
                continue
            found = self.covering(area)
            if not found and area["when"] != "always":
                continue
            blocks: list[Json] = []
            if found:
                rows = []
                for _, record in found:
                    counts = _counts(record["findings"])
                    verdict = f"**{w.tone(record['verdict'].get('tone', 'info'))}** {record['verdict']['text']}"
                    row = [_step_link(record), f"`{record['skill']}`", record["status"], verdict]
                    rows.append([*row, counts["high"], counts["medium"], counts["low"]])
                columns = self.col("step", "skill", "status", "verdict", "high", "medium", "low")
                blocks.append({"type": "table", "title": w("covered_by"), "columns": columns, "rows": rows})
                for field in area["reads"]:
                    blocks += self.read(field, found)
            blocks += self.not_covered(area, found)
            blocks += self.not_run(area)
            if area["not_covered"]:
                items = [w.text(item) for item in area["not_covered"]]
                blocks.append({"type": "list", "title": w("not_in_catalogue"), "items": items})
            section = {"id": f"level-{area['id']}", "title": w.text(area["title"]), "blocks": blocks}
            if area.get("intro"):
                section["intro"] = w.text(area["intro"])
            sections.append(section)
        return sections

    def covering(self, area: Json) -> list[tuple[str, Json]]:
        """The records that cover an area: those of its skills, and with covered_by data any record that holds a
        field it reads."""
        by_data = area["covered_by"] == "data"
        return [
            (n, r)
            for n, r in self.run.records
            if r["skill"] in area["skills"] or (by_data and any(_holds(r, f) for f in area["reads"]))
        ]

    def not_covered(self, area: Json, found: list[tuple[str, Json]]) -> list[Json]:
        """What to say of the steps an area still waits for, or of an area no record covers."""
        w = self.w
        recorded = {r["step"] for _, r in self.run.records}
        steps = self.run.plan["steps"] if self.run.plan else []
        waiting = [s for s in steps if s["skill"] in area["skills"] and s["step"] not in recorded]
        if waiting and self.run.data["status"] not in CLOSED:
            names = ", ".join(f"{s['step']} `{s['skill']}`" for s in waiting)
            lead = w("still_to_run") if found else w("not_covered_yet")
            text = w("waiting.one" if len(waiting) == 1 else "waiting.many", lead=lead, names=names)
            return [{"type": "callout", "tone": "info", "text": text}]
        if found:
            return []
        if area["skills"]:
            text = w("no_step_covered", names=", ".join(_code(s) for s in area["skills"][:4]))
        else:
            text = w("no_record_holds", fields=", ".join(_code(f) for f in area["reads"]))
        return [{"type": "callout", "tone": "warn", "text": text}]

    def not_run(self, area: Json) -> list[Json]:
        """What an area expects from skills of the catalogue (`expects`) that no record of this run holds, unless the
        plan still waits for that step."""
        ran = {r["skill"] for _, r in self.run.records}
        recorded = {r["step"] for _, r in self.run.records}
        steps = self.run.plan["steps"] if self.run.plan and self.run.data["status"] not in CLOSED else []
        waiting = {s["skill"] for s in steps if s["step"] not in recorded}
        items = [self.w.text(e["text"]) for e in area.get("expects", []) if e["skill"] not in ran | waiting]
        return [{"type": "list", "title": self.w("not_in_run"), "items": items}] if items else []

    def read(self, field: str, found: list[tuple[str, Json]]) -> list[Json]:
        """The blocks one field a level area reads gives, from the records that cover the area."""
        if field.startswith("facts.") and field in self.tpl["reads"]:
            return self.fact_table(field, found)
        if field == "work":
            return self.change_view(found)
        if field == "work.tests":
            return self.tests_view(found)
        if field == "work.pull_request":
            return self.pull_request_view(found)
        raise Refused([f"report: {TEMPLATES_FILE} has a level area that reads {field}, which report.py does not draw"])

    def cell(self, item: Json, column: Json) -> Json:
        """One cell of a fact table: the item's key as text or a number, or the result of the test it names."""
        if "result_of" in column:
            return self.run.test_results().get(str(item.get(column["result_of"])), self.w("no_test_run"))
        value = item.get(column["key"])
        if isinstance(value, bool):
            return self.w("yes") if value else self.w("no")
        if isinstance(value, (str, int, float)):
            return value
        if isinstance(value, list):
            return ", ".join(str(v) for v in value if isinstance(v, (str, int, float)) and not isinstance(v, bool))
        return ""

    def fact_table(self, field: str, found: list[tuple[str, Json]]) -> list[Json]:
        """A table of one fact (a joining fact of ADR 0003, or a key a level area reads), each row with its step."""
        spec = self.tpl["reads"][field]
        key = field.split(".", 1)[1]
        columns = [self.w.text(c["title"]) for c in spec["columns"]] + self.col("step")
        rows = [
            [*(self.cell(item, c) for c in spec["columns"]), _step_link(r)] for _, r in found for item in _items(r, key)
        ]
        return (
            [{"type": "table", "title": self.w.text(spec["title"]), "columns": columns, "rows": rows}] if rows else []
        )

    def change_view(self, found: list[tuple[str, Json]]) -> list[Json]:
        """The change of each record that holds work: branch, commit, whether it was taken back, and its files."""
        w = self.w
        rows: list[list[Json]] = []
        files: dict[str, list[str]] = {}
        for _, record in found:
            done = record.get("work")
            if done is None:
                continue
            back = done.get("rolled_back")
            taken = w("rolled_value", at=back["at"], commit=back["commit"], why=back["why"]) if back else ""
            commit = f"`{done['commit']}`" if "commit" in done else ""
            rows.append([_step_link(record), f"`{record['skill']}`", f"`{done['branch']}`", commit, taken])
            for name in done["files"]:
                files.setdefault(name, []).append(record["step"])
        if not rows:
            return []
        columns = self.col("step", "skill", "branch", "commit", "taken_back")
        blocks: list[Json] = [{"type": "table", "title": w("branch_and_commit"), "columns": columns, "rows": rows}]
        if files:
            listed = [[f"`{name}`", ", ".join(steps)] for name, steps in sorted(files.items())]
            blocks.append(
                {"type": "table", "title": w("files_changed"), "columns": self.col("file", "step"), "rows": listed}
            )
        return blocks

    def tests_view(self, found: list[tuple[str, Json]]) -> list[Json]:
        """Every test the covering records ran, with its result."""
        rows = [
            [_step_link(r), f"`{t['command']}`", t["result"], t.get("summary", "")]
            for _, r in found
            for t in r.get("work", {}).get("tests", [])
        ]
        columns = self.col("step", "command", "result", "summary")
        return [{"type": "table", "title": self.w("tests"), "columns": columns, "rows": rows}] if rows else []

    def pull_request_view(self, found: list[tuple[str, Json]]) -> list[Json]:
        """Each pull request, its branch, the branch it merges into (the profile's target) and the merge approval."""
        w = self.w
        settings = self.run.data["profile"].get("settings", {})
        target = settings.get("git", {}).get("target")
        into = f"`{target}`" if target else w("not_recorded")
        approvals = self.run.plan["approvals"] if self.run.plan else []
        merge = ", ".join(a["status"] for a in approvals if a["point"] == "merge") or w("merge.none")
        rows = [
            [_step_link(r), self.pull_request_of(r["work"]), f"`{r['work']['branch']}`", into, merge]
            for _, r in found
            if {"pull_request", "publish"} & set(r.get("work", {}))
        ]
        columns = self.col("step", "pull_request", "branch", "into", "merge")
        return [{"type": "table", "title": w("pull_requests"), "columns": columns, "rows": rows}] if rows else []

    def pull_request_of(self, work: Json) -> str:
        """The pull request's address, or the title of the one an executor wrote that waits for the merge approval."""
        if "pull_request" in work:
            return str(work["pull_request"])
        if "publish" in work:
            return self.w("publish.waiting", title=work["publish"]["title"])
        return ""

    def chapter(self, name: str, record: Json) -> Json:
        """One step's section, drawn by its skill's section template."""
        archetype = self.tpl["skills"].get(record["skill"], self.tpl["default_chapter"])
        spec = self.tpl["chapters"][archetype]
        section = record["section"]
        lead = self.w(
            "chapter.lead",
            step=record["step"],
            skill=record["skill"],
            version=record["version"],
            status=record["status"],
            minutes=_number(record["cost"]["minutes"]),
            money=_money([record["cost"]]),
            file=f"{RECORDS}/{name}",
        )
        blocks: list[Json] = []
        for part in spec["parts"]:
            blocks += self.chapter_part(part, record, part in spec["always"])
        page_section: Json = {
            "id": _chapter_id(record),
            "title": section["title"],
            "intro": f"{lead} {section['intro']}" if section.get("intro") else lead,
            "blocks": blocks,
        }
        if section.get("stats"):
            page_section["stats"] = copy.deepcopy(section["stats"])
        return page_section

    def chapter_part(self, part: str, record: Json, always: bool) -> list[Json]:
        w = self.w
        if part == "verdict":
            verdict = record["verdict"]
            return [
                {"type": "callout", "title": w("verdict"), "tone": verdict.get("tone", "info"), "text": verdict["text"]}
            ]
        if part == "blocks":
            return copy.deepcopy(list(record["section"]["blocks"]))
        if part == "findings" and (record["findings"] or always):
            return [{"type": "findings", "title": w("findings"), "items": [_finding(w, f) for f in record["findings"]]}]
        if part == "decisions" and record["decisions"]:
            rows = [[d["title"], d["chosen"], d.get("because", ""), d.get("adr", "")] for d in record["decisions"]]
            columns = self.col("decision", "chosen", "because", "adr")
            return [{"type": "table", "title": w("decisions"), "columns": columns, "rows": rows}]
        if part == "decisions" and always:
            return [{"type": "text", "title": w("decisions"), "text": w("no_decision")}]
        if part == "work" and "work" in record:
            return self.chapter_work(record["work"])
        if part == "open" and record["open"]:
            return [{"type": "list", "title": w("open"), "items": list(record["open"])}]
        if part == "next" and "next" in record:
            return [{"type": "text", "text": w("next", skill=record["next"]["skill"], why=record["next"]["why"])}]
        return []

    def chapter_work(self, work: Json) -> list[Json]:
        w = self.w
        items: list[list[Json]] = [[w("kv.branch"), f"`{work['branch']}`"]]
        if "commit" in work:
            items.append([w("kv.commit"), f"`{work['commit']}`"])
        if {"pull_request", "publish"} & set(work):
            items.append([w("kv.pull_request"), self.pull_request_of(work)])
        if "rolled_back" in work:
            back = work["rolled_back"]
            items.append([w("kv.taken_back"), w("rolled_value", at=back["at"], commit=back["commit"], why=back["why"])])
        blocks: list[Json] = [{"type": "kv", "title": w("work"), "items": items}]
        if work["files"]:
            blocks.append({"type": "list", "title": w("files_changed"), "items": [f"`{f}`" for f in work["files"]]})
        if work["tests"]:
            rows = [[f"`{t['command']}`", t["result"], t.get("summary", "")] for t in work["tests"]]
            columns = self.col("command", "result", "summary")
            blocks.append({"type": "table", "title": w("tests"), "columns": columns, "rows": rows})
        if "publish" in work and "pull_request" not in work:
            code = "\n".join(work["publish"]["commands"])
            blocks.append({"type": "code", "title": w("publish"), "code": code})
        return blocks

    # -- the records, last

    def records(self) -> Json:
        w, run = self.w, self.run.data
        rows: list[list[Json]] = [
            [
                f"[{RUN_FILE}]({RUN_FILE})",
                w("kind.run"),
                "",
                run["process"],
                run["status"],
                run.get("ended", ""),
                _money(self.run.costs),
            ]
        ]
        files: list[tuple[str, Json]] = (
            [(self.run.plan_file, self.run.plan)] if self.run.plan else []
        ) + self.run.records
        details: list[Json] = []
        for name, record in files:
            kind = "plan" if record is self.run.plan else "step"
            cost = _money([record["cost"]])
            row = [_source(name), w(f"kind.{kind}"), record["step"], record["skill"], record["status"]]
            rows.append([*row, record["ended"], cost])
            details.append(self.record_details(name, record, kind))
        if self.run.gates is not None:
            updated = self.run.gates.get("updated", "") if isinstance(self.run.gates, dict) else ""
            rows.append([f"[{GATES_FILE}]({GATES_FILE})", w("kind.gates"), "", "", "", str(updated), ""])
        legend = [
            {
                **({"tone": item["tone"]} if "tone" in item else {}),
                "label": w.text(item["label"]),
                "text": w.text(item["text"]),
            }
            for item in self.tpl["legend"]
        ]
        blocks: list[Json] = [
            {
                "type": "table",
                "columns": self.col("file", "kind", "step", "skill_or_process", "status", "ended", "cost"),
                "rows": rows,
            },
            {"type": "details", "title": w("records.details"), "items": details},
            {"type": "legend", "title": w("records.states"), "items": legend},
        ]
        title = w.text(self.tpl["parts"]["records"]["title"])
        return {"id": "records", "title": title, "intro": w("records.intro"), "blocks": blocks}

    def record_details(self, name: str, record: Json, kind: str) -> Json:
        w = self.w
        items: list[list[Json]] = [
            [w("kv.read"), ", ".join(record["input"]["reads"]) or w("nothing")],
            [w("kv.started"), record["started"]],
            [w("kv.ended"), record["ended"]],
            [w("kv.version"), record["version"]],
            [w("kv.cost"), _cost_text(w, [record["cost"]])],
        ]
        if kind == "plan":
            chosen = w(f"chosen.{record['template']['chosen_by']}")
            items += [
                [w("kv.template"), f"{record['template']['name']} ({chosen})"],
                [w("kv.family"), record["family"]],
                [w("kv.level"), record["level"]["name"]],
                [w("kv.steps"), len(record["steps"])],
            ]
            tone = STATUS_TONE[record["status"]]
        else:
            items += _facts_text(w, record["facts"])
            counts = _counts(record["findings"])
            items.append([w("kv.findings"), ", ".join(f"{counts[s]} {s}" for s in SEVERITIES)])
            if "next" in record:
                items.append([w("kv.next"), record["next"]["skill"]])
            tone = record["verdict"].get("tone", "info")
        summary = f"{record['step']} · {record['skill']} · {record['status']} · {name}"
        return {"summary": summary, "text": w("asked", ask=record["input"]["ask"]), "items": items, "tone": tone}


# ---------------------------------------------------------------------------- writing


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


_ANCHOR = re.compile(r"\[([^\]]+)\]\(#[^)\s]*\)")


def without_anchors(value: Json) -> Json:
    """The page with its links inside the page turned into their labels, for the Markdown: a note's headings get
    different anchors in every tool that shows it, so a link to `#step-02-code-audit` would lead nowhere there."""
    if isinstance(value, str):
        return _ANCHOR.sub(r"\1", value)
    if isinstance(value, list):
        return [without_anchors(v) for v in value]
    if isinstance(value, dict):
        return {k: without_anchors(v) for k, v in value.items()}
    return value


def wants_html(mode: str, level: str | None) -> bool:
    """--html yes always, no never, auto (the default) at the architecture and epic level (ADR 0022)."""
    return mode == "yes" or (mode == "auto" and level in HTML_LEVELS)


def keep_summary(folder: Path, summary: str | None) -> Path | None:
    """The summary as FOLDER/summary.md, so the run folder holds the text its report was drawn with, however it came;
    left alone when it holds that text already (--summary FOLDER/summary.md). Nothing for an empty summary."""
    if summary is None or not summary.strip():
        return None
    if not (folder / RUN_FILE).is_file():
        raise CannotRead(f"{folder}: not a run folder (no {RUN_FILE})")
    target = folder / SUMMARY
    if not (target.is_file() and target.read_text(encoding="utf-8").rstrip() == summary.rstrip()):
        _write(target, summary.rstrip() + "\n")
    return target


def render_run(folder: Path, html: str = "auto", summary: str | None = None, lang: str | None = None) -> dict[str, Any]:
    """Keep the summary, check the run, build its report and write report.md (and report.html); what main prints."""
    kept = keep_summary(folder, summary)
    renderer = _beside("render_page.py")
    tpl = templates()
    run = Run(folder, renderer)
    chosen = language(run.data, lang)
    report = Report(run, tpl, renderer, summary.strip() if summary and summary.strip() else None, chosen)
    page = report.page()
    problems = list(renderer.validate(page)) or list(renderer.schema_problems(page, reference(PAGE_SCHEMA)))
    if problems:  # a bug in this script or its templates, never in the records, which passed their check
        raise Refused([f"report: {p}" for p in problems])
    words = report.w.renderer()
    markdown = folder / MARKDOWN
    _write(markdown, renderer.render_markdown(without_anchors(page), words=words))
    page_path = folder / HTML if wants_html(html, run.level) else None
    if page_path is not None:
        _write(page_path, renderer.render(page, lang=chosen, words=words))
    w, data = report.w, run.data
    findings = [f for _, f in report.findings]
    high = sum(1 for f in findings if f["severity"] == "high")
    open_items = sum(len(r["open"]) for _, r in run.records) + (len(run.plan["open"]) if run.plan else 0)
    target = (page_path or markdown).resolve()
    note = w(
        "note",
        date=data["started"][:10],
        repo=data["repo"],
        process=data["process"].replace("-", " "),
        level=w("note.level", level=run.level) if run.level else "",
        status=data["status"],
        high=w.count(high, "high_finding"),
        open=w.count(open_items, "open_item"),
        uri=target.as_uri(),
    )
    return {
        "md": str(markdown.resolve()),
        "html": str(page_path.resolve()) if page_path else None,
        "summary": str(kept.resolve()) if kept else None,
        "lang": chosen,
        "note": note,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="the run folder")
    parser.add_argument(
        "--html",
        choices=("auto", "yes", "no"),
        default="auto",
        help="the HTML page: auto (the default) at the architecture and epic level, yes always, no never",
    )
    parser.add_argument(
        "--summary",
        metavar="FILE",
        help="the summary and recommendation the model wrote; - reads it from standard input; kept as summary.md",
    )
    parser.add_argument(
        "--lang", choices=LANGUAGES, help="the report's language (default: the profile's language.reports, else en)"
    )
    args = parser.parse_args(argv)
    try:
        if args.summary == "-":
            summary: str | None = sys.stdin.buffer.read().decode("utf-8")
        else:
            summary = Path(args.summary).read_text(encoding="utf-8") if args.summary else None
        result = render_run(args.folder, args.html, summary, args.lang)
    except Refused as exc:
        print(json.dumps({"ok": False, "problems": exc.problems}, ensure_ascii=False, indent=2))
        return 1
    except (CannotRead, OSError, UnicodeDecodeError) as exc:
        print(f"report: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
