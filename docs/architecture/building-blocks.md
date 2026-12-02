# Building blocks

The parts of the repository and what each does. They are drawn in the [container view](../diagrams/container.md);
how they work together at run time is in [runtime.md](runtime.md). The full map of the files is
[reference/codebase.md](../reference/codebase.md); every pack and skill, with its scripts and guard, is
[reference/skills.md](../reference/skills.md).

| Block | Where | What it does |
|---|---|---|
| Marketplace | `.claude-plugin/marketplace.json` | one entry per pack: name, source folder, description, version |
| Pack | `plugins/PACK/.claude-plugin/plugin.json` | name, version, description, licence; `dependencies` makes installing `solutions-architect` or `workflows` install the packs they build on |
| Skill | `plugins/PACK/skills/SKILL/SKILL.md` | frontmatter (`name`, `description`, `when_to_use`, `argument-hint`, `hooks`), then the job, input, Steps, Output, Reads, Writes, Never |
| Skill scripts | `plugins/PACK/skills/SKILL/scripts/` | the skill's own counting scripts and its copies of the shared ones |
| Skill references | `plugins/PACK/skills/SKILL/references/` | `example-record.json` (a filled step record from a run on a fixture; a chain has `example.json`, a filled page), `record-format.md` and `page-format.md`, and the rules or tables the skill reads in its steps |
| Shared files | `shared/` | the single source of `render_page.py`, `page-format.md`, `page-schema.json`, `page-archetypes.json`, `fonts/`, `guard.py`, `chain_status.py`, `record_check.py` with `record-schema.json` and `record-format.md`, `doc_check.py` with `templates/`, `repo-layout.md`, `profile.py` with its default and schema, `run_folder.py`, `gates.py`, `worktree.py`, `tracker.py` with `work-items-schema.json`, `report.py` with `report-templates.json`, `process_check.py` with `process-schema.json`, `mission_from_plan.py`, `boundary.py`, the scripts several skills use, and `cloud/` (one `.md` and `.json` per cloud provider) |
| Sync | `tools/sync_shared.py` | copies each shared file into every skill whose `SKILL.md` names it; `--check` fails when a copy is missing or differs |
| Renderer | `shared/render_page.py` | validates a page JSON and draws it as HTML (`-o`), as a Markdown note (`--md`), as a set of pages with one header (`--site`), or as an index of a folder's pages and runs (`--index`); `--check` validates only, against the schema and the page's archetype |
| Guard | `shared/guard.py` | the hook behind every skill's Never rules, see [crosscutting.md](crosscutting.md) |
| Chain status | `shared/chain_status.py` | for a workflow: each step's newest page in a pages folder, with its date, verdict, findings and open items; with `--run`, each step's record in a run folder |
| Record check | `shared/record_check.py` | checks a step record, a plan or a `run.json` against `shared/record-schema.json`; the planner writes the plan, and every step of the architecture assessment (`codebase-map`, `arch-c4`, `code-audit`, `dependency-audit`, `test-gap`, `data-review`, `cloud-review`, `ai-review`, `security-audit`, `threat-model`), of the model build (the five `ds-` skills) and every skill of the data-engineer pack, the steps of the data incident and the platform month among them, writes its step record, as do `ai-pattern`, `ai-stack`, `ai-architecture`, `data-platform`, `data-model`, `data-map` and the rest of the software-architect and cloud-architect packs |
| Run folder | `shared/run_folder.py` | makes a run folder with `run.json`, checks and adds each step's record, records the person's approval (`approve`), says where the run stands, closes it and lists a repository's runs; the planner and the runner use it |
| Documentation overview | `shared/docs_page.py` | Reads Markdown under `docs/` and draws [the overview](../index.html) with `render_page.py`. The software-engineering Stop hook refreshes an existing generated page and CI checks its bytes ([ADR 0028](../adr/0028-one-generated-overview-page-of-the-docs.md)). |
| Report renderer | `shared/report.py`, `shared/report-templates.json` | renders the report of a run from its records: checks each with `record_check.py`, fills the family's base, the level's sections, each skill's section template and the situational sections, and draws it with `render_page.py` as `report.md` and, at the architecture and epic level, `report.html`, in the profile's report language (English or Serbian); the runner calls it at the end of a run |
| Gates | `shared/gates.py` | runs the repository profile's gate commands, stops with what is missing, and counts consecutive failures in the run folder's `gates.json`; the runner calls it where a plan has gates |
| Process templates | `plugins/workflows/processes/`, `shared/process_check.py`, `shared/process-schema.json` | one TOML file per process (family, level, inputs, the six phases with their steps, gates, approvals, report sections); `process_check.py` checks a template, lists them with the planner's rule, drafts a run's plan and holds a plan to its template |
| Planner | `plugins/workflows/skills/plan/` | `/workflows:plan <task>`: sets the level and picks the template by written rules, writes the plan as the run's first record and waits for the person's yes ([ADR 0015](../adr/0015-the-planner-starts-from-templates.md), [ADR 0020](../adr/0020-levels-by-boundary-and-the-planners-choice.md), [ADR 0024](../adr/0024-how-work-enters-the-process-system.md)) |
| Runner | `plugins/workflows/skills/run/` | carries out an approved plan, each step in its own subagent with the records it reads, with gates and approvals, and ends in a summary and the report ([ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md), [ADR 0023](../adr/0023-each-step-runs-in-its-own-subagent.md)) |
| Workflow script | `plugins/workflows/workflows/run-plan.js` | way 2: the runner's steps as a Claude Code workflow script, `/workflows:run-plan`, one agent per step, a parallel group at once, a stop at each approval point; it never plans or approves ([guides/running-a-process.md](../guides/running-a-process.md)) |
| Mission writer | `shared/mission_from_plan.py` | way 3: an approved plan as a Mission Control mission, `mission.toml` in the run folder, with a criterion per step's record, approval during the run, gate command, verdict gate and the report, a run branch only for a plan with an executor step, and `check`, the command those criteria run; copied into the `run` skill |
| Hand-back check | `plugins/workflows/hooks/handback_check.py` | compares the final message to the last run named in the session and requests missing hand-back lines once. [ADR 0029](../adr/0029-the-hand-back-is-checked-at-stop.md) |
| Prompt nudge | `plugins/workflows/hooks/` | a `UserPromptSubmit` hook that adds one line pointing a request that reads as process work to `/workflows:plan`; never blocks ([ADR 0024](../adr/0024-how-work-enters-the-process-system.md)) |
| Document check | `shared/doc_check.py`, `shared/templates/` | checks an ADR, an item file, a task ticket, a postmortem or a diagram against its template, and prints a template as a skeleton |
| Repository profile | `shared/profile.py`, `shared/profile-default.toml`, `shared/profile-schema.json` | merges a repository's profile from three layers and prints the layer that set each field; the planner records it in `run.json` |
| Run worktree | `shared/worktree.py` | makes, inspects and removes the git worktree and branch of a run; the one shared script that changes git state; the runners make it before the first executor step of a plan, and each executor checks it |
| Tracker writer | `shared/tracker.py`, `shared/work-items-schema.json` | prints the calls an approved work-item plan needs (`plan`), writes them through `gh api` or `az boards` only when the profile's `tracker.write` is `approved` and a person is named (`apply`), keeps each id in a state file beside the plan and in the item file so a rerun continues, and says what is left (`status`); `ticket-split` carries a copy for its checks and never runs `apply` |
| Fixtures | `fixtures/acme-*/`, `fixtures/build_fixture.py` | made-up projects with planted problems, built with their git history into an empty folder |
| Evals | `plugins/PACK/evals/CASE/` | cases for `claude plugin eval`: `case.yaml`, `prompt.md`, `fixture.sh` and `graders/` |
| Skills reference | `tools/skills_reference.py` | writes [reference/skills.md](../reference/skills.md) from the marketplace, the manifests and the `SKILL.md` files; `--check` fails when the file is stale |
| Selection check | `tools/selection_check.py`, `tools/selection_cases.json` | which skill Claude picks when every pack is loaded at once; results go to the pages folder |
| Eval table | `tools/eval_table.py` | sums up the eval results under `plugins/PACK/evals/results/` into one Markdown page |
| Role starters | `roles/` | a CLAUDE.md starter per role, for a project that uses the skills |
| Commands | `Makefile` | one command per verb (`install`, `docs`, `lint`, `typecheck`, `test`, `check`, `format`), the same for people, CI and the gate script's default commands |
| Tests and CI | `tests/`, `.github/workflows/ci.yml` | pytest for the scripts, the renderer, the guard, the fixtures and the skill files; CI runs the make targets (format, lint, the sync check, the skills reference and docs page checks, types, tests) on every push to `main` and every pull request |

