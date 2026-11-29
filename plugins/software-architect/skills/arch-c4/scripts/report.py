#!/usr/bin/env python3
"""Render the report of a run from its records: report.md always, report.html at the architecture and epic level.

Usage:
    python3 report.py RUN_FOLDER [--html auto|yes|no] [--summary FILE]

RUN_FOLDER is a run folder (ADR 0019): run.json, records/00-plan.json and records/NN-<skill>.json, and gates.json when
the gates ran. Every file is checked with record_check.py beside this script, with render_page.py beside it too, so
the blocks of every record's section have their cross-references checked here, at report time. Then one report model
is built and drawn twice by render_page.py: as Markdown (report.md) and, with --html yes, or --html auto (the default)
when the run's level is architecture or epic, as one self-contained HTML page (report.html), both in the run folder
(ADRs 0014, 0022).

The sections come from report-templates.json beside this script: the base of the plan's family (assessment, decision
and plan, execution, documentation), the sections of the run's level, and the section template of each step's skill.
Problem and approach is always first and the records always last; Changes, Conflicts, Decisions and security and
Problem appear only when the records hold data for them. A run without a plan is a run of one skill: the header, the
problem and approach, its section and the records.

The model writes only the summary and the recommendation: --summary FILE is that text, drawn at the top. Without it
the report says the summary is not written yet. Every number comes from a record, and the same records give the same
report, byte for byte: nothing in it depends on the clock or on where the run folder lies.

JSON on stdout: {"md": path, "html": path or null, "note": one line with the link, for the person's notes}. Exit 1
with {"ok": false, "problems": [...]} when a file of the run fails its check; exit 2 when the folder is not a run
folder or a file cannot be read. Writes only report.md and report.html in the run folder. Standard library only.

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

# JSON input is untyped by nature; record_check.py vouches for every shape before this script reads it.
Json = Any

TEMPLATES_FILE = "report-templates.json"
PAGE_SCHEMA = "page-schema.json"
RUN_FILE = "run.json"
RECORDS = "records"
GATES_FILE = "gates.json"
MARKDOWN, HTML = "report.md", "report.html"
RECORD_FILE = re.compile(r"^(?P<step>\d{2})-(?P<skill>[a-z0-9]+(?:-[a-z0-9]+)*)\.json$")
HTML_LEVELS = ("architecture", "epic")
SEVERITIES = ("high", "medium", "low", "info")
TONE_RANK = {"ok": 0, "info": 1, "warn": 2, "bad": 3}
STATUS_TONE = {"done": "ok", "needs-approval": "warn", "blocked": "bad"}
CLOSED = ("done", "blocked", "cancelled")
CURRENCY = "USD"
FAILURE_LIMIT = 3
CHOSEN = {
    "name": "started by name",
    "rule": "chosen by a written rule",
    "person": "chosen by the person between two proposals",
}
NO_SUMMARY = (
    "The summary and the recommendation are not written yet. The model writes them from this report, then renders "
    "it again with `report.py --summary FILE`."
)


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
    """report-templates.json: the bases, the level sections and the section templates."""
    return reference(TEMPLATES_FILE)


def _read(path: Path) -> Json:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CannotRead(f"{path}: {exc}") from exc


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


def _cost_text(costs: list[Json]) -> str:
    tokens = sum(int(c["tokens"]) for c in costs)
    minutes = sum(float(c["minutes"]) for c in costs)
    return f"{_money(costs)}, {tokens:,} tokens, {_number(round(minutes, 2))} min"


def _plural(count: int, word: str, plural: str | None = None) -> str:
    return f"{count} {word if count == 1 else plural or word + 's'}"


def _chapter_id(record: Json) -> str:
    return f"step-{record['step']}-{record['skill']}"


def _step_link(record: Json) -> str:
    return f"[{record['step']}](#{_chapter_id(record)})"


def _source(name: str) -> str:
    return f"[{name}]({RECORDS}/{name})"


def _tone_text(renderer: ModuleType, verdict: Json) -> str:
    return f"**{renderer.TONE_LABEL[verdict.get('tone', 'info')]}** {verdict['text']}"


def _finding(finding: Json, record: Json | None = None) -> Json:
    """A record's finding as an item of the page's findings block; a guess carries its tag."""
    where = _where(finding["where"])
    if record is not None:
        where += f" · step {record['step']}, {record['skill']}"
    item: Json = {"severity": finding["severity"], "title": finding["title"], "where": where}
    evidence = finding["evidence"] + (" [guess]" if finding["tag"] == "guess" else "")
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


def _facts_text(facts: Json) -> list[list[Json]]:
    """A record's facts as label: value pairs: a number or a line as it is, a list by its length."""
    pairs: list[list[Json]] = []
    for key, value in facts.items():
        if isinstance(value, bool):
            value = "yes" if value else "no"
        elif isinstance(value, list):
            value = _plural(len(value), "item")
        elif isinstance(value, dict):
            value = ", ".join(str(k) for k in value) or "empty"
        elif value is None:
            value = "none"
        pairs.append([key.replace("_", " "), value])
    return pairs


