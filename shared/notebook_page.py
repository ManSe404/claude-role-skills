"""Read a checked notebook as four offline views, with deep links into the same document.

Single source: shared/notebook_page.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path
from urllib.parse import quote

import notebook_markdown as md
import render_page as renderer
from notebook_diagrams import comparison, drawing
from notebook_model import ENUMS, OPEN, Document, Record
from notebook_text import LABELS, TONES, NotebookText, anchor, pill, section, table, table_body, tone

TABS = ("Why", "Architecture", "Decisions", "Documents")


class Page(NotebookText):
    def outcome_card(self, outcome: Record, percent: float | None) -> str:
        if not outcome:
            return ""
        unit = self.text(outcome.get("unit", ""))
        readings = self.metadata(
            (key.title(), f"{self.text(outcome[key])} {unit}".strip() if key in outcome else "—")
            for key in ("baseline", "today", "target")
        )
        bar = ""
        if percent is not None:
            fill = max(0, min(100, percent))
            bar = (
                f'<div class="progress-track" role="progressbar" aria-label="{self.label("Outcome progress")}" '
                f'aria-valuemin="0" aria-valuemax="100" aria-valuenow="{fill:g}" '
                f'aria-valuetext="{percent:.0f}%"><span style="width:{fill:g}%"></span></div>'
            )
        return (
            f'<article class="card outcome"><h3>{self.label("Outcome")}</h3>{self.fact(outcome, "text")}'
            f"<p>{self.text(outcome.get('metric', ''))}</p>{bar}{readings}"
            f"{self.metadata([('Due', self.text(outcome.get('due', '')))])}</article>"
        )

    def problems(self, vision: Record) -> str:
        rows = []
        for problem in vision.get("problems", []):
            solutions = []
            for sol in vision.get("solutions", []):
                if sol["problem"] != problem["id"]:
                    continue
                fields = self.metadata(
                    [
                        ("Assumption", self.text(sol.get("assumption", ""))),
                        ("Components", self.chips(sol.get("components", []))),
                        ("Decisions", self.chips(sol.get("decisions", []))),
                    ]
                )
                solutions.append(
                    f'<article class="card solution"><div class="card-head"><h4>{self.text(sol["name"])}</h4>'
                    f"{self.status('solution_status', sol['status'])}</div>{fields}</article>"
                )
            evidence = self.metadata([("Evidence", self.text(problem.get("evidence", "")))])
            rows.append(
                f'<div class="problem-row"><article class="card problem"><small class="eyebrow">'
                f"{self.enum('problem_kind', problem['kind'])}</small>{self.fact(problem, 'text')}{evidence}</article>"
                f'<div class="solutions">{"".join(solutions) or self.label("No solutions recorded")}</div></div>'
            )
        return section(self.label("Problems and solutions"), "".join(rows))

    def brief(self, doc: Document) -> str:
        v = doc.data
        o = v.get("outcome", {})
        goals, solutions, questions = (v.get(k, []) for k in ("quality_goals", "solutions", "open_questions"))
        baseline, today, target = (o.get(k) for k in ("baseline", "today", "target"))
        percent = None
        progress = self.label("Unmeasured")
        if isinstance(baseline, int) and isinstance(today, int) and isinstance(target, int) and target != baseline:
            percent = 100 * (today - baseline) / (target - baseline)
            progress = f"{percent:.0f}%"
        elif today is not None and target is not None:
            progress = self.text(f"{today} / {target}")
        met = sum(g["status"] == "met" for g in goals)
        counts = [(s, sum(sol["status"] == s for sol in solutions)) for s in ENUMS["solution_status"]]
        tally = " ".join(pill(s, f"{n} {self.enum('solution_status', s)}") for s, n in counts if n) or "0"
        progress_tone = "muted" if percent is None else "green" if percent >= 100 else "red" if percent < 0 else "amber"
        goal_states = {g["status"] for g in goals}
        goal_tone = "red" if "violated" in goal_states else "green" if goal_states == {"met"} else "muted"
        facts = [
            ("Outcome progress", progress, progress_tone),
            ("Quality goals met", f"{met} / {len(goals)}", goal_tone),
            ("Solutions by status", tally, "muted"),
            ("Open questions", str(len(questions)), "amber" if questions else "muted"),
        ]
        metrics = "".join(
            f'<div class="card metric tone-{color}"><b>{value}</b><span>{self.label(key)}</span></div>'
            for key, value, color in facts
        )
        quality = []
        for g in goals:
            fields = self.metadata((k.title(), self.text(g.get(k, ""))) for k in ("scenario", "target", "today"))
            quality.append(
                f'<div class="quality-goal"><div class="card-head"><div>{self.fact(g, "name")}</div>'
                f"{self.status('goal_status', g['status'])}</div>{fields}</div>"
            )
        constraints = "".join(f'<span class="chip">{self.fact(c, "text")}</span>' for c in v.get("constraints", []))
        limits = section(self.label("Constraints"), constraints)
        goal_card = self.card("Quality goals", "".join(quality) + limits)
        stakeholders = self.prose(doc, only="Stakeholders|Zainteresovane strane")
        non_goals = "".join(f"<li>{self.text(item)}</li>" for item in v.get("non_goals", []))
        audience = self.card("For whom", stakeholders) + self.card(
            "What it is not", f"<ul>{non_goals}</ul>" if non_goals else ""
        )
        open_items = []
        for q in questions:
            fields = self.metadata((k.title(), self.text(q.get(k)) or "—") for k in ("owner", "due"))
            open_items.append(f'<article class="question">{self.fact(q, "text")}{fields}</article>')
        return (
            self.prose(doc, only="Context|Kontekst")
            + f'<div class="metrics">{metrics}</div>'
            + f'<div class="card-grid">{self.outcome_card(o, percent)}{goal_card}</div>'
            + (f'<div class="card-grid audience">{audience}</div>' if audience else "")
            + self.problems(v)
            + section(self.label("Open questions"), "".join(open_items))
        )

    def card(self, key: str, content: str) -> str:
        return f'<article class="card"><h3>{self.label(key)}</h3>{content}</article>' if content else ""

    def features(self) -> str:
        path = "product/features/README.md"
        doc = self.book.files.get(path)
        if not doc:
            return ""
        tables = []
        options: dict[str, str] = {}
        for block in md.item_blocks(doc.body, Path(path)):
            if block["type"] == "table":
                html, statuses = self.markdown_table(block, stacked=True)
                if statuses:
                    tables.append(html)
                    options.update(statuses)
        if not tables:
            return self.from_file("Features", path)
        controls = f'<div class="filters">{self.filter("status", options)}</div>' if options else ""
        return section(anchor(path, self.label("Features")), f"<div data-register>{controls}{''.join(tables)}</div>")

    def why(self) -> str:
        doc = self.book.one("vision")
        body = []
        if doc.structured:
            body.append(self.brief(doc))
        else:
            # Use the opening prose of the vision; skip headings and the detailed evidence that follows.
            sections = re.split(r"(?m)^#{1,2} .+$", doc.body)
            lead = [
                intro for part in sections if (intro := md.paragraph(part)) and not intro.startswith(("-", "*", "1."))
            ][:2]
            if len(lead) < 2:
                paras = re.split(r"\n\s*\n", re.sub(r"(?m)^#{1,6} .+$", "", doc.body))
                lead = [p.strip() for p in paras if p.strip() and not p.strip().startswith(("|", "-", "<!--"))][:2]
            body.extend(
                f"<p>{self.inline(md.relative_links(' '.join(p.splitlines()), Path(doc.file)))}</p>" for p in lead
            )
        body.append(self.features())
        body.append(self.from_file("Roadmap", "roadmap.md", first=True))
        return "".join(body)

    def detail(self, doc: Document, body: str) -> str:
        d = doc.data
        route = self.routes[d["id"]]
        title = d.get("title") or d.get("name")
        parent = "architecture" if doc.kind == "component" else "decisions"
        return (
            f'<article class="detail" id="{escape(route)}"><div class="detail-head">'
            f'<a class="back" href="#{parent}">← {self.label("Back to " + parent)}</a><small>'
            f"{anchor('#' + route, escape(d['id']))}</small>"
            f"<h3>{self.text(title)}</h3>{self.source(doc)}</div>{body}</article>"
        )

    def component(self, doc: Document, docs: list[Document]) -> tuple[str, str]:
        c = doc.data
        key = c["id"]
        route = self.routes[key]
        related = list(
            dict.fromkeys(
                [
                    *c.get("decisions", []),
                    *(
                        d.data["id"]
                        for d in self.book.group("decision") + self.book.group("small_decision")
                        if key in d.data.get("components", [])
                    ),
                ]
            )
        )
        status = self.status("component_status", c["status"])
        evidence = [
            ("Evidence", self.enum("evidence", c.get("evidence", "")) or "—"),
            ("Checked", self.text(c.get("checked")) or "—"),
        ]
        relations = [
            ("Quality goals", self.chips(c.get("goals", []))),
            ("Decisions", self.chips(related)),
            ("Open items", self.chips(c.get("open", []))),
        ]
        description = self.text(c.get("description"))
        intro = f"<p>{description}</p>" if description else self.prose(doc, only="What it does|Šta radi")
        panel = (
            f'<article class="summary" id="summary-{escape(key)}" data-summary="{escape(key)}"><div class="card-head">'
            f"<h4>{self.text(c['name'])}</h4>{status}</div>{intro}{self.metadata(evidence + relations)}"
            f"{anchor('#' + route, self.label('Open component'))}</article>"
        )

        def connection(target: str, link: Record) -> str:
            return (
                f'<div class="connection">{self.chips([target])} {self.text(link["what"])} '
                f"{self.status('component_status', link.get('status', 'unchecked'))}</div>"
            )

        incoming = "".join(
            connection(d.data["id"], link) for d in docs for link in d.data.get("links", []) if link["to"] == key
        )
        outgoing = "".join(connection(link["to"], link) for link in c.get("links", []))
        privacy = "".join(
            f'<div class="holding">{self.chips([p["data"]])} {self.text(p["retention"])} '
            f"{self.status('retention_status', p['status'])}</div>"
            for p in c.get("personal_data", [])
        )
        location = "Where it runs|Gde radi"
        fields = self.metadata(
            [
                ("Status", status),
                *evidence,
                ("Zone", self.text(c["zone"])),
                ("Repository", self.text(c.get("repo"))),
                ("Where it runs", self.prose(doc, only=location)),
                ("Outgoing", outgoing),
                ("Incoming", incoming),
                ("Decisions", self.chips(related)),
                ("Quality goals", self.chips(c.get("goals", []))),
                ("Personal data", privacy),
                ("Open items", self.chips(c.get("open", []))),
            ]
        )
        return panel, self.detail(
            doc, (f"<p>{description}</p>" if description else "") + fields + self.prose(doc, omit=location)
        )

    def flows(self) -> str:
        cards = []
        for index, flow in enumerate(self.book.one("runtime").data.get("flows", []), 1):
            steps = []
            for i, s in enumerate(flow["steps"], 1):
                keys = escape(" ".join(s["components"]))
                target = f"step-{index}-{i}"
                badge = (
                    self.status("step_status", s["status"])
                    if "status" in s
                    else self.status("component_status", "unchecked")
                )
                steps.append(
                    f'<li><div class="step-line"><a class="step-number" href="#{target}" id="{target}" '
                    f'data-step="{keys}" '
                    f'aria-label="{self.label("Step")} {i}">{i}</a><b>{self.text(s["text"])}</b>{badge}</div>'
                    f'<div class="step-refs">{self.chips(s["components"])} {self.text(s.get("ref"))}</div></li>'
                )
            total = self.metadata([("Total", self.text(flow.get("total")))])
            cards.append(
                f'<article class="card flow-card"><h4>{self.text(flow["name"])}</h4><ol class="flow">'
                f"{''.join(steps)}</ol>{total}</article>"
            )
        return section(self.label("Flows"), f'<div class="flow-grid">{"".join(cards)}</div>' if cards else "")

    def privacy_matrix(self, docs: list[Document]) -> str:
        rows = []
        holders = [d.data for d in docs] if any(d.data.get("personal_data") for d in docs) else []
        for cat in self.book.one("privacy").data.get("data", []):
            key = escape(self.routes[cat["id"]])
            fields = self.metadata(
                (label, self.text(cat.get(field)))
                for label, field in [
                    ("Category", "category"),
                    ("Purpose", "purpose"),
                    ("Subjects", "subjects"),
                    ("Recipients", "recipients"),
                    ("Retention target", "retention_target"),
                    ("Protection", "protection"),
                    ("Source", "source"),
                ]
            )
            cells = []
            for c in holders:
                holdings = [p for p in c.get("personal_data", []) if p["data"] == cat["id"]]
                values = "".join(
                    f'<div class="matrix-cell tone-{tone(p["status"])}">{self.text(p["retention"])} '
                    f"{self.status('retention_status', p['status'])}</div>"
                    for p in holdings
                )
                cells.append(f"<td>{values or '—'}</td>")
            rows.append(
                f'<tr data-privacy="{key}"><th scope="row"><a href="#{key}" aria-controls="{key}">'
                f'<span class="fact-id">{escape(cat["id"])}</span>{escape(cat["name"])}</a></th>{"".join(cells)}</tr>'
                f'<tr class="privacy-detail" id="{key}"><td colspan="{len(holders) + 1}">{fields}</td></tr>'
            )
        heads = [self.label("Category"), *(self.text(c["id"]) for c in holders)]
        return section(self.label("Personal data"), table_body(heads, "".join(rows)))

    def architecture(self) -> str:
        docs = [d for d in self.book.group("component") if d.structured]
        details = []
        if docs:
            palette = [
                ("ok", "Working or met"),
                ("partial", "Partial or testing"),
                ("risk", "At risk or violated"),
                ("unchecked", "Unchecked or planned"),
                ("proposal", "Proposal"),
            ]
            legend = "".join(pill(value, self.label(label)) for value, label in palette)
            graph = f'<div class="legend" aria-label="{self.label("Status legend")}">{legend}</div>'
            graph += drawing(self.book, self.label("Architecture"))
            chips, summaries = [], []
            for d in docs:
                key = escape(d.data["id"])
                self.static_selectors.add(
                    f'html:not(.interactive) #architecture:has([data-step~="{key}"]:is(:focus,:target)) '
                    f'> .drawing [data-k="{key}"] .plate '
                    "{stroke:var(--accent-2);fill:var(--accent-bg-2);stroke-width:3}"
                )
                chips.append(
                    f'<a class="chip" data-pick="{key}" aria-controls="summary-{key}" '
                    f'href="#summary-{key}">'
                    f"{escape(d.data['name'])}</a>"
                )
                panel, detail = self.component(d, docs)
                summaries.append(panel)
                details.append(detail)
            graph += (
                f'<div class="card component-panel"><h3>{self.label("Components")}</h3><div class="component-index">'
                f'{"".join(chips)}</div><div aria-live="polite">{"".join(summaries)}</div></div>'
            )
        else:
            lead = self.book.files.get("architecture/overview.md")
            body = self.inline(md.relative_links(md.paragraph(lead.body), Path(lead.file))) if lead else ""
            graph = body + "".join(
                section(self.inline(b["title"]), self.block({k: v for k, v in b.items() if k != "title"}))
                for b in md.diagrams(self.book.docs)
            )
            defs = f"<defs>{renderer._arrow_heads()}</defs>"
            if defs in graph:
                graph = f'<svg width="0" height="0" aria-hidden="true">{defs}</svg>' + graph.replace(defs, "")
        return graph + self.flows() + self.privacy_matrix(docs) + "".join(details)

    def score(self, value: list[str]) -> str:
        if not value:
            return "—"
        grade, why = value
        return pill(grade, escape(grade)) + " " + self.text(why)

    def decisions(self) -> str:
        docs = [doc for doc in self.book.files.values() if doc.kind in {"decision", "small_decision"} and doc.data]
        rows, attrs, details = [], [], []
        for doc in docs:
            d = doc.data
            status, level = d["status"], d.get("level", "")
            cell = self.status("decision_status", status)
            if d.get("status_text"):
                # Legacy status paragraphs can include a superseding ADR link after the status word.
                raw = d["status_text"]
                word = re.match(r"\w+", raw)
                if word:
                    cell = pill(status, escape(word[0])) + self.inline(
                        md.relative_links(raw[word.end() :], Path(doc.file))
                    )
                else:
                    cell = self.inline(md.relative_links(raw, Path(doc.file)))
            rows.append(
                [
                    anchor("#" + self.routes[d["id"]], escape(d["id"])),
                    anchor("#" + self.routes[d["id"]], escape(d["title"])),
                    cell,
                    self.enum("level", level),
                    self.text(d.get("date")) or "—",
                    self.text(d.get("due")) or "—",
                ]
            )
            attrs.append(f' data-status="{escape(status)}" data-level="{escape(level)}"')
            body = self.metadata(
                [
                    ("Status", cell),
                    ("Level", self.enum("level", level)),
                    ("Drivers", self.chips(d.get("drivers", []))),
                    *[
                        (k, self.text(d.get(f, "")))
                        for k, f in [
                            ("Date", "date"),
                            ("Due", "due"),
                            ("Repository", "repo"),
                            ("Components", "components"),
                            ("Implements", "implements"),
                            ("Supersedes", "supersedes"),
                            ("Decision makers", "decision_makers"),
                            ("Consulted", "consulted"),
                            ("Informed", "informed"),
                        ]
                    ],
                ]
            )
            drivers = d.get("drivers", [])
            options = [
                [
                    self.text(o["name"]),
                    *(self.score(o["scores"].get(k, [])) for k in drivers),
                    self.text(o.get("verdict", "")),
                ]
                for o in d.get("options", [])
            ]
            body += section(
                self.label("Options"),
                table([self.label("Options"), *(self.text(k) for k in drivers), self.label("Verdict")], options),
            )
            if status in OPEN:
                body += comparison(self.book, d["id"], d.get("impact"), self.label("Before"), self.label("After"))
            details.append(self.detail(doc, body + self.prose(doc)))
        filters = []
        for key, enum in (("status", "decision_status"), ("level", "level")):
            vals = sorted({d.data[key] for d in docs if d.data.get(key)})
            filters.append(self.filter(key, {v: self.enum(enum, v) for v in vals}))
        cards = []
        for c in self.book.cards:
            danger = " changes" if c["kind"] == "changes a decision" else ""
            cards.append(
                f'<article class="disagreement{danger}"><small>'
                f"{self.status('disagreement_kind', c['kind'])}</small>"
                f"<h4>{self.label(c.get('reason', ''))} {self.text(c['what'])}</h4>"
                f"<p>{self.text(c.get('a', ''))} {self.text(c.get('b', ''))}</p>"
                f"{self.text(c.get('action', ''))} {anchor(quote(c['file']), self.label('Source'))}"
                "</article>"
            )
        return (
            section(
                self.label("Register"),
                '<div data-register><div class="filters">'
                + "".join(filters)
                + "</div>"
                + table(
                    ["ID", *map(self.label, ["Decision", "Status", "Level", "Date", "Due"])], rows, attrs, stacked=True
                )
                + "</div>",
            )
            + section(self.label("Disagreements"), "".join(cards))
            + "".join(details)
        )

    def documents(self) -> str:
        doc = self.book.one("project")
        order = [
            self.block(b)
            for b in md.item_blocks(doc.body, Path(doc.file))
            if (b["type"] == "list" and b["ordered"])
            or (b["type"] == "table" and b["rows"] and re.match(r"^\d", b["rows"][0][0]))
        ]
        files = "".join(
            f"<li>{anchor(quote(d.file), escape(md.heading(d.body, Path(d.file).stem)))}<small>"
            f"{escape(d.file)}</small></li>"
            for d in self.book.files.values()
        )
        return (
            section(self.label("Reading order"), "".join(order))
            + self.from_file("Code map", "reference/codebase.md")
            + section(self.label("Files"), f'<ul class="file-index">{files}</ul>')
        )

    def diagnostic(self, message: str) -> str:
        parts = []
        for part in message.split(" · "):
            if part in self.routes:
                parts.append(self.text(part))
            elif group := next((g for g in ENUMS if part in ENUMS[g]), None):
                parts.append(self.status(group, part) if part in TONES else self.enum(group, part))
            else:
                parts.append(self.label(part) if part in LABELS else self.text(part))
        return " · ".join(parts)

    def render(self) -> str:
        doc = self.book.one("project")
        title = doc.data.get("project") or md.heading(doc.body, "")
        if not title or title.casefold() in {"docs", "documentation", "dokumentacija"}:
            root = self.book.docs.parent
            title = md.heading(md.source(root, root / "README.md"), root.name)
        tabs = list(zip(TABS, (self.why(), self.architecture(), self.decisions(), self.documents()), strict=True))
        check_link = anchor(
            "#check", self.label("Check") + " · " + str(len(self.book.warnings) + len(self.book.errors))
        )
        nav = "".join(anchor("#" + k.lower(), self.label(k)) for k, _ in tabs)
        views = "".join(
            f'<section class="view" id="{k.lower()}"><h2>{self.label(k)}</h2>{body}</section>' for k, body in tabs
        )
        issues = []
        for name, rows in (("Errors", self.book.errors), ("Warnings", self.book.warnings)):
            items = "".join(
                f"<li>{anchor(quote(r['file'][5:]), escape(r['file']) + ':' + str(r['line']))} · "
                f"{self.label(r['code'])} · {self.diagnostic(r['message'])}</li>"
                for r in rows
            )
            issues.append(f"<h4>{self.label(name)} · {len(rows)}</h4><ul>{items}</ul>")
        facts = self.metadata(
            (k, self.text(doc.data.get(f, "")))
            for k, f in [
                ("Version", "version"),
                ("Checked", "valid_as_of"),
                ("Owner", "owner"),
                ("Sources", "sources"),
                ("Not checked", "not_checked"),
            ]
        )
        lead = self.inline(md.relative_links(md.paragraph(doc.body), Path(doc.file)))
        assets = Path(__file__).parent
        css = (assets / "notebook.css").read_text(encoding="utf-8")
        css += "\n@media screen {\n" + "\n".join(sorted(self.static_selectors)) + "\n}"
        js = (assets / "notebook.js").read_text(encoding="utf-8")
        if not any(d.structured for d in self.book.group("component")):
            js = renderer.SCRIPT + js
        return (
            f'<!doctype html>\n<html lang="{self.lang}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{escape(title)}</title><style>{renderer.CSS}{css}</style></head><body><main>"
            '<header class="mast"><div class="status"><span class="skill"><i></i>'
            f'{self.label("Project notebook")}</span><span class="check-link">{check_link}</span></div>'
            f'<h1>{self.text(title)}</h1><p class="lead">{lead}</p>{facts}</header>'
            f'<nav class="tabs">{nav}</nav>'
            f'{views}<section class="view" id="check"><h2>{self.label("Check")}</h2>{"".join(issues)}</section>'
            f"</main><script>{js}</script></body></html>"
        )
