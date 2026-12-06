# 0031. Run reports are Markdown; an HTML page only on request; PDF only as an export

Date: 2026-12-05, decided by Stefan.

## Status

Accepted. Replaces, in [ADR 0022](0022-one-runner-and-one-report-per-run.md), "Markdown always; HTML by level" and
"PDF and Word are not made".

## Context

ADR 0022 gives every run a Markdown report and, at the architecture and epic level, an HTML page beside it. Most of
those pages are never opened: the person reads the summary in the session, and the run folder fills with pages. The
page a person does open is the project notebook in the repository ([ADR 0030](0030-the-project-notebook.md)).
Stefan, 2026-12-05: run reports and every other document stay Markdown, with an HTML page only when the person asks;
PDF is only an export, never a source.

## Decision

- A run's report is `report.md` at every level. `report.py` draws `report.html` only with `--html yes`; `--html auto`
  stays accepted and now means Markdown only.
- A step or a runner offers the page and draws it on the person's request. A skill's text that links into the page
  (`report.html#flow=...`) applies only when the page exists.
- A Mission Control mission written from a plan asks for `report.md` alone.
- An HTML page is always drawn from Markdown or records and is never the source: the project notebook, a report
  page on request.
- PDF is the browser's print of an HTML page. No PDF tool enters the repository, and no PDF is a source or is
  committed.

## Consequences

The run folder keeps what is read. A person who wants the clickable page of an architecture or epic run asks for it
in the session or runs `report.py RUN_FOLDER --html yes`. Run folders made before this change keep their pages, and
the pages index lists `report.md` when a run has no page.