The command line of every shared script and tool is in [reference/cli.md](../reference/cli.md).

## How a shared file reaches a skill

`shared/` is the only place a shared file is edited ([ADR 0002](../adr/0002-shared-files-are-copied-into-each-skill.md)).
`tools/sync_shared.py` holds a table of markers: when a skill's `SKILL.md` names a marker (for example
`render_page.py`, `data_profile.py` or `references/cloud/`), the skill gets the files behind it at fixed places
(`scripts/`, `references/`, `assets/fonts/`). Every skill names `guard.py`, and every skill that draws a page
`render_page.py`; the planner writes records and carries no renderer, and the runner carries it only because
`report.py` draws the report with it. The process templates are copied the
same way, from `plugins/workflows/processes/` into the `plan` and `run` skills. The copies are committed, because the installed plugin is the folder as it is in git. `tests/test_skill_files.py`
and CI run the sync with `--check`, so a shared file edited without a sync fails the build.

A cloud provider is one pair of files, `shared/cloud/PROVIDER.md` and `.json`
([ADR 0006](../adr/0006-one-cloud-pack-with-a-pair-of-files-per-provider.md)). Nothing provider-specific goes in a
`SKILL.md` or in the core of a script; a test checks that the cloud skills and the core cloud scripts name no
provider.

## The process system's blocks

Every block the process system needs is built; the executor skills (`fix`, `implement`, `write-tests`, `write-docs`
and `upgrade-deps` in software-engineering, `iac-change` in cloud-architect) live in their role packs
([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)). What is still open is in
[roadmap.md](../roadmap.md).
