# 0022. One runner carries out every plan, every run ends in one report, and HTML follows the level

Date: 2026-11-29, when Stefan decided who carries out an approved plan, what a skill run on its own gives, and when a
report has an HTML page.

## Status

Accepted. Replaces, in [0010](0010-processes-compose-skills-skills-write-records.md), "a report from that one record
is made when the person asks for it", and, in [0014](0014-reports-are-rendered-from-records.md), the HTML page on
every report.

## Context

[0015](0015-the-planner-starts-from-templates.md) makes the planner a skill that never runs a step, and says that
whatever carries a plan out never plans, but names nothing that carries it out. Today each of the seven workflow
skills holds its chain of steps in its own file, so the gates, the records and the approvals would be written seven
times, and a plan could not depart from the chain. Every skill also renders its own HTML page, so a pages folder fills
with pages nobody asked for. Three things shape the answer:

- a process should be added as data and an eval, not as a new skill with its own logic;
- a person who calls one skill wants the result of that skill's job, readable at once, not a JSON file;
- an HTML page earns its upkeep when a whole is read (a system, a service, a pipeline, a platform, a map), not for
  one pull request, one bug or one ticket, whose Markdown is read where it lands.

## Decision

- **One runner.** A skill `run` in the `workflows` pack carries out an approved plan:
  - it calls each step's skill and hands it the records before it;
  - it runs the gates ([0017](0017-gates-approvals-and-evals.md)) and waits for the person's approval between levels;
  - it writes `run.json` ([0019](0019-run-folder-and-worktree-layout.md)) and renders the report.
  - It never plans. A Mission Control mission or a Claude Code workflow script may later carry out the same plan file.
- **Processes are templates, not skills.** A process is a data file in the `workflows` pack: its family and level,
  its phases, its gates and its report. The format is settled when the runner and the planner are built. The seven
  workflow skills become templates one by one, as each process is rebuilt, and stay as they are until then.
- **Every run ends in one report, a run of one skill too.** Each skill owns a section template: what its part of a
  report shows, such as the findings by severity of `code-audit`.
  - A skill called on its own writes its record and a report: the header, the problem and the approach, its section
    and the records.
  - In a process, the same section is one chapter of the process report.
  - A skill whose work is a document (an ADR, a README, a postmortem) gives that document from its template
    ([roadmap.md](../roadmap.md), phase 1 item 0) and a short report: what was done, where the document is, and what
    is left.
  - An executor gives its pull request description as its report.
- **Markdown always; HTML by level.** A run at the architecture or epic level (a whole system, a service, a pipeline,
  a platform, a map) also gets the HTML page in the reference layout ([0014](0014-reports-are-rendered-from-records.md)).
  A run at the feature or task level gets Markdown only. The person may ask for the page at any level. PDF and Word
  are not made.
- No skill renders a page of its own once it writes records. The report renderer draws every page.

## Consequences

- The gates, the records, the approvals and the report live in one runner, and a new process is a template and its
  eval.
- The Output section of each skill becomes its section template; the six archetypes of
  [0009](0009-pages-declare-an-archetype-checked-against-a-schema.md) shape those sections and the family bases.
- A pages folder holds one report per run, and HTML only where a whole is read.
- The section templates and the level rule belong to the report renderer, [roadmap.md](../roadmap.md) phase 1
  item 3. The runner and the first template, the architecture assessment, belong to the pilot in phase 2.
