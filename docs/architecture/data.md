# Data: what is read, what is written, and where it lives

The skills keep no database and nothing in the repository they look at. They read the person's repository or data,
write pages outside it, and, in the process system, records and worktrees outside it too. The formats are defined
once, in [reference/data-model.md](../reference/data-model.md); the variables that place them are in
[reference/configuration.md](../reference/configuration.md).

## What the skills read

- **The person's repository:** code, git history, documents, CI and infrastructure code. Scripts read it read-only
  and print names and counts. Secrets are kept out by the scripts themselves: `ai_inventory.py` never opens `.env`
  files and prints secrets as kind and length only; `cloud_inventory.py` never opens `*.tfvars`, `*.tfstate` or
  parameter files and masks values that look like secrets (names, ids and roles a provider file lists stay readable
  unless they have the shape of a credential); `containers.py` and `codebase-map`'s `inventory.py` read
  setting names, never values.
- **Data files the person points at:** samples, exports, predictions, logs. `data_profile.py` and `measure.py` print
  counts, never a value of a personal column and never sample rows. For the skills that ship `data_profile.py`, the
  guard refuses a raw read of a file whose header names a personal column and removes e-mail addresses, IBANs and
  JMBGs from shell and Read output ([crosscutting.md](crosscutting.md#the-guard-hook)).
- **Earlier pages and records:** a workflow step, `solution-blueprint` and `postmortem` read earlier pages' JSON or
  step records, never their prose.

Everything Claude reads goes into the model's context through the person's Claude Code session; see
[reference/ai.md](../reference/ai.md).

## What is written, and where

| Data | Where | Written by | Kept |
|---|---|---|---|
| Page JSON, page HTML, Markdown note | `$CLAUDE_PAGES_DIR/<repo>/<skill>-<YYYY-MM-DD>.json`, `.html`, `.md` | Claude writes the JSON, `render_page.py` the rest | kept, so a later run can compare and a chain can resume |
| Folder index | `index.html` in the folder `--index` is given, the pages folder: its pages and its runs | `render_page.py --index` | rewritten on every run |
| Script output | Claude's scratchpad | the skill's scripts | the session's |
| Run folder | `$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/`: `run.json`, `records/NN-<skill>.json`, `gates.json`, `summary.md`, `report.md` and optionally `report.html` (a process report, or a requested standalone report), and `mission.toml` when the run has a Mission Control mission | `shared/run_folder.py` (`run.json`, the records), `shared/gates.py` (`gates.json`), the planner (`records/00-plan.json`, drafted by `process_check.py plan`), the standalone skill (Write saves `summary.md`), `shared/report.py` (the report and any summary supplied by the runner), `shared/mission_from_plan.py write` (`mission.toml`, never written over) | kept after the run ([ADR 0019](../adr/0019-run-folder-and-worktree-layout.md)) |
| Run worktree | `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>/` on the branch `run/<run-id>`, its base in the branch's git config | `shared/worktree.py` | removed when the run closes; the branch until it is merged |
| Repository profile | `$CLAUDE_PROCESS_DIR/profiles/`, `$CLAUDE_PROCESS_DIR/remotes.toml`, the repository's `.claude/process.toml` | the person | read by `shared/profile.py` |
| Guard state | `claude-role-skills-guard/<session>.json` under the system temp folder: the prompt id of each skill's turn | `shared/guard.py` | dropped two days after its session was last touched |
| Eval results | `plugins/PACK/evals/results/`, ignored by git | `claude plugin eval` | outside the repository's history; sum them with `tools/eval_table.py` |
| Selection results | `selection.json` in `--out`, by default `$CLAUDE_PAGES_DIR/claude-role-skills/selection/<YYYY-MM-DD-HHMM>/` | `tools/selection_check.py` | outside the working tree |

Pages and records hold no path that exists only on the machine that made them, so they read the same anywhere
([shared/page-format.md](../../shared/page-format.md)). A person who works for an employer and on their own sets
`CLAUDE_PAGES_DIR` and `CLAUDE_WORKTREES_DIR` per side, so the two never mix.

## The page and its JSON

A page is JSON: `skill`, `title`, `sections` of typed blocks, and on top a `verdict` and `stats`. The format, every
block type and the rule that a page never holds a path from the machine that made it are in
[shared/page-format.md](../../shared/page-format.md). The look and the interactions are in
[design/page-design.md](../design/page-design.md).

Each page declares its `archetype` (`decision`, `map`, `review`, `incident`, `chain` or `report`), and
`render_page.py --check` holds it to `shared/page-schema.json` (a JSON Schema of every field, unknown fields refused)
and to that archetype's rules in `shared/page-archetypes.json`. So pages of one kind have the same structure whoever
wrote them; a page without an archetype is checked as before and only warned about
([ADR 0009](../adr/0009-pages-declare-an-archetype-checked-against-a-schema.md)).

A page embeds its fonts and its script and fetches nothing, so it can be sent to anyone. The JSON is kept beside it so
a later run can compare.

`facts`, at the top level of the JSON, is not drawn. It holds what a page decided or found in one shape (scope,
regions, data classes, components, dated costs, decisions, assumptions, open items), so a later skill can join pages:
`solution-blueprint` reads the specialists' `facts`, and a workflow step reads the previous step's
([ADR 0003](../adr/0003-a-facts-section-on-every-page.md)). `impact` and `bug-hunt` write no `facts` yet;
`codebase-map`, `code-audit`, `dependency-audit`, `test-gap` and `ai-review` write a step record, which has its own
`facts` and `open`.

## The step record (planned use)

The step record grows from the page: a section's stats and blocks are the page's, by reference, and the record adds
what the step read, its findings with their place and tag, its decisions, open items and verdict, the work it did on
the run's branch (and whether that change was taken back), its status, the step it proposes next and its cost
([ADR 0012](../adr/0012-step-records-in-a-run-folder.md), [shared/record-format.md](../../shared/record-format.md)).
Every record, plan and `run.json` names the version of the schema it was written to, `record/1`, so a runner can tell
which contract wrote a run folder ([ADR 0026](../adr/0026-record-schema-version-and-rollback.md)).
`shared/record_check.py` checks it, `shared/run_folder.py add` checks it again before it lands in a run folder, and an
example run folder is in `tests/data/runs/`. The planner writes the plan record, and the ten steps of the
architecture assessment (`codebase-map`, `arch-c4`, `code-audit`, `dependency-audit`, `test-gap`, `data-review`,
`cloud-review`, `ai-review`, `security-audit`, `threat-model`), the five of the model build (the `ds-` skills), the
seven skills of the data-engineer pack, the steps of the data incident and the platform month among them, the four of
the data-analyst pack, the four of the ai-engineering pack, the rest of the software-engineering pack (`impact`,
`bug-hunt`, `change-review`, `docs-draft`, `incident-triage`, `postmortem`, the steps of ship a change and the incident
run), the rest of the AI, data, software and cloud architect packs (`ai-pattern`, `ai-stack`,
`ai-architecture`, `data-platform`, `data-model`, `data-map`, `arch-style`, `arch-review`, `arch-evolve`,
`cloud-map`, `cloud-design`) and the solutions-architect pack (`solution-brief`, `solution-blueprint`, the steps of the
new solution with the specialists and two reviews) write their step records; the runner stops any other step, which
wrote a page, with "needs a record" (roadmap phase 2, item 1). `solution-blueprint` joins those records as it joins
pages: their `facts` keep the page shape, and given one run folder it joins that run's records alone. `solution-brief`'s
record names the areas a brief needs (`facts.areas`), which `process_check.py plan --record` turns into the specialist
steps of a plan. In its `facts.requirements`, a hard constraint carries `hard: true`, a stable ID, exact text and source.
The blueprint uses the same ID in its Hard constraints table and counts each status in the verdict. `run.json` holds the commit the
repository was at when `run_folder.py new --git` made the run, so a report requested later can name that commit.
