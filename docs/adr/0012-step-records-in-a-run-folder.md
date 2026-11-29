# 0012. Step records: one JSON schema, kept in a run folder outside the repository

Date: 2026-11-29, when Stefan decided that a skill writes only a record of what it did, in a standard others can pick
up.

## Status

Accepted

## Context

Workflows hand pages over today: `chain_status.py` reads each step's newest page, its verdict and `facts.open`. A page
mixes the facts a next step needs with what a person needs to read it, and only some skills write `facts`. Other
runners (a second session, Codex, Mission Control, a person) can continue a run only if every step leaves the same
machine-checkable trace. [0003](0003-a-facts-section-on-every-page.md) and
[0009](0009-pages-declare-an-archetype-checked-against-a-schema.md) already give a `facts` section and a schema to
build on.

## Decision

- Every step writes one record: JSON checked against one schema in `shared/` (planned, grown from `page-schema.json`).
  Unknown fields are refused, as in 0009.
- The record has these fields:
  - `run`, `step`, `skill`, `version`, `started`, `ended`;
  - `input`: what was asked (`ask`) and which earlier records it read (`reads`);
  - `facts`: what the scripts counted ([0001](0001-scripts-count-claude-reads-and-tags.md));
  - `findings`: each with its place (file and line, or document and line), severity, evidence, and the tag `fact` or
    `guess`;
  - `decisions`, `open`, `verdict`;
  - `work`: branch, commit, files changed, tests run with their command and result;
  - `status`: `done`, `blocked` or `needs-approval`;
  - `next`: the step it proposes;
  - `cost`: tokens, money and minutes.
- Records live in a run folder outside the repository: `<pages-dir>/<project>/runs/<run-id>/`, one file per step,
  where `<pages-dir>` comes from `CLAUDE_PAGES_DIR` as the pages do today. The run's plan is a record too, and the
  report lands in the same folder.
- Records are not kept in the agent's memory: memory is loaded into every session and belongs to one machine.
- Any runner continues a run from its folder: it reads the records, finds the last status and the proposed next step.

## Consequences

- A step can be rerun or resumed from its inputs, and a run can move between runners.
- The repository stays clean: dated output never enters it.
- The schema is a contract. A new field changes the schema, the report templates and their tests together.
- Retention of old runs, and access to a run from a second machine, are open.
- The schema does not exist yet; it is planned in [roadmap.md](../roadmap.md).
