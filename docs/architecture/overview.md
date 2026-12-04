# Architecture overview

The context, goals and constraints of the packs, the skills and the process system built on them. The rest of the
architecture has one document per question:

- [building-blocks.md](building-blocks.md): the parts of the repository and what each does, and how a shared file
  reaches a skill;
- [runtime.md](runtime.md): a skill run, and a run of the process system;
- [data.md](data.md): what the skills read, what they write and where it lives, the page JSON and the step record;
- [deployment.md](deployment.md): how a pack reaches a machine and where it runs;
- [crosscutting.md](crosscutting.md): the guard hook, paths, errors, untrusted text;
- [risks.md](risks.md): what could make it fail or hard to change, and the debt.

The drawings are in [diagrams/](../diagrams/): the [context view](../diagrams/context.md), the
[container view](../diagrams/container.md), [a skill run](../diagrams/flow-skill-run.md)
and [a process run](../diagrams/flow-process-run.md).
The decisions behind the design are in [adr/](../adr/); the words are in the [glossary](../product/glossary.md).

## Context

Nothing here runs as a service. The repository is a Claude Code plugin marketplace: Claude Code installs a pack from
it, picks a skill when a request matches the skill's description (or when the person calls it as `/PACK:SKILL`),
and then follows the skill's `SKILL.md`. The skill's scripts run on the person's machine with `python3`, read the
repository or the data the person points at, and print JSON. Claude writes the skill's step record as JSON into a run
folder outside the repository, and the skill's copy of `report.py` renders its report through `render_page.py`.

The process system keeps that context and adds three things around it, all built
([ADR 0010](../adr/0010-processes-compose-skills-skills-write-records.md)):

- **Processes defined in the `workflows` pack.** A template per process (one family at one level), a planner skill
  that drafts the run's plan from it, and a runner skill that carries the approved plan out, each step in its own
  subagent ([ADR 0011](../adr/0011-two-axes-family-and-level.md), [ADR 0015](../adr/0015-the-planner-starts-from-templates.md),
  [ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md)). Built: `plan`, `run`, the workflow script `run-plan`
  and fourteen templates, `architecture-assessment`, `model-build`, `data-incident`, `platform-month`, `ship-change`,
  `incident-run`, `new-solution`, `plan-feature`, `plan-epic`, `bugfix`, `deliver-feature`, `dependency-upgrade`,
  `document-repo` and `cloud-fix`, all in the catalogue. The planner's rules choose the template by input and level.
- **Step records instead of pages.** Each step writes a record against one schema into a run folder outside the
  repository; the process renders one report from the records
  ([ADR 0012](../adr/0012-step-records-in-a-run-folder.md), [ADR 0014](../adr/0014-reports-are-rendered-from-records.md)).
- **Executor skills.** Skills that change code only on the run's branch, in a git worktree outside the person's
  projects, and leave the push and the pull request to the runner after the person's merge approval
  ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)). Built: `fix`, `implement`,
  `write-tests`, `write-docs`, `upgrade-deps` and `iac-change`.

Processes run where the skills run: a Claude Code session (terminal or desktop app) or Mission Control, which reads
the same installed plugins. Work items live in a tracker, their description in the target repository
([ADR 0016](../adr/0016-where-processes-run-and-where-work-items-live.md)).

## Goals and constraints

- **A skill works on its own.** An installed plugin has nothing outside its own folder, so every file a skill needs
  is inside `plugins/PACK/skills/SKILL/`. Shared code is copied in, never imported from outside.
- **Claude picks a skill from two lines.** The `description` and `when_to_use` in the frontmatter are all Claude sees
  before it loads the body; together they stay under 400 characters, because with many skills installed Claude Code
  cuts long descriptions.
- **Scripts count, Claude writes.** Scripts are Python 3.11+, standard library only, read-only, JSON on stdout. Every
  outbound call has a timeout and is opt-in. Three exceptions write, each only its own place: `shared/worktree.py` the
  worktree and branch of a run ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)),
  `shared/run_folder.py` the run folder and `shared/gates.py` the failure count in it
  ([ADR 0019](../adr/0019-run-folder-and-worktree-layout.md)).
- **One page, one file.** A page embeds its fonts and script and fetches nothing, so it can be sent to anyone.
- **Read-only until the yes,** enforced by a hook where a program can check it.
- **The same answer twice.** Fixtures are built deterministically, scripts have fixed output, and the tests pin both.

For the process system, planned:

- **Same structure, flexible plan.** Every run follows the skeleton of its level (assessment, decision, plan of the
  children, approval) and its family's report; the planner may only choose and deviate within the catalogue, with
  each deviation recorded.
- **A record is the contract.** Steps hand over records, never prose; another session, Mission Control or a person
  continues from the run folder.
- **Changes only on a branch.** Executor skills touch nothing outside the run's worktree; the person approves the
  plan and merges the pull request.
- **Gates are scripts.** The repository's `make lint typecheck test` and `change-review`'s verdict; without the make
  commands the process stops and asks. At most three rounds of fixes, then it stops
  ([ADR 0017](../adr/0017-gates-approvals-and-evals.md)).
- **Measured before use.** A process enters the catalogue only after its eval.

## How it is checked

- **Unit tests** (`uv run pytest`) cover the scripts, the renderer, the guard, the page script, the fixtures, the
  selection check and the skill files: the frontmatter, the exact form of the `hooks:` block, the sync, that
  [reference/skills.md](../reference/skills.md) is current, and that the marketplace and the pack manifests agree on
  names, versions and the skills each description lists.
- **Fixtures** are made-up projects with planted problems and decoys. The scripts are tested against them, the
  example pages come from running the skills on them, and the evals run on them.
- **Evals** (`claude plugin eval`) start real Claude sessions on a built fixture and grade what came out. They cost
  money and are run by hand. When an example and its eval share a project, these cases measure process,
  hand-back and safety. Their findings can come from the example.
- **Executor code evals** build independent hold-out projects, run Claude behind a destination-limited proxy
  and grade the committed work offline against hidden tests.
- **The selection check** loads every pack at once and asks which skill Claude picks for each prompt, which one-pack
  evals cannot show.

How to run each is in [guides/testing.md](../guides/testing.md).

## Open

- The template evals cover the runner on fixtures. Executor changes still need live runs beyond the recorded
  `bugfix` run. The step record has its schema and check (`shared/record-schema.json`,
  `shared/record_check.py`), the run folder its script (`shared/run_folder.py`), the report its renderer and
  templates (`shared/report.py`, `shared/report-templates.json`), and the planner and the runner (`plan`, `run` in
  `workflows`) carry fourteen templates, `architecture-assessment`, `model-build`, `data-incident`, `platform-month`,
  `ship-change`, `incident-run`, `new-solution`, `plan-feature`, `plan-epic`, `bugfix`, `deliver-feature`,
  `dependency-upgrade`, `document-repo` and `cloud-fix`; all their steps write a record, and the runner stops a step that wrote a page instead with "needs a
  record"; the run's worktree helper (`shared/worktree.py`) serves the executors: `fix` in `bugfix` and
  `incident-run`, `implement` in `deliver-feature`, `upgrade-deps` in `dependency-upgrade`, `write-docs` in
  `document-repo`, `plan-feature` and `plan-epic` (which write documents on the run's branch), `iac-change` in
  `cloud-fix`, and `write-tests`, run alone
  ([roadmap.md](../roadmap.md)).
