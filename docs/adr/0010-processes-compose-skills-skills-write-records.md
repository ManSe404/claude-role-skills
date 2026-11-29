# 0010. Processes compose skills; skills write records, processes write reports

Date: 2026-11-29, when Stefan decided that the repository is a system of processes, not a set of skills run one at a
time.

## Status

Accepted. Supersedes the part of [0009](0009-pages-declare-an-archetype-checked-against-a-schema.md) that has every
skill write its own page.

## Context

Fifty skills each end in a page (JSON and HTML). The seven workflow skills chain analysis pages, and nothing runs a
repeated piece of work the same way unless someone asks for that chain by name. Every skill decides the shape of its
own output, so two runs of the same kind of work give reports of different shapes when different skills took part. A
page per step is noise when a process runs five steps: the reader wants one report at the end. Other runners (a
second session, Codex, Mission Control) need a hand-over they can read and check, not a page written for a person.

## Decision

- The repository is a system of processes. A process (also called a workflow) composes skills, hands each step the
  records of the steps before it, checks gates, and ends in one report.
- A skill does one step and writes a step record ([0012](0012-step-records-in-a-run-folder.md)). It writes no report,
  page or document about its work.
- Executor skills ([0013](0013-executor-skills-change-code-only-on-a-run-branch.md)) do produce work: code, tests,
  ADRs and documents on the run's branch. That is the work itself, not a report about it.
- Reports are written only at the end of a process, from its records
  ([0014](0014-reports-are-rendered-from-records.md)). A skill run on its own writes its record; a report from that one
  record is made when the person asks for it.
- Process definitions (templates, gates, which report) live in the `workflows` pack, beside the skills they use. The
  role packs stay as they are and form the catalogue of steps. The repository keeps its name.
- From 0009: the page schema becomes the starting point of the record schema, and the six archetypes move from the
  skills to the report templates. `render_page.py` and its checks stay, in the report layer.
- Skills move to records one at a time, when the first process uses them. Until then they write pages as today.

## Consequences

- One hand-over format serves every runner, and a report looks the same whichever skills took part.
- For a while two output styles live side by side: pages from skills not yet moved, records from those that have.
- Each skill's Output section, example and eval change when it moves; evals that check a page check a record instead.
- The `facts` section of [0003](0003-a-facts-section-on-every-page.md) becomes part of the record.
- None of this is built yet: the record schema, the report layer and the first process are planned in
  [roadmap.md](../roadmap.md).
