# Page design

Every report of a run, and the page of each of the seven chains, is drawn by `shared/render_page.py`, so this is the
design of every skill's output: a skill writes a step record, and `shared/report.py` draws the report of its run
through the same renderer (below). How it is produced is in
[architecture/runtime.md](../architecture/runtime.md#a-skill-run-today); the blocks a record's section holds are those
of [shared/page-format.md](../../shared/page-format.md).

## The look

A hive: a dark amber ground with a faint honeycomb and a warm glow at the top, honey as the one accent, panels with
a honey edge. Counters, tags and the boxes of every diagram are hexagons, the cells of the comb; a flowchart draws
its start and end as capsules. Bricolage Grotesque for text and JetBrains Mono for labels, both inlined with Latin
Extended for Serbian, under the SIL Open Font License ([THIRD-PARTY-NOTICES.md](../../THIRD-PARTY-NOTICES.md)). In
graphs, honey marks what leads to a change and sky blue what it reaches; the chart colours pass the dataviz checks
against the panel. The page is dark only.

The CSS and the shapes live in `shared/render_page.py` (the CSS, and `_hex_plate` for the hexagons), so every skill's
page changes with it.

## What the reader can do

- **Graphs are clickable.** A node shows what leads to it and what it reaches, and a link such as
  `page.html#node=importer` opens the page traced.
- **Long tables** get a filter box, **code blocks** a copy button.
- **Architecture:** the `architecture` block adds a panel per component, flows that play step by step, variants and a
  trust view, with links such as `#flow=order&step=3`.
- **Decisions:** the `decision` block shows options against factors with the reason each one fell.
- **Data models:** the `model` block draws tables with their keys and opens each one's columns; a `reach` view shows
  how far personal data travels.
- **Nested boxes:** the `nested` block draws boxes inside boxes with zoom between levels.
- **Processes:** the `flowchart` block draws a process with branches: start, steps, decisions with their answers, end.
- **One place for all pages:** `render_page.py --index FOLDER` writes an index of every page under a folder, and of
  every run: a run folder is one row, with its date, process, level and status, linked to its report.
- **A note for a vault, a wiki or a pull request:** `--md` writes the same JSON as a Markdown note, each drawing
  replaced by its table. The text-only skills, listed in `shared/page-format.md`, write the note by default.

The page reads the same without its script: the script only adds the interactions above.

## The report of a run

A run ends in one report, rendered by `shared/report.py` from the run's records (ADRs 0014, 0022). Markdown always
(`report.md`, a note for a vault, a wiki or a pull request); an HTML page (`report.html`) at the architecture and epic
level, where a whole is read, or when the person asks. Both are drawn from one report model by `render_page.py`, so
the report has the look above and no design of its own. The page follows the reference layout of ADR 0014:

1. **Provenance line:** run, process, level, repository, date, commit, status and cost, above the title.
2. **A short intro:** what the report is, of which run, and that it was made from the records in the run folder.
3. **The summary and the recommendation** in the verdict plate, the one text the model writes; until it does, the
   plate says so.
4. **Key-number cards:** steps recorded of the plan's, high findings, findings (facts and guesses), open items, cost
   against the estimate, time.
5. **Numbered sections,** in the order of the family's base in `shared/report-templates.json`: Problem and approach
   always first (the ask, the process, the level and the rule that set it, the steps and every deviation with its
   reason, the gates, the approvals); then the base's sections, the level's sections that fit the family (services,
   development, security, and data, cloud and AI when a record covers them, at the architecture level; the features
   planned and the dependencies between deployables at the epic level; the acceptance criteria with the result of each
   one's test and the contract changes at the feature level; the change, its tests and its pull request at the task
   level), one chapter per step in step order, each with its key numbers under its intro; the records always last.
6. **Where sources disagree:** the Conflicts section, only when two records disagree on a severity or a cause at the
   same place, or a gate's result differs between `gates.json` and the last record that ran it.
7. **Details on click:** in Records, each record opens to what it was asked, what it read, its times, cost and facts
   (a `details` block, the browser's own, so it works without the script).
8. **All sources in one place:** Records lists `run.json`, the plan, every record and `gates.json`, each linked
   relative to the report, so the page reads the same wherever the run folder lies.
9. **A legend of states:** the severities, the guess tag, the step statuses and the tones of a verdict, each as a
   chip in its colour (a `legend` block), at the end of Records.

Changes, Conflicts, Decisions and security and Problem (a short postmortem) appear only when the records hold their
data, unless the family's base always shows one (Changes in an execution or documentation report, Decisions and
security in a decision report). The chapters link to their record, and the step numbers in the Steps, Findings and
level tables link to their chapter on the page; the Markdown keeps the links to the records and drops the links
inside the page, whose anchors differ in every tool. A run of one skill gives the provenance line, the intro, the
cards, Problem and approach, the skill's chapter and the records.

The report is in the language of the profile (`language.reports`), English or Serbian in Latin script: the headings,
labels, sentences and the renderer's own words (the verdict's label, the tones, a finding's fix) come from the en/sr
pairs of `shared/report-templates.json`, and the HTML page says its language. What the records hold is drawn as it was
written, and so are the words inside a drawing, which `render_page.py` writes in English.

The legend, the details and a section's key numbers carry their own few lines of CSS, which only a page that uses them
includes, so every skill's page stays byte for byte as it was.

## Checking a change

Render an `example.json` from a skill's `references/` and look at it; headless Chrome `--screenshot` does. The
`architecture` page of `ai-architecture` is the one with the most to try: click a component, press Play on a flow,
switch between the routed workflow and agentic RAG, turn on the trust view. For the report, render a copy of the
example run in `tests/data/runs/` (`python3 shared/report.py COPY`, see
[guides/development.md](../guides/development.md#changing-the-report)) and look at its `report.html`.

