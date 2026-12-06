# 0030. The project notebook

Date: 2026-12-05, decided by Stefan.

## Status

Accepted. Supersedes [ADR 0028](0028-one-generated-overview-page-of-the-docs.md) as to what `docs/index.html` shows.

## Context

ADR 0028 made `docs/index.html` a generated overview of `docs/`. In practice it lists the documents and draws the
diagrams. The first run of `document-repo` on a real repository showed that this is not the page a new person
needs. What helps is an introduction to the project: why it exists, a picture of its parts that can be clicked,
the flows through them, their state, the known gaps and the decisions. A page made by hand for that repository
did this well, but nothing kept it current.

A documentation model built as an example on claude.ai, a notebook of a fictional project, does both. Its facts
stay in the YAML headers of Markdown files: the outcome and the problems, one file per component, the flows, the
personal data and the decisions. A script builds the page from those files and checks them.

## Decision

Every repository documents itself as a project notebook: Markdown files with headers in the layout of
[repo-layout.md](../../shared/repo-layout.md), and one page built from them. Personal and ExpertGroup repositories
use the same model. The field names are in the repository's language: English in personal repositories, Serbian
in ExpertGroup ones. One table maps the two, so one generator and one check serve both.
[reference/notebook.md](../reference/notebook.md) lists the files and their fields.

- `docs/README.md` names the project and its id prefix. Every outcome, problem, quality goal, constraint, open
  question, personal-data category and decision has an id made of that prefix, its kind and a number
  (`SVK-QG-1`), and the page links each mention of one.
- One file per component, `docs/architecture/components/<id>.md`, replaces `building-blocks.md` and
  `reference/services/<name>.md`. Its links to other components are the edges of the diagram.
- `docs/architecture/personal-data.md` exists in every repository, with one line when none is kept.
- A decision is an ADR in MADR form with a header in `docs/adr/`. A small decision inside one component is
  `DEC-n` there, one sentence; it becomes an ADR as soon as it touches a system boundary, personal data, cost
  or an interface. Accepted ADRs without a header stay as they are: the generator reads their Status.
- `docs_page.py` writes the Mermaid diagrams of `docs/diagrams/` from the component files. Nobody writes them by
  hand.
- The page has the tabs Why, Architecture, Decisions and Documents, in the language of the documents. The
  diagram lays itself out from the links and colours each component by its state; `docs/diagrams/layout.md`
  may place boxes by hand.
- The page shows where the documents disagree, found by the check or listed in `docs/architecture/risks.md`,
  and draws every open decision before and after its impact.
- `docs_page.py check` reports errors and warnings. An error fails the build and the repository's lint.

## Consequences

Writing documentation means filling headers. `docs-draft` gets a template for each kind of file, and
`document-repo` writes them. Existing repositories move to the model through an item in their own roadmap.
ExpertGroup repositories take it through the ExpertGroup roadmap after Stefan's approval. Until a repository
moves, the generator draws the page it can from the files it finds.

A Deployment tab with icons for where the services run, in a cloud or on premises, is the next step and not part
of this decision.
