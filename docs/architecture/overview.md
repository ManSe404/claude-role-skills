# Architecture overview

How the packs, the skills, the shared files, the page renderer, the guard hooks and the evals fit together today,
and how the process system built on them is meant to work. The drawings are in [diagrams/](../diagrams/):
[context view](../diagrams/context.md), [container view](../diagrams/container.md),
[a skill run](../diagrams/skill-run.md), [a workflow chain](../diagrams/workflow-chain.md) and
[the process model](../diagrams/process-model.md) (planned). The decisions behind the design are in [adr/](../adr/);
the words are in the [glossary](../product/glossary.md).

## Context

Nothing here runs as a service. The repository is a Claude Code plugin marketplace: Claude Code installs a pack from
it, picks a skill when a request matches the skill's description (or when the person calls it as `/PACK:SKILL`),
and then follows the skill's `SKILL.md`. The skill's scripts run on the person's machine with `python3`, read the
repository or the data the person points at, and print JSON. Claude writes the page as JSON, and the skill's copy of
`render_page.py` draws it into a pages folder outside the repository.

The process system keeps that context and adds three things around it, all planned
([ADR 0010](../adr/0010-processes-compose-skills-skills-write-records.md)):

- **Processes defined in the `workflows` pack.** A template per process (one family at one level) and a planner
  skill that composes the run from the catalogue of skills
  ([ADR 0011](../adr/0011-two-axes-family-and-level.md), [ADR 0015](../adr/0015-the-planner-starts-from-templates.md)).
- **Step records instead of pages.** Each step writes a record against one schema into a run folder outside the
  repository; the process renders one report from the records
  ([ADR 0012](../adr/0012-step-records-in-a-run-folder.md), [ADR 0014](../adr/0014-reports-are-rendered-from-records.md)).
- **Executor skills.** New skills that change code only on the run's branch, in a git worktree outside the person's
  projects ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)).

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
  outbound call has a timeout and is opt-in. The one exception, `shared/worktree.py`, writes git state, and only the
  worktree and branch of a run ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)).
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

## Building blocks

| Block | Where | What it does |
|---|---|---|
| Marketplace | `.claude-plugin/marketplace.json` | one entry per pack: name, source folder, description, version |
| Pack | `plugins/PACK/.claude-plugin/plugin.json` | name, version, description, licence; `dependencies` makes installing `solutions-architect` or `workflows` install the packs they build on |
| Skill | `plugins/PACK/skills/SKILL/SKILL.md` | frontmatter (`name`, `description`, `when_to_use`, `argument-hint`, `hooks`), then the job, input, Steps, Output, Reads, Writes, Never |
| Skill scripts | `plugins/PACK/skills/SKILL/scripts/` | the skill's own counting scripts and its copies of the shared ones |
| Skill references | `plugins/PACK/skills/SKILL/references/` | `example.json` (a filled page from a run on a fixture), `page-format.md`, and the rules or tables the skill reads in its steps |
| Shared files | `shared/` | the single source of `render_page.py`, `page-format.md`, `page-schema.json`, `page-archetypes.json`, `fonts/`, `guard.py`, `chain_status.py`, `record_check.py` with `record-schema.json` and `record-format.md`, `run_folder.py`, the scripts several skills use, and `cloud/` (one `.md` and `.json` per cloud provider) |
| Sync | `tools/sync_shared.py` | copies each shared file into every skill whose `SKILL.md` names it; `--check` fails when a copy is missing or differs |
| Renderer | `shared/render_page.py` | validates a page JSON and draws it as HTML (`-o`), as a Markdown note (`--md`), as a set of pages with one header (`--site`), or as an index of a folder (`--index`); `--check` validates only, against the schema and the page's archetype |
| Guard | `shared/guard.py` | the hook behind every skill's Never rules, see [crosscutting.md](crosscutting.md) |
| Chain status | `shared/chain_status.py` | for a workflow: each step's newest page in a pages folder, with its date, verdict, findings and open items; with `--run`, each step's record in a run folder |
| Run folder | `shared/run_folder.py` | makes a run folder with `run.json`, checks and adds each step's record, says where the run stands, closes it and lists a repository's runs (ADRs 0012, 0019) |
| Gates | `shared/gates.py` | for the process system: runs the repository profile's gate commands, stops with what is missing, and counts consecutive failures in the run folder (no runner calls it yet) |
| Fixtures | `fixtures/acme-*/`, `fixtures/build_fixture.py` | made-up projects with planted problems, built with their git history into an empty folder |
| Evals | `plugins/PACK/evals/CASE/` | cases for `claude plugin eval`: `case.yaml`, `prompt.md`, `fixture.sh` and `graders/` |
| Skills reference | `tools/skills_reference.py` | writes [reference/skills.md](../reference/skills.md) from the marketplace, the manifests and the `SKILL.md` files; `--check` fails when the file is stale |
| Selection check | `tools/selection_check.py`, `tools/selection_cases.json` | which skill Claude picks when every pack is loaded at once; results go to the pages folder |
| Eval table | `tools/eval_table.py` | sums up the eval results under `plugins/PACK/evals/results/` into one Markdown page |
| Role starters | `roles/` | a CLAUDE.md starter per role, for a project that uses the skills |
| Tests and CI | `tests/`, `.github/workflows/ci.yml` | pytest for the scripts, the renderer, the guard, the fixtures and the skill files; CI runs format, lint, types, the sync check, the skills reference check and the tests |

