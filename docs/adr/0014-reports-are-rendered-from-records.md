# 0014. Reports are rendered from records

Date: 2026-11-29, when Stefan asked that reports always follow standard templates, with sections that depend on what
happened.

## Status

Accepted

## Context

Each skill drew its own page, so reports differed by skill rather than by the kind of work. Stefan wants one standard
per kind of work, plus sections that appear only when something happened: code changed, sources disagreed, a step
went wrong. He also has a reference layout from earlier architecture pages: one HTML file whose data is kept apart
from its drawing, with a provenance line, key numbers, details on click and a list of places where the sources
disagree.

## Decision

- A script fills the report template from the run's records. The model writes only the summary and the
  recommendation. The same events give the same shape, and every number comes from a record.
- Output: Markdown always, an HTML page, and one line with a link in the person's notes.
- Every report has:
  - a header: run, process, level, repository, date, commit, status, cost;
  - **Problem and approach**, always first: the problem, for whom, how we know; the chosen process and steps from the
    plan, with any deviation and its reason;
  - a base per family (assessment, decision and plan, execution, documentation);
  - sections per level; an architecture assessment has services, development, security, and data, cloud or AI when
    the repository has them;
  - the records it was made from, at the end.
- Situational sections, chosen by the script from the records:
  - **Changes**: a record lists changed files; a short diff summary, the tests and the pull request;
  - **Conflicts**: records disagree on a cause, a severity or a time, or the branch conflicts with its target or with
    another run;
  - **Decisions and security**: decisions with an ADR draft; security findings lifted to the top;
  - **Problem**: a short postmortem when a step was blocked, a gate failed three times or a change was rolled back.
- A real production incident also gets a full postmortem as its own document (documentation family), which the report
  links in a short section.
- The HTML follows the reference layout: provenance line (state, date, commit), a short intro saying what this is and
  from which sources, key-number cards, numbered sections, a legend of states, details on click, all sources in one
  place, and "where sources disagree". Records become page data, and the renderer draws it.
- The six archetypes of [0009](0009-pages-declare-an-archetype-checked-against-a-schema.md) are the starting point for
  the family bases. `render_page.py` and its schema check move to this layer.

## Consequences

- Report templates are a shared contract and change together with the record schema
  ([0012](0012-step-records-in-a-run-folder.md)).
- A new family base or level section is a template change, reviewed like code.
- Reports compare across runs and repositories.
- Reports are dated output: they live in the run folder and in the notes, never in the repository.
- The templates and the report script are planned, not built.
