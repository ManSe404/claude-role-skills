# The repository layout

Single source: `shared/repo-layout.md` in claude-role-skills; never edit a copy under a skill (`tools/sync_shared.py`).
`docs-draft` drafts into this layout and `write-docs` writes into it.

Every document has a place in one layout, so a person or an agent finds the same thing in
the same place in every repository. Every repository with a `docs/` folder has the same base set: every folder and
file below exists, and one that does not apply holds one line saying so and why ("Not applicable: this library runs
nowhere, so it has no runbook."). A repository that already follows another documented convention (a company
standard, a docs site) keeps it; the fixed paths below (`docs/adr/`, `docs/diagrams/`) match the common ADR and
C4-as-code conventions. The kinds that have a template in `templates/` start from its skeleton and pass
`doc_check.py` (docs-draft's `doc-kinds.md` says what each kind answers).

```
README.md              what it is and who it is for, run in five minutes, link to docs/README.md
CLAUDE.md / AGENTS.md  rules for agents working in the repository
docs/
  index.html           the generated offline project notebook (ADRs 0028 and 0030)
  README.md            the index: reading order (numbered), each document with status and last checked date
  product/             WHY and WHAT: vision.md, users-and-problems.md, glossary.md,
                       features/README.md (the feature catalogue), features/<feature>.md
  roadmap.md           goals and phases with status, linking to product/features
  design/              product and UX design only: screens, flows, design system, mock-ups (visuals/);
                       never software architecture
  architecture/        HOW it is built: overview.md (context, goals, constraints), components/<id>.md,
                       runtime.md (the flows that matter), data.md, deployment.md, crosscutting.md
                       (security, observability, errors), personal-data.md, risks.md
  diagrams/            diagrams as code in Mermaid: context.md, container.md, flow-<flow>.md (conventions below)
  adr/                 NNNN-short-title.md with a MADR header, or DEC-n.md for a local decision; accepted ADRs stay immutable
  reference/           what exists, checkable against the code: codebase.md, api.md,
                       configuration.md, data-model.md, cli.md; model-card.md and dataset.md where a model
                       is trained; ai.md where a language model is used
  guides/              how to: setup.md, development.md, testing.md, release.md, onboarding.md
  operations/          runbooks, deployment, monitoring: for something that runs somewhere;
                       postmortems/YYYY-MM-DD-<title>.md
```

## Where each kind goes

| Kind | Path |
|---|---|
| README | `README.md` |
| Runbook | `docs/operations/<symptom-or-job>.md` |
| API reference | `docs/reference/api.md` |
| Feature catalogue | `docs/product/features/README.md` |
| Onboarding | `docs/guides/onboarding.md` |
| Architecture document | `docs/architecture/overview.md`, its diagrams in `docs/diagrams/` |
| Notebook decision | `docs/adr/NNNN-short-title.md` (template `madr`) or `docs/adr/DEC-n.md` (`dec`); `adr` remains available for a legacy document |
| Epic or feature (planned work) | `docs/product/features/<item>.md` (template `item`), one line in `docs/roadmap.md` |
| Task | the tracker and its pull request, never a file (template `task-ticket` for the ticket text) |
| Postmortem | `docs/operations/postmortems/YYYY-MM-DD-<title>.md` (template `postmortem`) |
| Notebook diagram | `docs/diagrams/context.md`, `container.md`, `flow-<flow>.md` generated from components and flows |
| AI solution | `docs/reference/ai.md`: models and versions, prompts without their text, tools and permissions, agent limits, evals and thresholds, what data goes to which provider |
| Docs set | the whole layout |

## Project notebook

The header of `docs/README.md` names the project, its id prefix and the date of the facts.
`product/vision.md` holds the outcome, problems, goals and constraints. Each component has one file in
`architecture/components/`, including its outgoing links and runbook. It takes the place of separate
building-block and service descriptions. `architecture/runtime.md` defines flows, `architecture/personal-data.md`
lists data categories (an empty list when none is kept), and `architecture/risks.md` records disagreements.
ADRs can score options against the drivers and describe proposed changes to components and links. A
`DEC-n.md` sentence records a decision local to one component.

Build with `docs_page.py REPO` and validate with `docs_page.py check REPO`. The bilingual field table ships as
`notebook-schema.json` beside the generator. Component files drive the context and container diagrams and one
Mermaid file per flow. The generator owns files with its generated first line. A hand-authored file keeps its
contents. Optional positions in `diagrams/layout.md` affect only the notebook drawing. Repositories can keep
reading their existing vision, architecture, ADR text and diagrams while migrating.

### Document fate at scope approval

For a whole docs set, inventory every existing Markdown file below `docs/` recursively, including the index,
accepted ADRs, hand-drawn diagrams and marked generated files. The draft record's **Document fate** table
has one row per existing path. Use repository-relative paths and name the reason for each action.

| Path | Fate | Destination | Reason |
|---|---|---|---|
| existing path | keep | same path | what stays here (mark generated files that will be refreshed) |
| existing path | move | new path | why the same document belongs there |
| existing path | replace | draft at the same path | which contents are superseded and why |
| existing path | merge | named draft path(s) | what each destination carries forward before the source is removed |
| existing path | remove | — | why the file can go, including an obsolete generated flow |

Merge `docs/architecture/building-blocks.md` and `docs/reference/services/*.md` into the corresponding
component drafts. Preserve distinct responsibilities, operations, entry points and links in those destinations.
Accepted ADRs, with or without headers, always get **keep**. Choose destinations that preserve links from them.
If a hand-drawn diagram occupies a generator path, propose its move or removal explicitly. A kept hand drawing
stays there. New files appear in the draft blocks. Name the generated index and diagram paths at scope approval,
including any hand-authored index that the build would replace.

The scope decision identifies the accepted drafts and rows. A declined or unreviewed row keeps its source.
A merge needs approval for its source and every destination draft. If an exclusion breaks a reference or would
let generation remove an unapproved file, return the changed proposal for review.

## Rules

- No numbers in folder or file names: links, ADR registers and tools point at these paths, and renumbering
  breaks them. Reading order is the numbered list in `docs/README.md`.
- The same base set everywhere: every folder and file of the layout exists, and one that does not apply holds one
  line saying so and why. Nothing outside the layout lives under `docs/`. A script or small tool without a `docs/`
  folder keeps a README alone. In a notebook the vision header carries the known facts, even in a small project.
- `product/vision.md` introduces the project first in the reading order. Its header links the outcome, problems,
  quality goals, constraints, non-goals, questions and solutions. Context and Stakeholders explain the evidence
  and who is affected. The root README links to the introduction.
- Every repository with a `docs/` folder has a feature catalogue, `product/features/README.md`, linked from
  `README.md` and `docs/README.md`: one line on what it covers, a table *Feature | What you can do | Status |
  Where in code | Doc*, then a short paragraph per group. Status is shipped, partial (with the limit named),
  planned or broken, and every row is checked against an entry point (a page, a route, a command, a worker,
  a public function) and its tests. A template lists what a service gets by starting from it, a library
  its public capabilities. Larger features keep their own `features/<feature>.md`, linked from the table.
- A project that is finished or frozen has no `roadmap.md`; its status is one line in `README.md` and
  `docs/README.md`.
- `roadmap.md` holds the project's next items in priority order, each with status, what it touches and what is
  still open.
- Visuals sit with their topic: UX images in `design/visuals/`, architecture in `diagrams/`. A diagram is
  text; an image is allowed only for a mock-up or a screenshot, with its source linked.
- Mermaid conventions: one question per diagram; node ids `<kind>_<name>` (`usr_` person or role, `svc_` service
  or deployable, `db_` database or table, `q_` queue or topic, `st_` file store, `ext_` outside system, `job_` job
  or pipeline, `mdl_` model); a label is the name, then the technology on a second line; a `subgraph` is a
  boundary (a deployable, a trust zone or a level); an arrow says verb and protocol (`-->|"reads, SQL"|`); status
  is a `classDef`: `shipped`, `partial`, `planned`, `broken`; C4 levels are flowcharts drawn by these rules, not
  Mermaid's C4 syntax. `doc_check.py` checks the ids, the classes and the C4 syntax, and warns on an arrow
  without a label.
- Planned work: an epic or a feature has its own `product/features/<item>.md`; a task lives only in the tracker and
  its pull request. The architecture level has no work item: its decision is an ADR, and the epics it creates
  carry the label `arhitektura` and link it. A pull request references its item (`Closes #<n>` on GitHub, `AB#<id>`
  in Azure DevOps).
- A repository's documents are never copied into a wiki. A wiki holds only what belongs to no single repository
  (the overview of a system of several repositories, onboarding to the project, team agreements).
- `reference/` and `architecture/` change in the same commit as the code they describe.
- The repository holds the current truth that ships with the code. Dated status, snapshots, reports, eval
  and experiment results, meeting notes and drafts belong to the owner's notes, not to the repository. ADRs and
  postmortems are the only dated documents a repository keeps, and neither is edited after it is written.
- Moving an existing document into the layout keeps its history (`git mv`) and its content, and the links
  to it are fixed in the same change.
- The language is the one the repository's documents use; when the owner sets a rule (for example English
  for personal repositories, the company language for company ones), that rule wins.