The full map of the repository is [reference/codebase.md](../reference/codebase.md); every pack and skill, with its
scripts and guard, is [reference/skills.md](../reference/skills.md).

## How a shared file reaches a skill

`shared/` is the only place a shared file is edited. `tools/sync_shared.py` holds a table of markers: when a skill's
`SKILL.md` names a marker (for example `render_page.py`, `data_profile.py` or `references/cloud/`), the skill gets the
files behind it at fixed places (`scripts/`, `references/`, `assets/fonts/`). Every skill names `render_page.py` and
`guard.py`, so every skill carries both. The copies are committed, because the installed plugin is the folder as it
is in git. `tests/test_skill_files.py` and CI run the sync with `--check`, so a shared file edited without a sync fails
the build.

A cloud provider is one pair of files, `shared/cloud/PROVIDER.md` and `.json`. Nothing provider-specific goes in a
`SKILL.md` or in the core of a script; a test checks that the cloud skills and the core cloud scripts name no
provider.

## How a skill runs

See [the skill run diagram](../diagrams/skill-run.md).

1. Claude Code lists every installed skill by its `description` and `when_to_use`. When a request matches, or the
   person calls the skill by name, Claude loads the body of `SKILL.md` and Claude Code registers the skill's `hooks:`.
2. The steps run the skill's scripts as `python3 "${CLAUDE_SKILL_DIR}/scripts/NAME.py"`; most skills keep the output in
   Claude's scratchpad, never in the repository. The numbers on the page come from the scripts.
3. Claude reads what the scripts point at, tags every claim it did not count (`[high]`, `[med]`, `[guess]`) and
   writes the page as JSON in the pages folder.
4. `render_page.py` validates the JSON against the page format, the schema and the page's archetype, prints each
   problem with its JSON path, and draws the page. A text-only skill
   renders the Markdown note first and the page beside it. Then `--index` refreshes the folder's index.
5. During that turn the guard runs on every tool call. After the person's next message it steps aside, so what a
   skill does "after the yes" runs under the person's normal permissions.

## The page and its JSON

A page is JSON: `skill`, `title`, `sections` of typed blocks, and on top a `verdict` and `stats`. The format, every
block type and the rule that a page never holds a path from the machine that made it are in
[shared/page-format.md](../../shared/page-format.md). The look and the interactions are in
[design/page-design.md](../design/page-design.md).

Each page declares its `archetype` (`decision`, `map`, `review`, `incident`, `chain` or `report`), and
`render_page.py --check` holds it to `shared/page-schema.json` (a JSON Schema of every field, unknown fields
refused) and to that archetype's rules in `shared/page-archetypes.json`. So pages of one kind have the same
structure whoever wrote them; a page without an archetype is checked as before and only warned about
([ADR 0009](../adr/0009-pages-declare-an-archetype-checked-against-a-schema.md)).

Pages go outside the repository, to `${CLAUDE_PAGES_DIR:-$HOME/claude-pages}/REPO/SKILL-DATE.json`, with the `.html`
(and the `.md` note) beside it. The JSON is kept so a later run can compare.

`facts`, at the top level of the JSON, is not drawn. It holds what a page decided or found in one shape (scope,
regions, data classes, components, dated costs, decisions, assumptions, open items), so a later skill can join pages:
`solution-blueprint` reads the specialists' `facts`, and a workflow step reads the previous step's
([ADR 0003](../adr/0003-a-facts-section-on-every-page.md)). `codebase-map`, `impact`, `bug-hunt`, `test-gap`,
`dependency-audit`, `code-audit` and `ai-review` write no `facts` yet.

