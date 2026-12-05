# 0030. Every document is Markdown from a template; HTML is drawn on request, and PDF is only an export

Date: 2026-12-05, proposed in a plan-epic run from Stefan's request of the same day; Stefan decides.

## Status

Proposed. Once accepted, it replaces, in [0022](0022-one-runner-and-one-report-per-run.md), "Markdown always; HTML by
level" and "PDF and Word are not made".

## Context

- [0022](0022-one-runner-and-one-report-per-run.md) gives a run at the architecture or epic level an HTML page beside
  its Markdown report (`shared/report.py:65`, `:1199`) and rules out PDF and Word. Stefan, 2026-12-05: run reports
  are Markdown, with HTML only when the person asks; PDF is only an export, never a source.
- Documents are read by people and by agents, and a Markdown file in a fixed shape serves both. Five kinds have a
  template today (`shared/templates/`: adr, item, task-ticket, postmortem and three diagrams), checked by
  `shared/doc_check.py`, which reads headings, placeholders and Mermaid rules, not tables (`shared/doc_check.py:15`).
  A vision, an architecture overview, a feature catalogue, a configuration reference, a risks page, an onboarding
  guide and a runbook have none, so their sections differ between repositories.
- `shared/mission_from_plan.py:79` keeps its own copy of the level rule and asks Mission Control for `report.html` at
  the architecture and epic level (`:251`); no test ties the copy to `report.py`.
- Existing run folders hold `report.html` files. The pages index and the Stop hook take `report.md` when there is no
  page (`shared/render_page.py:4832`, `plugins/workflows/hooks/handback_check.py:200`).

## Decision

- Every document is Markdown. The kinds of the layout without a template get one: `vision`,
  `architecture-overview`, `feature-catalogue`, `configuration`, `risks`, `onboarding` and `runbook`, each with
  Serbian headings and checked by `doc_check.py`. A template may declare the columns of a table, and `doc_check.py`
  holds a document to them.
- Run reports are Markdown at every level. `report.py` writes `report.html` only with `--html yes`; `auto` stays
  accepted and means Markdown only. `mission_from_plan.py` asks for `report.md` alone.
- An HTML page is drawn from Markdown and is never the source: a report page on request, `docs/index.html`
  ([0028](0028-one-generated-overview-page-of-the-docs.md)) and the project intro
  ([0031](0031-a-project-intro-page-written-by-uvod.md)).
- PDF is only an export, made by the browser's print of an HTML page. No PDF tool enters the repository, and no PDF is
  a source or is committed.
- Lost: HTML by level, because the pages folder fills with pages nobody opens. Lost: a PDF tool in the repository,
  because it adds a dependency for an export the browser already makes. Lost: headings-only checks for every
  template, because the feature catalogue's columns could not be held.

## Consequences

- Easier: one rule for every report, and documents of one kind look alike across repositories, so a page drawn from
  them (`docs/index.html`, the intro) can rely on their sections.
- Harder: a person who wants a page for an architecture or epic run asks for it with `--html yes`; six skills that
  link `report.html` anchors make those lines conditional; an open mission file that asks for `report.html` must
  finish, or have its report rendered with `--html yes`, before the change ships.
- Work: the epic in `docs/product/features/project-intro-from-markdown.md`. The check that it holds:
  `tests/test_report.py` shows no page without `--html yes`, and `tests/test_doc_check.py` lists fourteen templates.
