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
The rules of the process system are [below](#the-process-model); the words are in the [glossary](../product/glossary.md).

## Context

Nothing here runs as a service. The repository is a Claude Code plugin marketplace: Claude Code installs a pack from
it, picks a skill when a request matches the skill's description (or when the person calls it as `/PACK:SKILL`),
and then follows the skill's `SKILL.md`. The skill's scripts run on the person's machine with `python3`, read the
repository or the data the person points at, and print JSON. Claude writes the skill's step record as JSON into a run
folder outside the repository, and the skill's copy of `report.py` renders its report through `render_page.py`.

The process system keeps that context and adds three things around it, all built:

- **Processes defined in the `workflows` pack.** A template per process (one family at one level), a planner skill
  that drafts the run's plan from it, and a runner skill that carries the approved plan out, each step in its own
  subagent. Built: `plan`, `run`, the workflow script `run-plan`
  and fourteen templates, `architecture-assessment`, `model-build`, `data-incident`, `platform-month`, `ship-change`,
  `incident-run`, `new-solution`, `plan-feature`, `plan-epic`, `bugfix`, `deliver-feature`, `dependency-upgrade`,
  `document-repo` and `cloud-fix`, all in the catalogue. The planner's rules choose the template by input and level.
- **Step records instead of pages.** Each step writes a record against one schema into a run folder outside the
  repository; the process renders one report from the records.
- **Executor skills.** Skills that change code only on the run's branch, in a git worktree outside the person's
  projects, and leave the push and the pull request to the runner after the person's merge approval. Built: `fix`, `implement`,
  `write-tests`, `write-docs`, `upgrade-deps` and `iac-change`.

Processes run where the skills run: a Claude Code session (terminal or desktop app) or Mission Control, which reads
the same installed plugins. Work items live in a tracker, their description in the target repository.

## The process model

- **Level** is the height of work: architecture, epic, feature, task. **Research** (exploratory data analysis, a
  spike, a proof of concept) is a side track at any level: it opens when a decision lacks a fact, feeds the decision
  of the level that opened it, and its prototype never reaches the main branch.
- **Family** is the activity: assessment (research included), decision and plan, execution, documentation. It is the
  `family` field of each template, and the list of families is built from the templates.
- A **process** is one family at one level, defined by a template in `plugins/workflows/processes/`; a **step** is one
  skill. One role pack gives steps to several families.
- **One skeleton at every level:** assess, decide, plan the children, the person's approval. Code changes only at the
  task level, on a branch that ends in a pull request. A decision at one level creates the plans and documents of the
  level below, and every child links to its parent.
- **The level is set by the boundary the work crosses,** checked in the code and its contracts. The highest level that
  matches wins; the plan and the work item record the rule that set it, and the person confirms it with the plan.
  `shared/boundary.py --rules` prints the rules in the words a record quotes:
  - **architecture**: the work crosses a service boundary or changes a contract between services; changes where data
    lives, who owns it or how personal data is handled; changes the security model (authentication, a trust
    boundary, secrets); changes the platform, the way the system deploys or the order of magnitude of its cost;
    cannot be undone by a revert; touches more than one team or repository; or chooses between technologies or
    patterns;
  - **epic**: several features, or work across several deployables;
  - **feature**: one capability a user sees, or a new contract (an API, a message, a schema);
  - **task**: one pull request in one deployable, with no new contract.
- **The planner starts from a template** and never runs a step. It picks the template by rules, from the kind of input
  and the level, and only once the catalogue holds three processes; before that a process is started by name. It may
  add, drop or swap a step, each deviation recorded with its reason. When no rule matches, or two do, it proposes two
  templates, each with its reason and cost, and the person chooses: the model never chooses alone, and the choice is
  recorded in the plan.
- **The person approves the plan before any change and the merge at the end.** A level's plan of its children and a
  widened scope add approval points (`level`, `scope`). Between them gates decide, and a gate is a script, not a
  judgement: the repository's `make lint typecheck test` (the profile's `gates.commands`), the verdict of
  `change-review`, data checks where the work touches data. A repository without the gate commands stops the process
  with what is missing. At most three rounds of fix and gate: the third failure in a row is `blocked`, and the process
  goes back to the planner. Cost is recorded in every record and in the report; there is no cost limit.
- **A template enters the catalogue only after its eval** passes three runs out of three on a fixture. Before that it
  is a draft, started only by name.
- **One runner carries out every approved plan.** It starts each step in its own subagent with a clean context: the
  step's skill, its input and the paths of the records it reads. Steps that do not read each other's records run in
  parallel. It reads only the records, never plans, and sends what the plan does not cover back to the planner. The
  workflow script and a Mission Control mission carry out the same plan file.
- **Every run ends in one report,** a run of one skill too, rendered by a script from the records with a short summary
  by the model: Markdown at every level, an HTML page only on request, PDF only as the browser's print of that page.
  Each skill owns a section template, its part of a report.
- **Work items** (epic, feature, task) live in the tracker and are written only by `tracker.py`, after the person
  approved their plan: GitHub issues linked as sub-issues and labelled `epic`, `feature` and `task`, or the work item
  types the profile's `tracker.types` maps. The architecture level has no work item: its decision is an ADR in the
  target repository, and the epics it creates carry the label `arhitektura`. An epic or a feature keeps its lasting
  description in the target repository, `docs/product/features/<item>.md` and one line in `docs/roadmap.md`; a task
  lives only in the tracker and its pull request.
- **Work enters through one command,** `/workflows:plan <task>`. A `UserPromptSubmit` hook adds a line pointing a
  request that reads as process work to it and never blocks, and the selection check counts how often plain words
  reach the planner.

## Goals and constraints

- **A skill works on its own.** An installed plugin has nothing outside its own folder, so every file a skill needs
  is inside `plugins/PACK/skills/SKILL/`. Shared code is copied in, never imported from outside.
- **Claude picks a skill from two lines.** The `description` and `when_to_use` in the frontmatter are all Claude sees
  before it loads the body; together they stay under 400 characters, because with many skills installed Claude Code
  cuts long descriptions.
- **Scripts count, Claude writes.** Scripts are Python 3.11+, standard library only, read-only, JSON on stdout. Every
  outbound call has a timeout and is opt-in. Three exceptions write, each only its own place: `shared/worktree.py` the
  worktree and branch of a run,
  `shared/run_folder.py` the run folder and `shared/gates.py` the failure count in it.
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
  commands the process stops and asks. At most three rounds of fixes, then it stops.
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