# ---------------------------------------------------------------------------- the sections


class Report:
    """One report model of a run: the page JSON that render_page.py draws as Markdown and as HTML."""

    def __init__(self, run: Run, tpl: Json, renderer: ModuleType, summary: str | None) -> None:
        self.run = run
        self.tpl = tpl
        self.renderer = renderer
        self.summary = summary
        self.findings = [(r, f) for _, r in run.records for f in r["findings"]]
        family = run.plan["family"] if run.plan else None
        self.base_missing = family is not None and family not in tpl["bases"]
        if run.plan is None:
            self.base = tpl["single"]
        else:
            self.base = tpl["bases"].get(family, tpl["bases"]["assessment"])

    # -- the page

    def page(self) -> Json:
        run = self.run.data
        sections: list[Json] = []
        for entry in self.base["sections"]:
            sections += self.part(entry)
        meta: dict[str, Json] = {
            "run": run["run"],
            "process": run["process"],
            "level": self.run.level or "not set",
            "repository": run["repo"],
            "date": run["started"][:10],
            "commit": run.get("commit", "not recorded"),
            "status": run["status"],
            "cost": _money(self.run.costs),
        }
        tones = [r["verdict"].get("tone", "info") for _, r in self.run.records]
        tone = max(tones, key=lambda t: TONE_RANK[t]) if tones and self.summary else "info"
        count = len(self.run.records) + (1 if self.run.plan else 0)
        return {
            "skill": "report",
            "title": self.title(),
            "subtitle": self.intro(count),
            "meta": meta,
            "verdict": {"text": self.summary or NO_SUMMARY, "tone": tone},
            "stats": self.stats(),
            "sections": sections,
            "footer": f"Written by report.py from {_plural(count, 'record')} of run {run['run']} · every number from"
            " the records · the summary is the model's · findings tagged guess were not checked by their step",
        }

    def title(self) -> str:
        run = self.run.data
        if self.run.plan is None and self.run.records:
            name = self.run.records[0][1]["section"]["title"]
        else:
            name = run["process"].replace("-", " ").capitalize()
        return f"{name} of {run['repo']}"

    def intro(self, count: int) -> str:
        run = self.run.data
        if self.run.plan is None:
            skills = ", ".join(f"`{r['skill']}`" for _, r in self.run.records) or "nothing yet"
            what = f"the skill {skills} run on its own"
        else:
            level = self.run.plan["level"]["name"]
            what = f"a process of the {self.run.plan['family']} family at the {level} level"
        steps = _plural(len(self.run.records), "step")
        made = f"{_plural(count, 'record')}: the plan and {steps}" if self.run.plan else _plural(count, "record")
        return (
            f"The report of run `{run['run']}`: {what}, rendered by `report.py` from {made}, kept in the run folder"
            " beside this report. Every number comes from a record; only the summary is the model's."
        )

    def stats(self) -> list[Json]:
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
            stats.append(
                {
                    "label": "Steps",
                    "value": f"{len(self.run.records)} of {len(self.run.plan['steps'])}",
                    "note": "recorded, of the plan's",
                    "tone": tone,
                }
            )
        stats += [
            {"label": "High findings", "value": counts["high"], "tone": "bad" if counts["high"] else "ok"},
            {
                "label": "Findings",
                "value": len(findings),
                "note": f"{_plural(len(findings) - guesses, 'fact')}, {_plural(guesses, 'guess', 'guesses')}",
            },
            {"label": "Open items", "value": open_items, "tone": "warn" if open_items else "ok"},
        ]
        cost: Json = {"label": "Cost", "value": _money(costs)}
        if self.run.plan and "estimate" in self.run.plan:
            cost["note"] = f"estimate {_money([self.run.plan['estimate']])}"
        minutes = sum(float(c["minutes"]) for c in costs)
        tokens = sum(int(c["tokens"]) for c in costs)
        stats += [cost, {"label": "Time", "value": f"{_number(round(minutes, 2))} min", "note": f"{tokens:,} tokens"}]
        return stats

    def part(self, entry: Json) -> list[Json]:
        """The sections one entry of the base gives: none, one, or several (the level sections, the chapters)."""
        name, always = entry["part"], entry["when"] == "always"
        title = entry.get("title") or self.tpl["parts"][name].get("title", "")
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
            section["intro"] = entry["intro"]
        return [section]

    # -- problem and approach

    def problem(self) -> Json:
        plan = self.run.plan
        blocks: list[Json] = []
        if plan is None:
            first = self.run.records[0][1] if self.run.records else None
            ask = first["input"]["ask"] if first else "No step has written its record yet."
            blocks.append({"type": "text", "text": f"**Asked:** {ask}"})
            approach: list[list[Json]] = []
            for _, record in self.run.records:
                approach.append(["Skill", f"`{record['skill']}` {record['version']}, step {record['step']}"])
            approach += [
                ["Run", "on its own, without a plan (ADR 0022)"],
                ["Level", self.run.level or "not set"],
                ["Profile", self.run.data["profile"]["name"]],
                ["Spent", _cost_text(self.run.costs)],
            ]
            blocks.append({"type": "kv", "title": "Approach", "items": approach})
            return {"id": "problem-and-approach", "title": "Problem and approach", "blocks": blocks}
        template, level = plan["template"], plan["level"]
        blocks.append({"type": "text", "text": f"**Asked:** {plan['input']['ask']}"})
        approach = [
            ["Process", f"`{template['name']}`, {CHOSEN[template['chosen_by']]}: {template['why']}"],
            ["Family", plan["family"]],
            ["Level", f"{level['name']}: {level['rule']}"],
            ["Profile", self.run.data["profile"]["name"]],
        ]
        if "estimate" in plan:
            approach.append(["Estimate", _cost_text([plan["estimate"]])])
        approach.append(["Spent", _cost_text(self.run.costs)])
        blocks.append({"type": "kv", "title": "Approach", "items": approach})
        if self.base_missing:
            blocks.append(
                {
                    "type": "callout",
                    "tone": "warn",
                    "text": f"{TEMPLATES_FILE} has no report base for the family `{plan['family']}`, so the sections "
                    "of the assessment base are used.",
                }
            )
        blocks.append(self.steps_table())
        blocks.append(self.deviations())
        if plan["gates"]:
            rows = [[g["name"], g["after"], f"`{g['check']}`"] for g in plan["gates"]]
            blocks.append({"type": "table", "title": "Gates", "columns": ["Gate", "After step", "Check"], "rows": rows})
        entries = self.run.gate_entries()
        if entries:
            rows = [
                [f"`{c}`", e.get("name", ""), e.get("runs", ""), e["failures"], e.get("last", "")] for c, e in entries
            ]
            blocks.append(
                {
                    "type": "table",
                    "title": f"Gate results ({GATES_FILE}, blocked at {self.run.gate_limit()} failures in a row)",
                    "columns": ["Command", "Gate", "Runs", "Failures in a row", "Last"],
                    "rows": rows,
                }
            )
        rows = [[a["point"], a["status"], a.get("at", ""), a.get("note", "")] for a in plan["approvals"]]
        blocks.append(
            {"type": "table", "title": "Approvals", "columns": ["Point", "Status", "At", "Note"], "rows": rows}
        )
        if plan["open"]:
            blocks.append({"type": "list", "title": "Open in the plan", "items": list(plan["open"])})
        return {"id": "problem-and-approach", "title": "Problem and approach", "blocks": blocks}

    def steps_table(self) -> Json:
        plan = self.run.plan
        recorded = {r["step"]: r for _, r in self.run.records}
        closed = self.run.data["status"] in CLOSED
        rows: list[tuple[str, list[Json]]] = []
        planned = set()
        for step in plan["steps"]:
            planned.add(step["step"])
            record = recorded.get(step["step"])
            if record is None:
                cell, status = step["step"], "not run" if closed else "not run yet"
            elif record["skill"] != step["skill"]:
                cell, status = _step_link(record), f"{record['status']}: ran `{record['skill']}` instead"
            else:
                cell, status = _step_link(record), record["status"]
            reads = ", ".join(step["reads"]) or "nothing"
            rows.append(
                (
                    step["step"],
                    [cell, f"`{step['skill']}`", step.get("phase", ""), step.get("parallel", ""), reads, status],
                )
            )
        for _, record in self.run.records:
            if record["step"] not in planned:
                reads = ", ".join(record["input"]["reads"]) or "nothing"
                row = [
                    _step_link(record),
                    f"`{record['skill']}`",
                    "",
                    "",
                    reads,
                    f"{record['status']}, not in the plan",
                ]
                rows.append((record["step"], row))
        return {
            "type": "table",
            "title": "Steps",
            "columns": ["Step", "Skill", "Phase", "Parallel", "Reads", "Status"],
            "rows": [row for _, row in sorted(rows, key=lambda r: r[0])],
        }

    def deviations(self) -> Json:
        plan = self.run.plan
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
                why = (
                    f"A second run of `{record['skill']}` (step {earlier}); no reason recorded."
                    if earlier
                    else "Added during the run; no reason recorded."
                )
                rows.append(["add", f"`{record['skill']}`", "", why])
            elif step["skill"] != record["skill"]:
                rows.append(
                    [
                        "swap",
                        f"`{record['skill']}`",
                        f"`{step['skill']}`",
                        "Swapped during the run; no reason recorded.",
                    ]
                )
            seen.setdefault(record["skill"], record["step"])
        status = self.run.data["status"]
        if status in CLOSED:
            why = {
                "done": "Planned, not run; no reason recorded.",
                "blocked": "Not run: the run is blocked (see Problem).",
                "cancelled": "Not run: the run was cancelled.",
            }[status]
            rows += [["drop", f"`{s['skill']}`", "", why] for s in plan["steps"] if s["step"] not in recorded]
        if not rows:
            return {"type": "text", "title": "Deviations", "text": "No deviation from the template."}
        return {"type": "table", "title": "Deviations", "columns": ["Action", "Skill", "Replaces", "Why"], "rows": rows}

    # -- the base and situational sections

    def decisions_and_security(self, always: bool) -> Json | None:
        decisions = [(r, d) for _, r in self.run.records for d in r["decisions"]]
        high = [(r, f) for r, f in self.findings if f["severity"] == "high"]
        if not decisions and not high and not always:
            return None
        blocks: list[Json] = []
        if decisions:
            rows = [
                [d["title"], d["chosen"], d.get("because", ""), d.get("adr", ""), _step_link(r)] for r, d in decisions
            ]
            columns = ["Decision", "Chosen", "Because", "ADR draft", "Step"]
            blocks.append({"type": "table", "title": "Decisions", "columns": columns, "rows": rows})
        if high:
            items = [_finding(f, r) for r, f in high]
            blocks.append({"type": "findings", "title": "High findings, lifted to the top", "items": items})
        if not blocks:
            text = "No step recorded a decision, and no step found anything of high severity."
            blocks.append({"type": "text", "text": text})
        intro = "Every decision with its ADR draft, and every high finding; each is also in its step's chapter."
        return {"id": "decisions-and-security", "intro": intro, "blocks": blocks}

    def findings_section(self, always: bool) -> Json | None:
        if not self.findings and not always:
            return None
        if not self.run.records:
            return {"id": "findings", "blocks": [{"type": "text", "text": "No step has written its record yet."}]}
        rows: list[list[Json]] = []
        totals = [0] * 6
        for _, record in self.run.records:
            counts = _counts(record["findings"])
            guesses = sum(1 for f in record["findings"] if f["tag"] == "guess")
            numbers = [*(counts[s] for s in SEVERITIES), len(record["findings"]) - guesses, guesses]
            totals = [a + b for a, b in zip(totals, numbers, strict=True)]
            rows.append([_step_link(record), f"`{record['skill']}`", *numbers])
        rows.append(["Total", "", *totals])
        columns = ["Step", "Skill", "High", "Medium", "Low", "Info", "Facts", "Guesses"]
        blocks: list[Json] = [{"type": "table", "columns": columns, "rows": rows}]
        if not self.findings:
            blocks.insert(0, {"type": "text", "text": "No step found anything."})
        intro = "The findings of every step, counted; each step's chapter lists its own, worst first."
        return {"id": "findings", "intro": intro, "blocks": blocks}

    def changes(self, always: bool) -> Json | None:
        work = [(r, r["work"]) for _, r in self.run.records if "work" in r]
        if not work and not always:
            return None
        if not work:
            return {"id": "changes", "blocks": [{"type": "text", "text": "No step changed a file."}]}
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
                    summary or "none",
                    done.get("pull_request", ""),
                ]
            )
            tests += [
                [_step_link(record), f"`{t['command']}`", t["result"], t.get("summary", "")] for t in done["tests"]
            ]
            files.update(done["files"])
        folders: dict[str, int] = {}
        for name in files:
            parts = Path(name).parts
            folder = parts[0] if len(parts) > 1 else "(top level)"
            folders[folder] = folders.get(folder, 0) + 1
        columns = ["Step", "Skill", "Branch", "Commit", "Files", "Tests", "Pull request"]
        blocks: list[Json] = [
            {"type": "table", "columns": columns, "rows": rows},
            {
                "type": "table",
                "title": f"Files by folder ({_plural(len(files), 'file')} changed)",
                "columns": ["Folder", "Files"],
                "rows": [[f"`{f}`", n] for f, n in sorted(folders.items())],
            },
        ]
        if tests:
            columns = ["Step", "Command", "Result", "Summary"]
            blocks.append({"type": "table", "title": "Tests", "columns": columns, "rows": tests})
        return {"id": "changes", "intro": "What the steps changed on the run's branch.", "blocks": blocks}

    def conflict_rows(self) -> list[list[Json]]:
        """Where the records disagree: the same place with another severity or cause, and a gate's last result."""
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
                what.append("severity")
            if len({f["title"].strip().lower() for _, f in found}) > 1:
                what.append("cause")
            if not what:
                continue
            says = "; ".join(f"step {r['step']} `{r['skill']}`: {f['severity']}, {f['title']}" for r, f in found)
            sources = ", ".join(sorted({_source(files[r["step"]]) for r, _ in found}))
            rows.append([f"`{place}`", " and ".join(what), says, sources])
        latest: dict[str, tuple[str, Json, Json]] = {}
        for name, record in self.run.records:
            for test in record.get("work", {}).get("tests", []):
                latest[test["command"]] = (name, record, test)
        for command, entry in self.run.gate_entries():
            if command in latest and entry.get("last") and entry["last"] != latest[command][2]["result"]:
                name, record, test = latest[command]
                says = (
                    f"{GATES_FILE}: {entry['last']}, {_plural(entry['failures'], 'failure')} in a row; "
                    f"step {record['step']} `{record['skill']}`: {test['result']}"
                )
                rows.append(
                    [f"gate `{command}`", "gate result", says, f"[{GATES_FILE}]({GATES_FILE}), {_source(name)}"]
                )
        return rows

    def conflicts(self, always: bool) -> Json | None:
        rows = self.conflict_rows()
        if not rows and not always:
            return None
        if not rows:
            return {"id": "conflicts", "blocks": [{"type": "text", "text": "The records do not disagree."}]}
        intro = "Where the records disagree; each row names its records, so both sides can be checked."
        columns = ["Place", "Disagree on", "What each says", "Records"]
        return {"id": "conflicts", "intro": intro, "blocks": [{"type": "table", "columns": columns, "rows": rows}]}

    def postmortem(self, always: bool) -> Json | None:
        blocked = [(n, r) for n, r in self.run.records if r["status"] == "blocked"]
        limit = self.run.gate_limit()
        failed = [(c, e) for c, e in self.run.gate_entries() if e["failures"] >= limit]
        if not blocked and not failed and not always:
            return None
        if not blocked and not failed:
            return {"id": "problem", "blocks": [{"type": "text", "text": "No step was blocked and no gate failed."}]}
        what = [f"Step {r['step']} `{r['skill']}` was blocked." for _, r in blocked]
        what += [f"The gate `{c}` failed {e['failures']} times in a row (blocked at {limit})." for c, e in failed]
        happened: list[list[Json]] = [["What happened", " ".join(what)]]
        if blocked:
            happened.append(["When", blocked[0][1]["ended"]])
        happened.append(["Run status", self.run.data["status"]])
        timeline: list[Json] = []
        if self.run.plan:
            approved = [a for a in self.run.plan["approvals"] if a["point"] == "plan" and a["status"] == "approved"]
            text = f"Approved at {approved[0]['at']}." if approved and "at" in approved[0] else "The plan."
            timeline.append(
                {"title": f"00 plan: {self.run.plan['status']}", "where": self.run.plan["ended"], "text": text}
            )
        for _, record in self.run.records:
            title = f"{record['step']} {record['skill']}: {record['status']}"
            timeline.append({"title": title, "where": record["ended"], "text": record["verdict"]["text"]})
        for command, entry in failed:
            timeline.append(
                {
                    "title": f"gate `{command}`: {entry['failures']} failures in a row",
                    "where": str(self.run.gates.get("updated", GATES_FILE)),
                    "text": f"Last result: {entry.get('last', 'not recorded')}.",
                }
            )
        blocks: list[Json] = [
            {"type": "kv", "items": happened},
            {"type": "steps", "title": "Timeline, from the records", "items": timeline},
        ]
        for _, record in blocked:
            cause = record["verdict"]["text"]
            if record["open"]:
                cause += "\n\nStill open: " + " ".join(record["open"])
            blocks.append(
                {"type": "callout", "title": f"Cause, as step {record['step']} states it", "tone": "bad", "text": cause}
            )
        now = [
            f"Step {r['step']} proposes `{r['next']['skill']}`: {r['next']['why']}" for _, r in blocked if "next" in r
        ]
        now.append(
            "The process goes back to the planner, which decides the next step with the person (ADRs 0015, 0017)."
        )
        blocks.append({"type": "list", "title": "What now", "items": now})
        intro = "A short postmortem of what stopped the run, from its records (ADR 0014)."
        return {"id": "problem", "intro": intro, "blocks": blocks}

    # -- the level sections and the chapters

    def level_sections(self) -> list[Json]:
        sections: list[Json] = []
        for area in self.tpl["levels"].get(self.run.level or "", []):
            found = [(n, r) for n, r in self.run.records if r["skill"] in area["skills"]]
            if not found and area["when"] != "always":
                continue
            blocks: list[Json] = []
            if found:
                rows = []
                for _, record in found:
                    counts = _counts(record["findings"])
                    verdict = _tone_text(self.renderer, record["verdict"])
                    row = [_step_link(record), f"`{record['skill']}`", record["status"], verdict]
                    rows.append([*row, counts["high"], counts["medium"], counts["low"]])
                columns = ["Step", "Skill", "Status", "Verdict", "High", "Medium", "Low"]
                blocks.append({"type": "table", "title": "Steps that covered it", "columns": columns, "rows": rows})
                for key in area["facts"]:
                    table = self.fact_table(key, found)
                    if table:
                        blocks.append(table)
            blocks += self.not_covered(area, found)
            if area["not_covered"]:
                title = "What no skill of the catalogue covers yet"
                blocks.append({"type": "list", "title": title, "items": list(area["not_covered"])})
            section = {"id": f"level-{area['id']}", "title": area["title"], "blocks": blocks}
            if area.get("intro"):
                section["intro"] = area["intro"]
            sections.append(section)
        return sections

    def not_covered(self, area: Json, found: list[tuple[str, Json]]) -> list[Json]:
        """What to say of the steps an area still waits for, or of an area no record covers."""
        recorded = {r["step"] for _, r in self.run.records}
        steps = self.run.plan["steps"] if self.run.plan else []
        waiting = [s for s in steps if s["skill"] in area["skills"] and s["step"] not in recorded]
        if waiting and self.run.data["status"] not in CLOSED:
            names = ", ".join(f"{s['step']} `{s['skill']}`" for s in waiting)
            which = f"step {names} has" if len(waiting) == 1 else f"steps {names} have"
            lead = "Still to run" if found else "Not covered yet"
            return [{"type": "callout", "tone": "info", "text": f"{lead}: the plan's {which} not run."}]
        if found:
            return []
        names = ", ".join(f"`{s}`" for s in area["skills"][:4])
        text = f"No step of this run covered it; the skills that do include {names}."
        return [{"type": "callout", "tone": "warn", "text": text}]

    def fact_table(self, key: str, found: list[tuple[str, Json]]) -> Json | None:
        """A table of one shared fact (ADR 0003) from the records of an area, each row with its step."""
        shapes: dict[str, tuple[str, list[str], Any]] = {
            "components": (
                "Components",
                ["Component", "Kind", "Technology", "Step"],
                lambda c: [c["label"], c.get("kind", ""), c.get("tech", "")],
            ),
            "data": (
                "Data",
                ["Data", "Class", "Where", "Rule", "Step"],
                lambda d: [d["name"], d["class"], ", ".join(d.get("where", [])), d.get("rule", "")],
            ),
            "regions": ("Regions", ["Region", "Why", "Step"], lambda r: [r["name"], r.get("why", "")]),
            "costs": (
                "Costs",
                ["Item", "Monthly", "Currency", "As of", "Source", "Step"],
                lambda c: [c["item"], c["monthly"], c["currency"], c["as_of"], c["source"]],
            ),
        }
        if key not in shapes:
            return None
        title, columns, row = shapes[key]
        rows = [[*row(item), _step_link(r)] for _, r in found for item in r["facts"].get(key, [])]
        return {"type": "table", "title": title, "columns": columns, "rows": rows} if rows else None

    def chapter(self, name: str, record: Json) -> Json:
        """One step's section, drawn by its skill's section template."""
        archetype = self.tpl["skills"].get(record["skill"], self.tpl["default_chapter"])
        spec = self.tpl["chapters"][archetype]
        section = record["section"]
        lead = (
            f"Step {record['step']}: `{record['skill']}` {record['version']}, {record['status']}, "
            f"{_number(record['cost']['minutes'])} min, {_money([record['cost']])} ([record]({RECORDS}/{name}))."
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
        if part == "verdict":
            verdict = record["verdict"]
            return [
                {"type": "callout", "title": "Verdict", "tone": verdict.get("tone", "info"), "text": verdict["text"]}
            ]
        if part == "blocks":
            return copy.deepcopy(list(record["section"]["blocks"]))
        if part == "findings" and (record["findings"] or always):
            return [{"type": "findings", "title": "Findings", "items": [_finding(f) for f in record["findings"]]}]
        if part == "decisions" and record["decisions"]:
            rows = [[d["title"], d["chosen"], d.get("because", ""), d.get("adr", "")] for d in record["decisions"]]
            columns = ["Decision", "Chosen", "Because", "ADR draft"]
            return [{"type": "table", "title": "Decisions", "columns": columns, "rows": rows}]
        if part == "decisions" and always:
            return [{"type": "text", "title": "Decisions", "text": "No decision recorded."}]
        if part == "work" and "work" in record:
            work = record["work"]
            items: list[list[Json]] = [["Branch", f"`{work['branch']}`"]]
            if "commit" in work:
                items.append(["Commit", f"`{work['commit']}`"])
            if "pull_request" in work:
                items.append(["Pull request", work["pull_request"]])
            blocks: list[Json] = [{"type": "kv", "title": "Work", "items": items}]
            if work["files"]:
                blocks.append({"type": "list", "title": "Files changed", "items": [f"`{f}`" for f in work["files"]]})
            if work["tests"]:
                rows = [[f"`{t['command']}`", t["result"], t.get("summary", "")] for t in work["tests"]]
                blocks.append(
                    {"type": "table", "title": "Tests", "columns": ["Command", "Result", "Summary"], "rows": rows}
                )
            return blocks
        if part == "open" and record["open"]:
            return [{"type": "list", "title": "Open", "items": list(record["open"])}]
        if part == "next" and "next" in record:
            return [
                {"type": "text", "text": f"**Next proposed:** `{record['next']['skill']}`: {record['next']['why']}"}
            ]
        return []

    # -- the records, last

    def records(self) -> Json:
        run = self.run.data
        rows: list[list[Json]] = [
            [
                f"[{RUN_FILE}]({RUN_FILE})",
                "run",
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
            rows.append([_source(name), kind, record["step"], record["skill"], record["status"], record["ended"], cost])
            details.append(self.record_details(name, record, kind))
        if self.run.gates is not None:
            updated = self.run.gates.get("updated", "") if isinstance(self.run.gates, dict) else ""
            rows.append([f"[{GATES_FILE}]({GATES_FILE})", "gate counts", "", "", "", str(updated), ""])
        columns = ["File", "Kind", "Step", "Skill or process", "Status", "Ended", "Cost"]
        blocks: list[Json] = [
            {"type": "table", "columns": columns, "rows": rows},
            {"type": "details", "title": "What each record holds", "items": details},
            {"type": "legend", "title": "States", "items": copy.deepcopy(self.tpl["legend"])},
        ]
        intro = (
            "The files this report was made from, in the run folder beside it. Every number above comes from them; "
            "only the summary is the model's."
        )
        return {"id": "records", "title": "Records", "intro": intro, "blocks": blocks}

    def record_details(self, name: str, record: Json, kind: str) -> Json:
        items: list[list[Json]] = [
            ["Read", ", ".join(record["input"]["reads"]) or "nothing"],
            ["Started", record["started"]],
            ["Ended", record["ended"]],
            ["Version", record["version"]],
            ["Cost", _cost_text([record["cost"]])],
        ]
        if kind == "plan":
            items += [
                ["Template", f"{record['template']['name']} ({CHOSEN[record['template']['chosen_by']]})"],
                ["Family", record["family"]],
                ["Level", record["level"]["name"]],
                ["Steps", len(record["steps"])],
            ]
            tone = STATUS_TONE[record["status"]]
        else:
            items += _facts_text(record["facts"])
            counts = _counts(record["findings"])
            items.append(["Findings", ", ".join(f"{counts[s]} {s}" for s in SEVERITIES)])
            if "next" in record:
                items.append(["Next proposed", record["next"]["skill"]])
            tone = record["verdict"].get("tone", "info")
        summary = f"{record['step']} · {record['skill']} · {record['status']} · {name}"
        return {"summary": summary, "text": f"**Asked:** {record['input']['ask']}", "items": items, "tone": tone}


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


def render_run(folder: Path, html: str = "auto", summary: str | None = None) -> dict[str, Any]:
    """Check the run, build its report and write report.md (and report.html); what main prints."""
    renderer = _beside("render_page.py")
    tpl = templates()
    run = Run(folder, renderer)
    report = Report(run, tpl, renderer, summary.strip() if summary and summary.strip() else None)
    page = report.page()
    problems = list(renderer.validate(page)) or list(renderer.schema_problems(page, reference(PAGE_SCHEMA)))
    if problems:  # a bug in this script or its templates, never in the records, which passed their check
        raise Refused([f"report: {p}" for p in problems])
    markdown = folder / MARKDOWN
    _write(markdown, renderer.render_markdown(without_anchors(page)))
    page_path = folder / HTML if wants_html(html, run.level) else None
    if page_path is not None:
        _write(page_path, renderer.render(page))
    data = run.data
    findings = [f for _, f in report.findings]
    high = sum(1 for f in findings if f["severity"] == "high")
    open_items = sum(len(r["open"]) for _, r in run.records) + (len(run.plan["open"]) if run.plan else 0)
    target = (page_path or markdown).resolve()
    level = f"{run.level} level, " if run.level else ""
    note = (
        f"{data['started'][:10]} {data['repo']}: {data['process'].replace('-', ' ')} ({level}{data['status']}), "
        f"{_plural(high, 'high finding')}, {_plural(open_items, 'open item')}: [report]({target.as_uri()})"
    )
    return {"md": str(markdown.resolve()), "html": str(page_path.resolve()) if page_path else None, "note": note}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="the run folder")
    parser.add_argument(
        "--html",
        choices=("auto", "yes", "no"),
        default="auto",
        help="the HTML page: auto (the default) at the architecture and epic level, yes always, no never",
    )
    parser.add_argument("--summary", type=Path, metavar="FILE", help="the summary and recommendation the model wrote")
    args = parser.parse_args(argv)
    try:
        summary = args.summary.read_text(encoding="utf-8") if args.summary else None
        result = render_run(args.folder, args.html, summary)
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
