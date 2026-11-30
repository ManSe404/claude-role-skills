# Workflows

The home of the process system, and seven process chains over the skills of the other packs. Install it as
`workflows@claude-role-skills`; the skills are called as `/workflows:<skill>`. Installing the pack installs every other
pack.

## The process system

A process is one family of work at one level ([ADR 0011](../../adr/0011-two-axes-family-and-level.md)), defined by a
template; a run of it goes from a plan the person approves to one report.

| Part | What it does | Where |
|---|---|---|
| [plan](../../../plugins/workflows/skills/plan/SKILL.md) | the planner, `/workflows:plan <task>`: sets the level by the boundary the work crosses (research, such as an EDA or a model request on a table, beside the level whose decision it feeds), picks the template by the kind of input (a repository, a diff, a stack trace, an alert, a brief, a work item, a table with a yes/no question or a target, the run records of a failed data load, or a period that closes on a platform) and the level (or proposes two, with reason and cost, and waits), drafts the plan from the template, checks it, adds it to a new run folder, shows it with its cost and waits for the person's yes; it never runs a step | `plugins/workflows/skills/plan/` |
| [run](../../../plugins/workflows/skills/run/SKILL.md) | the runner: carries out an approved plan, each step in its own subagent with the records it reads, the steps of a parallel group at once; adds every record with `run_folder.py add`, runs the gates, waits at approvals, goes back to the planner when a step or a gate is blocked, and ends with a `summary.md` and the report (`report.py`, in the profile's report language); it never plans | `plugins/workflows/skills/run/` |
| Templates | one TOML file per process: name, family, level, status (draft or catalogue), the kinds of input it answers, whether it changes code, the conditions its optional steps depend on, the six phases (assess, decide, plan, do, check, report) with their steps, gates, approvals and report sections | `plugins/workflows/processes/`, checked by `shared/process_check.py` against `shared/process-schema.json` |
| [run-plan](../../../plugins/workflows/workflows/run-plan.js) | way 2: the runner's steps as a Claude Code workflow script, `/workflows:run-plan <run folder>`, for long runs with parallel steps: one agent per step, a parallel group at once, `run_folder.py status` after each group, the gates, a stop at every approval point (run it again after the person's yes; recorded steps are skipped), `report.py` at the end; it never plans or approves | `plugins/workflows/workflows/` |
| Mission | way 3: `mission_from_plan.py write <run folder>` (in the `run` skill) turns the approved plan into a Mission Control mission, `mission.toml` in the run folder, whose criteria (each step's record, each gate command, each verdict gate, the report) Mission Control runs outside the session, so "done" is decided there; for unattended runs | `shared/mission_from_plan.py` |
| Prompt nudge | a `UserPromptSubmit` hook: in a git repository, a request that reads as process work (English or Serbian) gets one line telling Claude to propose `/workflows:plan`; small edits get nothing, and it never blocks ([ADR 0024](../../adr/0024-how-work-enters-the-process-system.md)) | `plugins/workflows/hooks/` |

The first template is `architecture-assessment`, the pilot ([roadmap](../../roadmap.md#phase-2-pilot-architecture-assessment)):
`codebase-map`, then `arch-c4`, then `code-audit` and `dependency-audit` together, then `test-gap`, and `data-review`,
`cloud-review` and `ai-review` when the repository holds SQL or notebooks, infrastructure code or calls to a language
model, and `security-audit` and then `threat-model` when it takes outside input (routes or a server, a queue consumer,
a published port or cloud ingress); the planner checks those conditions on the repository's files and records a step
it drops with the reason. It is read-only, so it has no gates, and its one approval is the plan. Its report has the
assessment base with services, development and security sections, and data, cloud or AI when the repository has
them; the security section names the security review or the threat model when a run did not use it.

The second template is `model-build`, research at the feature level: a table with a yes/no question or a target
(an EDA, "do we need a model for churn") takes `ds-frame`, then `ds-explore`, then `ds-dataset` and `ds-evaluate`
together, then `ds-experiment`. `ds-dataset` runs when the folder holds a training file, `ds-evaluate` when it holds
model predictions, `ds-experiment` when it holds predictions to size a test for or an experiment's result; the
planner checks those files on disk, since data is rarely committed. Its family is assessment, research included
([ADR 0011](../../adr/0011-two-axes-family-and-level.md)): every step measures and none plans children or changes
anything, and the rung, the model and the call it ends in feed the decision of the level that asked
([ADR 0014](../../adr/0014-reports-are-rendered-from-records.md)). It is read-only, without gates; its report is
Markdown only, at the feature level ([ADR 0022](../../adr/0022-one-runner-and-one-report-per-run.md)). All five steps
write records.

The third template is `data-incident`, execution at the task level: the run records of a failed data load take
`pipeline-incident` (the root cause, the workaround and two fixes), then wait at the scope approval, where the person
approves the workaround and the team reruns the load outside the run; then `source-contract` when the repository holds
a data contract or a delivery log, and `data-quality` on the tables the trace held back. A gate on `data-quality`'s
verdict ends the run only when those tables are no longer bad ([ADR 0017](../../adr/0017-gates-approvals-and-evals.md));
a table still unsafe blocks it and goes back to the planner. The level is task because a failed load is fixed by one
pull request in one deployable with no new contract ([ADR 0020](../../adr/0020-levels-by-boundary-and-the-planners-choice.md));
no executor writes that fix yet, so the run changes nothing and its report, Markdown only, says so in Changes. A real
production incident also gets a postmortem of its own, in the documentation family
([ADR 0014](../../adr/0014-reports-are-rendered-from-records.md)).

The fourth template is `platform-month`, an assessment at the architecture level: a month that closes on a data
platform takes `data-quality` and `data-cost` together, then `data-product` for a served table that gained consumers
when the repository holds a query log or the served tables' documents. The level is architecture because the review
reads the whole platform, every table's checks and the whole bill, and its cuts need several owners' yes
([ADR 0011](../../adr/0011-two-axes-family-and-level.md), [ADR 0020](../../adr/0020-levels-by-boundary-and-the-planners-choice.md));
it plans no features, so it is not an epic. It is read-only, without gates, and its report has a page beside the
Markdown. Every step of both writes a record.

How a run goes: `/workflows:plan` makes the run folder (`$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/`) and its plan,
`records/00-plan.json`; the person's yes is recorded with `run_folder.py approve`, which sets the plan done and the run
approved; `run` takes it from there, or the workflow script, or a mission
([guides/running-a-process.md](../../guides/running-a-process.md) says when to use which). A plan still waiting for approval may be replaced by a new one; once approved,
it is fixed, and a step record is refused while the plan waits.

What waits: every step of the four templates writes a record and adds it to the run (`model-build`'s five, the data
engineer's `pipeline-incident`, `source-contract`, `data-quality`, `data-cost` and `data-product`, and the pilot's
`codebase-map`, `arch-c4`, `code-audit`, `dependency-audit`, `test-gap`, the three conditional reviews,
`data-review`, `cloud-review`, `ai-review`, and `security-audit` and `threat-model`); a step
whose skill writes a page instead is stopped with "needs a record" and listed in `summary.md`, and the report
`report.py` renders at the end holds the plan and the steps that wrote records; a step cannot yet be inserted into a
running plan, so the planner proposes a new run instead; and
until three processes are in the catalogue, a process is started by name
([ADR 0015](../../adr/0015-the-planner-starts-from-templates.md)).

## The chains

Each chain is a skill that runs fixed steps, each step reading the previous step's page, and ends in one page that
says what was found and whether the chain is done.

| Workflow | Use it when | It runs, in order |
|---|---|---|
| [take-over](../../../plugins/workflows/skills/take-over/SKILL.md) | a repository arrives that the team must own | codebase-map, code-audit, dependency-audit, test-gap, docs-draft |
| [ship-change](../../../plugins/workflows/skills/ship-change/SKILL.md) | a branch is ready to be checked, fixed and documented | impact, change-review, bug-hunt when a test fails, docs-draft |
| [incident-run](../../../plugins/workflows/skills/incident-run/SKILL.md) | an alert fires and the team wants triage, cause, fix and write-up | incident-triage, bug-hunt, change-review, postmortem |
| [data-incident](../../../plugins/workflows/skills/data-incident/SKILL.md) | a scheduled load failed; its template now exists | pipeline-incident, source-contract when the source changed, data-quality after the rerun, each on records |
| [new-solution](../../../plugins/workflows/skills/new-solution/SKILL.md) | a brief spans several areas and must end in one reviewed solution | solution-brief, the specialists it names, solution-blueprint, the reviews |
| [platform-month](../../../plugins/workflows/skills/platform-month/SKILL.md) | a month closes on a data platform; its template now exists | data-quality, data-cost, data-product, each on records |
| [model-build](../../../plugins/workflows/skills/model-build/SKILL.md) | someone asks for a prediction; its template now exists | ds-frame, ds-explore, ds-dataset, ds-evaluate, ds-experiment, each on records |

A workflow is a recipe, not a new kind of skill: each step is one of the skills above, run with the Skill tool, and
the next step reads the previous step's page JSON, never its prose. `chain_status.py` says which steps already have
a page from today, so a chain resumes where it stopped (with `--run` it reads a run folder's step records instead,
for the processes to come). A step whose skill writes records, `codebase-map`, `code-audit`, `dependency-audit` and
`test-gap` in `take-over`, `ai-pattern`, `ai-stack`, `ai-architecture`, `data-platform`, `data-model`, `arch-c4`,
`data-review`, `cloud-review` and `ai-review` in `new-solution`, and every step of `model-build`, `data-incident` and
`platform-month`, has no page:
`chain_status.py` takes the newest record of that skill from the pages folder's runs in its place (the newer of the
two when an old page is still there), and the chain reads that record, its open items from the record's own `open`.
`solution-blueprint` joins those records as it joins pages: `join_facts.py` reads the step records in the pages
folder's runs, their `facts` with the record's decisions and open items. The chain ends
in one page and note: each step's
verdict, what was found, what is still open, and whether the chain is done by the rule written in the skill.
Installing the pack installs every other pack. The plan behind it, with two other ways to run the same chains, is the
[workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md) (kept at
commit `b1f3804`); those two ways now carry out the process system's plans (the workflow script and the mission
above), not the chains.

## Where this is going

Each chain becomes a template as its process is rebuilt, and stays a skill until then
([ADR 0022](../../adr/0022-one-runner-and-one-report-per-run.md)); `take-over` gives way to the architecture
assessment once its eval passes, and the `model-build`, `data-incident` and `platform-month` chains give way to their
templates, which exist, once each template's eval passes. The steps move from pages to records, and the report renderer draws one report per
run. See the [roadmap](../../roadmap.md#phases) and the [glossary](../glossary.md).

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#workflows).
- How to carry out a plan in each of the three ways: [guides/running-a-process.md](../../guides/running-a-process.md).
- The [workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md), with
  the two other ways to run the same chains.