## Workflows

A workflow is a skill whose steps call other skills with the Skill tool, in order. See
[the workflow chain diagram](../diagrams/workflow-chain.md). `chain_status.py` lists which steps already have a valid
page from today, so a chain resumes where it stopped; each step reads the previous step's page JSON, never its prose;
the chain ends in one note and page with each step's verdict, what was found, what is still open, and whether the
chain is done by the rule written in the skill. A step's open items come from its page's `facts.open` only, so a step
whose skill writes no `facts` adds its open high findings but none of its open questions. The `workflows` pack depends on every other pack, so installing it
installs them.

These seven chains are the first of the three ways the earlier plan weighed (one workflow skill per process, in one
session). The process system replaces them with templates the planner composes from; see the next section.

## The process system (planned)

See [the process model](../diagrams/process-model.md).

1. **Plan.** The planner reads the task, classifies its level by the written rules (crossing a service boundary or
   a contract, where data lives, the security model, the platform or the cost class, a change revert cannot undo,
   several teams or repositories, a choice between technologies), picks a template, records deviations and writes
   the plan as a record. The person approves it.
2. **Steps.** Each step is a skill. Analysis skills read and write their record; executor skills change the run's
   branch and record the work. An analysis step may be inserted without asking; a change of scope waits for
   approval. A workflow may call another workflow, two levels deep by default.
3. **Gates.** After a change, the gates run; a red gate sends the work back at most three times.
4. **Report.** A script renders the report from the run's records: the family's base, the level's sections and the
   situational sections the records call for, opening with the problem and the approach; the model adds a short
   summary. At the task level the run also ends in a pull request.

### What moves

| Today | In the process system |
|---|---|
| Each skill writes a page (`render_page.py` in every skill) | Each skill writes a step record; `render_page.py` moves to the report layer. Skills move one by one, when a process takes them in ([ADR 0010](../adr/0010-processes-compose-skills-skills-write-records.md)) |
| Page JSON with `facts` and an archetype | The step record schema grows from it; the six archetypes become report templates ([ADR 0012](../adr/0012-step-records-in-a-run-folder.md), [ADR 0014](../adr/0014-reports-are-rendered-from-records.md)) |
| `chain_status.py` finds each step's newest page | Run status from the run folder's records (`run_folder.py status`, `chain_status.py --run`: built, used by no skill yet) |
| Seven fixed chains in `workflows` | Process templates and the planner in `workflows` |
| The guard on every skill | The guard on analysis skills; executor skills are bounded by the run's worktree instead ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)) |
| Plans per pack in `docs/roadmap/` | One file per epic or feature in `docs/product/features/`, one line per item in `docs/roadmap.md`; the old plans are readable at commit [`b1f3804`](https://github.com/ManSe404/claude-role-skills/tree/b1f3804/docs/roadmap) |

## How it is checked

- **Unit tests** (`uv run pytest`) cover the scripts, the renderer, the guard, the page script, the fixtures, the
  selection check and the skill files: the frontmatter, the exact form of the `hooks:` block, the sync, that
  [reference/skills.md](../reference/skills.md) is current, and that the marketplace and the pack manifests agree on
  names, versions and the skills each description lists.
- **Fixtures** are made-up projects with planted problems and decoys. The scripts are tested against them, the
  example pages come from running the skills on them, and the evals run on them.
- **Evals** (`claude plugin eval`) start real Claude sessions on a built fixture and grade what came out. They cost
  money and are run by hand.
- **The selection check** loads every pack at once and asks which skill Claude picks for each prompt, which one-pack
  evals cannot show.

How to run each is in [guides/testing.md](../guides/testing.md).

## Open

- The process system is designed, not built: the step record has its schema and check (`shared/record-schema.json`,
  `shared/record_check.py`) and the run folder its script (`shared/run_folder.py`), but no skill writes a record
  yet; the run's worktree has its helper (`shared/worktree.py`), which no skill uses yet; the planner's rules as code
  and the report templates are still to be written ([roadmap.md](../roadmap.md)).
- `chain_status.py` reads open items only from `facts.open`, and six skills a workflow runs write no `facts`
  ([roadmap.md](../roadmap.md#phase-2-pilot-architecture-assessment), item 2).
