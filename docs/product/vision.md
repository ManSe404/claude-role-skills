# Vision

## The problem or opportunity

Work that keeps coming back, such as taking over a repository, assessing a system before a decision, fixing a bug
or planning a feature, runs in Claude Code as one-off chats or as single skills. Each skill does its own step well.
Nothing makes the whole piece of work run the same way every time: the same steps for the same kind of task, the
same hand-over between them, the same gates, and one report at the end that has the same shape whoever ran it.

How we know, from the repository:

- **Skills that only describe the work leave the facts to Claude's reading.** Anthropic's `engineering` plugin
  (v1.2.0) is 765 lines of templates and checklists, with no scripts and no evals
  ([engineering-pack-v2.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md#what-the-comparison-showed)).
  Its skills read like processes ("reproduce, isolate, diagnose, fix"), but each is one prose file: there is no
  hand-over to a next step, no record a later step can read and no rule that says when the work is done.
- **The role skills were steps, not processes.** Before the process system each of the fifty skills ended in its own
  page. The seven chains in `workflows` run analyses in order and end in a chain page, but none of them changes code,
  and none has a documented eval command ([guides/testing.md](../guides/testing.md#open)).
- **The guard stops unattended work.** While a skill runs, its hook asks before every change to files, git or
  packages; in a headless run (`claude -p`) nobody can answer, so "ask" means "no"
  ([ADR 0004](../adr/0004-a-guard-hook-enforces-the-never-rules.md)). A process that is meant to fix and test on
  its own cannot use the skills for the change.
- **Work happens at different heights.** A choice between platforms, a plan for an epic, the design of a feature
  and a one-line fix are different kinds of work. The skills do not say at which height they work, and nothing turns
  a decision at one height into the plans below it.
- **Pages differ by skill.** The archetypes made pages of one kind look alike
  ([ADR 0009](../adr/0009-pages-declare-an-archetype-checked-against-a-schema.md)), but a run of several skills still
  ends in several pages, and the report a person or a client reads is not one standard document.

Open: the repository records no measurement of how often a piece of work runs differently from one time to the
next, and no user reports or interviews; the need is the owner's.

## How we solve it

A process system built on the role skills. The role packs stay; they become the catalogue of steps.

- **Two axes.** A *family* is a kind of activity: Assessment (research included), Decision and plan, Execution,
  Documentation. A *level* is a height of work: architecture, epic, feature, task, with research as a side track at
  any level. A *process* (a workflow) is one family at one level: an architecture assessment, an epic plan, a bug
  fix. ([ADR 0011](../adr/0011-two-axes-family-and-level.md))
- **One skeleton at every level:** assessment, decision, plan of the children, approval. A decision at one level
  produces the plans and documents of the level below. Code changes only at the task level, on a branch, and the work
  ends in a pull request.
- **A planner composes the process.** It sets the level by written rules, picks one of fourteen templates by the kind
  of input and the level, records every deviation with its reason, and proposes the plan for approval; while every
  template is a draft, the person's yes starts it by name. Something unplanned goes back to the planner, which drafts
  a new plan; inserting a step into a running plan is not built.
  ([ADR 0015](../adr/0015-the-planner-starts-from-templates.md), [ADR 0020](../adr/0020-levels-by-boundary-and-the-planners-choice.md))
- **Skills write records, processes write reports.** A step does its job and writes a *step record*: JSON against
  one schema, in a run folder outside the repository, with what it read, what it found, what it changed and what
  should come next. A process ends in one report that a script renders from the records, with a short summary by the
  model: Markdown, and HTML at the architecture and epic level. Every skill of the ten role packs writes a record,
  run in a process or alone; only the three chains left still end in a chain page, until their templates' evals pass
  (`take-over` now starts the planner with the architecture assessment).
  ([ADR 0010](../adr/0010-processes-compose-skills-skills-write-records.md),
  [ADR 0012](../adr/0012-step-records-in-a-run-folder.md),
  [ADR 0014](../adr/0014-reports-are-rendered-from-records.md))
- **A standard report.** A base per family, sections per level, and situational sections that the script adds when
  the records show the event: changes, conflicts (between findings and in git), decisions and security, a problem or
  short postmortem. Every report opens with the problem and the approach.
- **Executor steps work only on a branch.** Six executor skills (`fix`, `implement`, `write-tests`, `write-docs`,
  `upgrade-deps`, `iac-change`) write code, tests, documents, dependencies and infrastructure code without asking at
  every change, but only on the run's branch, in a worktree outside the person's projects; they never push. Analysis
  skills keep the guard. ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md))
- **Gates and approvals.** The person approves the plan and the merge. Between them, gates decide: the repository's
  `make lint typecheck test` and the verdict of `change-review`. A failed gate sends the work back at most three
  times, then the process stops and asks. A process enters the catalogue only after its eval.
  ([ADR 0017](../adr/0017-gates-approvals-and-evals.md))
- **Work items in a tracker, their description in the repository.** Epics, features and tasks live in the tracker
  (GitHub issues, or Azure DevOps for work repositories, written only after approval). Their lasting description
  lives in the repository, one file per item from a template (`docs/product/features/<item>.md`) and one line per
  item in `docs/roadmap.md`, so several people can plan in one repository without editing the same file. A
  repository profile sets the git flow, the report language and the standards that apply.
  ([ADR 0016](../adr/0016-where-processes-run-and-where-work-items-live.md))

What stays from the role packs: scripts count and Claude tags what it did not count
([ADR 0001](../adr/0001-scripts-count-claude-reads-and-tags.md)), shared files are copied into each skill, analysis
skills are read-only, and every part is tested on made-up projects with planted problems.

What the person does differently: they state the task. The planner answers with a plan (the process, the level and
the rule that set it, the steps and why), and they approve it. The process runs, writes records, stops at a gate it
cannot pass, and ends in one report; at the task level it also ends in a pull request that the person merges.

## Why this way

| Chosen | What lost, and why | Where it is recorded |
|---|---|---|
| Processes compose skills; skills write records, processes write reports | Each skill writing its own page: a run of several skills ends in several pages and no standard report | [ADR 0010](../adr/0010-processes-compose-skills-skills-write-records.md), [ADR 0009](../adr/0009-pages-declare-an-archetype-checked-against-a-schema.md) |
| Steps that count with scripts and hand over a record | Prose-only skills, such as a generic `engineering` plugin: each describes a procedure inside one file, with no hand-over and no rule for done, and leaves the facts to Claude's reading | [ADR 0001](../adr/0001-scripts-count-claude-reads-and-tags.md), [engineering-pack-v2.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md#what-the-comparison-showed) |
| Two axes, family and level, with one skeleton | Four families by kind of work (analysis, development, architecture, documentation): architecture is a height of work, not a kind, and planning happens at every height | [ADR 0011](../adr/0011-two-axes-family-and-level.md) |
| A planner that starts from templates and records deviations | Free orchestration, where the model composes any chain: every run differs and nothing can be measured. Fixed chains only, as in today's `workflows`: too rigid for a task that does not fit, and they only analyse | [ADR 0015](../adr/0015-the-planner-starts-from-templates.md) |
| Step records as JSON against one schema, in a run folder outside the repository | Markdown with front matter (hard to check), records in the run's branch, in the agent's memory or in a notes vault | [ADR 0012](../adr/0012-step-records-in-a-run-folder.md) |
| New executor skills, without the guard, that change only the run's branch | A guard that knows the approved plan (one more complex hook), or a process that writes code itself (no standard in the work) | [ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md), [ADR 0004](../adr/0004-a-guard-hook-enforces-the-never-rules.md) |
| Reports rendered by a script from records, with a model summary | The model writing the whole report from a template: the shape and the numbers can drift | [ADR 0014](../adr/0014-reports-are-rendered-from-records.md) |
| Processes run in Claude Code and Mission Control; items in a tracker, their description in the repository | A runner of our own (ruled out earlier: the hand-over already exists); plans only in the repository or only in the tracker | [ADR 0016](../adr/0016-where-processes-run-and-where-work-items-live.md), [workflows.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md#three-ways-to-run-them) |
| Approval of the plan and the merge, gates in between, an eval before the catalogue | Approval after every step (the process waits on the person), or only at the merge (the person first sees a finished change) | [ADR 0017](../adr/0017-gates-approvals-and-evals.md) |

Kept from the role packs, each with its decision record: one cloud pack with a pair of files per provider
([ADR 0006](../adr/0006-one-cloud-pack-with-a-pair-of-files-per-provider.md)); deciding skills that rule options out
and never choose ([ADR 0007](../adr/0007-deciding-skills-rule-options-out-and-never-choose.md)); a `facts` section
that lets pages join ([ADR 0003](../adr/0003-a-facts-section-on-every-page.md)), which grows into the step record;
descriptions that name their subject ([ADR 0008](../adr/0008-descriptions-name-their-subject.md)); separate skills
for code and design reviews ([ADR 0005](../adr/0005-code-audit-reviews-code-arch-review-reviews-designs.md)); shared
files copied into each skill ([ADR 0002](../adr/0002-shared-files-are-copied-into-each-skill.md)).

## For whom

- **People who run engineering, data and architecture work with Claude Code** and want it to run the same way every
  time: assess a system, decide, plan epics and features, fix and change code, keep the documentation true. Personal
  and work repositories alike; a repository profile adapts the git flow, the language and the standards.
- **Agents that pick up the work:** another Claude Code session, Mission Control, or a person reading the run
  folder. The step record is the contract they read.

The role packs, now the catalogue of steps, are listed with their skills in the
[feature catalogue](features/README.md). They work in Claude Code, with `git` and Python 3.11 or newer
([guides/setup.md](../guides/setup.md)).

Who decides:

- **In a run, the person who started it.** They approve the plan and the merge; the process stops and asks when a
  gate fails three times or when a change would widen the scope.
- **About the project, the repository owner.** Decisions are in [adr/](../adr/); what comes next is in
  [roadmap.md](../roadmap.md).

Open: who in a team decides to adopt the processes, and on what evidence, is not written down.

## What it is not

- **Not a runtime of its own.** Processes run in Claude Code (the `run` skill or the workflow script, in the terminal
  or the desktop app) or under a Mission Control mission. This repository holds the skills, the process templates, the
  schemas, the scripts and the renderer.
- **Not CI.** Gates run the repository's own commands during a run; the repository's pipeline stays where it is.
- **Never merges.** A process opens a pull request; the person merges it.
- **Not a tracker.** Work items live in GitHub issues or Azure DevOps; a process writes to them only after approval.
- **Not a deployer and not a model trainer.** The cloud skills do not deploy; the data-scientist skills read data
  and predictions and do not train or serve models.
- **Not a general assistant.** A quick question, a look at a table or one-off SQL needs no process.
- Not an eval runner. The `ai-engineering` skills read the files an evaluation, a retrieval log or a tracer left;
  they never call a model, a judge, a store or the application.

## How we know it works

Results are not kept in this file. Each check says where and how it is measured.

- **The parts hold, on every pull request.** The CI job `checks` runs `ruff format --check`, `ruff check`, `mypy`,
  `python3 tools/sync_shared.py --check` and `uv run pytest`; the tests pin the scripts' output on deterministic
  fixtures and check the renderer, the guard and the form of every skill file
  ([guides/testing.md](../guides/testing.md#unit-tests)).
- **A skill finds the planted problem, and beats plain Claude.** `claude plugin eval` runs each pack's cases on a
  built fixture, with and without the plugin ([guides/testing.md](../guides/testing.md#evals)).
- **Claude picks the right skill.** `tools/selection_check.py` loads every pack and checks which skill fires for
  each prompt ([guides/testing.md](../guides/testing.md#selection-check)).
- **A process does what its template says.** A process enters the catalogue only after its eval on a fixture,
  passed in three runs out of three. Every template has its case (`plugins/workflows/evals/<template>-runs-the-plan`,
  and `run-carries-out-the-plan` for the architecture assessment); ten have passed, `architecture-assessment` (2026-11-30), `bugfix`, `ship-change`, `incident-run`, `platform-month`, `dependency-upgrade`, `document-repo`, `cloud-fix`, `deliver-feature` and `new-solution`
  (2026-12-02), so they are in the catalogue; the other four are drafts.
- **Records and reports keep their shape.** `record_check.py` refuses a record, a plan or a `run.json` that does not
  match the schema, `run_folder.py add` refuses to add one, and `report.py` refuses to render a run with one.
- **The planner picks the right process.** The planner's rules are tested on English and Serbian tasks
  (`tests/test_process_check.py`), and the selection check holds cases whose expected skill is the planner; which
  template a model picks by itself is measured once three templates are in the catalogue; ten are now, and no eval
  measures that choice yet.

Open:

- No process eval has run yet; the architecture assessment was piloted on a fixture and a personal repository, and one
  `bugfix` run has changed a personal repository (the owner's steps are at the end of the [roadmap](../roadmap.md)).
- What counts as "beats plain Claude" (which runs, how many per case, what difference is enough) is not defined.
- No measure of real use (findings confirmed, time saved) is defined.

## Principles

- One skill, one repeated job; one process, one family at one level.
- Skills write records; only a process writes a report.
- Analysis is read-only. Executor skills change code only on the run's branch.
- Nothing is posted and nothing is merged by a process: drafts and pull requests wait for the person.
- Each skill works on its own, because an installed plugin has nothing outside its own folder.
- Nothing real in fixtures and examples: fictional names, `example.*` addresses, no client data.
