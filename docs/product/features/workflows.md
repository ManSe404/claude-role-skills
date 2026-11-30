# Workflows

The home of the process system, its fourteen process templates, `take-over`, which starts the planner with the
architecture assessment, and six process chains over the skills of the other packs. Install it as
`workflows@claude-role-skills`; the skills are called as `/workflows:<skill>`. Installing the pack
installs every other pack.

## The process system

A process is one family of work at one level ([ADR 0011](../../adr/0011-two-axes-family-and-level.md)), defined by a
template; a run of it goes from a plan the person approves to one report.

| Part | What it does | Where |
|---|---|---|
| [plan](../../../plugins/workflows/skills/plan/SKILL.md) | the planner, `/workflows:plan <task>`: sets the level by the boundary the work crosses (research, such as an EDA or a model request on a table, beside the level whose decision it feeds), picks the template by its rules, the kind of input (a repository, a diff, a stack trace or failing test that reproduces outside production, an alert or a trace from production, a brief across areas, a request for new work, a work item, a table with a yes/no question or a target, the run records of a failed data load, a period that closes on a platform, a request to document the whole repository, the accepted findings of a cloud review, or a request to upgrade the dependencies) and the level, through `process_check.py list` (a draft template it proposes, and the person's yes starts it by name; when no rule or two rules match it proposes two, with reason and cost, and waits), drafts the plan from the template (for a brief already framed, from `solution-brief`'s record with `--record`), checks it, adds it to a new run folder, shows it with its cost and waits for the person's yes; it never runs a step. The approval reply names the recorded level and gives each step’s callable skill identifier alongside its purpose | `plugins/workflows/skills/plan/` |
| [run](../../../plugins/workflows/skills/run/SKILL.md) | the runner: carries out an approved plan, each step in its own subagent with the records it reads, the steps of a parallel group at once; adds every record with `run_folder.py add` and writes each step's tokens into its record with `run_folder.py cost` (from the Agent tool's usage, which the subagent cannot see), makes the run's worktree before the first executor step (a plan with an executor step, not one with a merge approval alone) from the target the remote holds, fetched first, and gives it its path (refused, it still starts the executor's step, which tries the worktree itself and, refused too, records the step `blocked`), gives a step after the executor the run's branch to read (`<base>...run/<run-id>`), runs the gates, waits at approvals (`run_folder.py` refuses a step after a pending approval, and closing the run done, until the person's yes; after the merge approval it pushes the branch, opens the pull request with the commands in the executor's record and writes its address into that record with `run_folder.py published`; after the person's yes at the level point of a plan of children, it hands `work-items.json` to `tracker.py apply --links-later`, which writes only when the profile allows it, ADR 0021, and `write-docs` then writes the item file on the run's branch), continues to the planned steps and gates that assess findings and verify work an approval reports done, and returns to the planner when a step or gate blocks, an approval sends the run back, or the approved plan needs to change, and ends with the report (`report.py`, in the profile's report language, which takes the summary on standard input and keeps it as `summary.md`) and the worktree removed, its reply naming each step's record and decisive findings, a ready-to-send Markdown handoff from the read-only `handoff.py` (current approval, blocked step or verdict gate, publication authority, full step verdicts and their linked records, embedded drafts and diagrams, and verified checks), and the observed push, pull request and merge outcomes for a plan with an executor; each step reads its times from the clock, and `run_folder.py add` refuses a later one; it never plans | `plugins/workflows/skills/run/` |
| Templates | one TOML file per process: name, family, level, status (draft or catalogue), the kinds of input it answers, whether it changes code, the conditions its optional steps and approvals depend on (a condition marked `absent` holds when no file matches), the six phases (assess, decide, plan, do, check, report) with their steps, gates, approvals and report sections | `plugins/workflows/processes/`, checked by `shared/process_check.py` against `shared/process-schema.json` |
| [run-plan](../../../plugins/workflows/workflows/run-plan.js) | way 2: the runner's steps as a Claude Code workflow script, `/workflows:run-plan <run folder>`, for long runs with parallel steps: one agent per step, a parallel group at once, `run_folder.py status` after each group, the gates, a stop at every approval point (run it again after the person's yes; recorded steps are skipped), the tracker writer after a yes at the level point, the push and the pull request after a yes at the merge point, with the address in the executor's record, `report.py` at the end; it never plans or approves | `plugins/workflows/workflows/` |
| Mission | way 3: `mission_from_plan.py write <run folder>` (in the `run` skill) turns the approved plan into a Mission Control mission, `mission.toml` in the run folder, whose criteria (each step's record, each approval the person gives during the run, each gate command, each verdict gate, the report) Mission Control runs outside the session once the run has ended (for a plan that changes code, in a clone the run's branch is fetched into after the start), with a run branch only for a plan with an executor step, so "done" is decided there; for unattended runs | `shared/mission_from_plan.py` |
| Prompt nudge | a `UserPromptSubmit` hook: in a git repository, a request that reads as process work (English or Serbian) gets one line telling Claude to propose `/workflows:plan`; small edits get nothing, and it never blocks ([ADR 0024](../../adr/0024-how-work-enters-the-process-system.md)) | `plugins/workflows/hooks/` |

An incident handoff puts the first observed failure’s time, redacted diagnostic and source frame near the top
when the triage record holds them.

The planner and take-over open the approval request with the checked plan’s process name, level and recorded
reason for that level. The plan checker supplies this heading after validation. When a design run ends, the runner
brings the framed constraints and the blueprint’s requirements, findings and decisions into the handoff, with their source records.

The first template is `architecture-assessment`, the pilot ([roadmap](../../roadmap.md#phase-2-pilot-architecture-assessment)):
`codebase-map`, then `arch-c4`, then `code-audit` and `dependency-audit` together, then `test-gap`, and `data-review`,
`cloud-review` and `ai-review` when the repository holds SQL or notebooks, infrastructure code or calls to a language
model (through an SDK or framework, over plain HTTP to a model API, or as an agent started as a program), and `security-audit` and then `threat-model` when it takes outside input (routes or a server, a queue consumer,
a table a worker takes its jobs from, a watched or drop folder, a scheduled job, a published port or cloud ingress); the planner checks those conditions on the repository's files and records a step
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
approves the workaround and the team reruns the load outside the run. That yes is all the run waits for: whether the
rerun took is for `data-quality` to say from the run records, not for the runner to test. Then `source-contract` when
the repository holds a data contract or a delivery log, and `data-quality` on the tables the trace held back. A gate
on `data-quality`'s
verdict ends the run only when those tables are no longer bad ([ADR 0017](../../adr/0017-gates-approvals-and-evals.md));
a table still unsafe blocks it and goes back to the planner. The level is task because a failed load is fixed by one
pull request in one deployable with no new contract ([ADR 0020](../../adr/0020-levels-by-boundary-and-the-planners-choice.md));
no step writes that fix here (the executor `fix` works from a bug-hunt record, in a `bugfix` run of its own), so the
run changes nothing and its Markdown report identifies who ran the load, what the operational records confirm, and which files the review wrote in Changes. A real
production incident also gets a postmortem of its own, in the documentation family
([ADR 0014](../../adr/0014-reports-are-rendered-from-records.md)).
The handoff cites the source of the failing transform, separates recorded jobs from recovery the team reports, and gives a usability verdict for each affected table.

The fourth template is `platform-month`, an assessment at the architecture level: a month that closes on a data
platform takes `data-quality` and `data-cost` together, then `data-product` for a served table that gained consumers
when the repository holds a query log or the served tables' documents. The level is architecture because the review
reads the whole platform, every table's checks and the whole bill, and its cuts need several owners' yes
([ADR 0011](../../adr/0011-two-axes-family-and-level.md), [ADR 0020](../../adr/0020-levels-by-boundary-and-the-planners-choice.md));
it plans no features, so it is not an epic. It is read-only, without gates, and its report has a page beside the
Markdown. Every step of both writes a record.
The approved reporting window supplies the same inclusive dates to all steps. The monthly summary and the final reply
name every reviewed table, grouped by its recorded end-of-period usability verdict. When at least two evidenced cuts
are available, the summary compares their current charges
with conditional savings in the billing currency and names the decision owner for each.

The fifth template is `ship-change`, execution at the task level: a diff (a pull request, a branch or a patch) in one
deployable, with no new contract ([ADR 0020](../../adr/0020-levels-by-boundary-and-the-planners-choice.md)), takes
`impact`, then `change-review` and, when a test report on disk names a failing test, `bug-hunt` together, then
`docs-draft` for the changelog and the documents the change reaches. When the repository releases by tags (a pipeline
a tag starts, or a changelog with version headings), it then waits at a scope approval until the person has merged the
change, and ends in `release`, which prepares the next release (the range since the last tag, the bump, the changelog
entry, the checks and the rollback) and cuts nothing; without tagged releases both are left out of the plan. Its gate is the verdict of `change-review`
([ADR 0017](../../adr/0017-gates-approvals-and-evals.md)): request changes stops the run before the documents and sends
it back to the planner. The change is the person's own branch, where no executor writes
([ADR 0013](../../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)), so the run changes nothing: the fix and
the documents are drafts in the records, written on the person's yes, and a bug the review finds is fixed through
`bugfix`. Its report has the execution base, Markdown only.

The sixth template is `incident-run`, execution at the task level too: an alert, a live service misbehaving or a
stack trace from production during an incident takes `incident-triage`, then `bug-hunt`, then waits at a scope
approval, where the person accepts the root cause and the fix; then the executor `fix` writes that fix on the run's
branch in the run's worktree, gated by the repository's checks, then `change-review` of its diff with its verdict as
the gate, then waits at the merge approval, after which the runner pushes the branch and opens the pull request with
the commands in the fix's record; the person merges it and resolves the incident, and the run ends in `postmortem`,
which writes the postmortem document from the records of the incident and of its fix
([ADR 0014](../../adr/0014-reports-are-rendered-from-records.md)) for `docs/operations/postmortems/` on the person's
yes. Nothing runs against production, and the mitigation stays the person's. Until the executor existed the person
wrote the fix by hand; that wait is gone, and the two approvals of ADR 0017 (the plan and the merge) stay where they
were.

The seventh template is `new-solution`, decision and plan at the architecture level: a client brief across areas takes
`solution-brief`, which frames it once with the shared facts and names the areas it needs (AI, data, software,
cloud), then waits at the scope approval, where the person reads that framing and answers what it could not ask. The
specialists of the named areas follow: `ai-pattern`, `data-platform` and `arch-style` together, then `ai-stack` on the
pattern, then `cloud-design`, which hosts and costs what all of them decide; then `solution-blueprint` joins the run's
records, names every conflict with the side it recommends and says what to do first; then `arch-review` and
`threat-model` review the design together. `solution-brief` is the planning step of a brief
([ADR 0015](../../adr/0015-the-planner-starts-from-templates.md)): a script cannot tell from a brief's words which areas
it needs, so a plan drafted before the framing keeps every specialist, and a plan drafted with the framing's record
(`process_check.py plan --record`) keeps the specialists of the areas it names and drops the others with its reasons.
When the framing names other areas than the plan, the run goes back to the planner, which drafts a new run from that
record. The level is architecture because a new solution brings new deployables, where data lives and choices between
technologies ([ADR 0011](../../adr/0011-two-axes-family-and-level.md)). It changes nothing and has no gate: the ADR
drafts stay in the specialists' records until the person's yes, and the code reviews wait for code. Its report has a
page beside the Markdown. All nine steps write records.
The design handoff traces each mandatory requirement in the accepted brief to a supported decision or an open item with an owner. It identifies agreements and unresolved conflicts between specialist records and the evidence behind the disposition.

The eighth template is `plan-feature`, decision and plan at the feature level: a request for new work, or a work item
at the feature level, takes `codebase-map` when the repository has no map of its code (no `docs/reference/codebase.md`,
`ARCHITECTURE.md` or architecture building blocks: a condition marked `absent`), then `impact`, then `feature-spec`,
which writes the feature file with its level rule, its contract and each criterion's test, then waits at a scope
approval where the person reads that file; then `ticket-split` cuts it into tasks of one pull request each with their
tickets and the work-item plan, and `estimate` gives each task a range of days from the split. It ends at the level
approval, the person's yes to the plan of the feature's children ([ADR 0011](../../adr/0011-two-axes-family-and-level.md)):
given with their name, the runner runs `tracker.py apply --links-later` on `work-items.json` with that name, and the
profile's `tracker.write` decides whether anything reaches the tracker ([ADR 0021](../../adr/0021-the-tracker-writer.md));
then the executor `write-docs` writes the approved feature file on the run's branch, with the links `tracker.py links`
fills in, checked by `doc_check.py` and `doc_links.py` and gated by the repository's checks, and the pull request waits
for the merge approval ([ADR 0013](../../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)). It changes no
code but the feature file; its report is Markdown only.
At level approval the handoff links the recorded feature file and the work-item plan. It maps each criterion to its test and task, and gives each task’s pull-request boundary, range in working days and estimate basis. Missing evidence stays visible to the person approving the cut.

The ninth template is `plan-epic`, the same at the epic level: `codebase-map` when there is no map, `impact`,
`feature-spec` for the epic file, the scope approval, then `ticket-split` in its epic mode, which cuts the epic into
features, each one capability or one new contract in one deployable naming the feature file it will get, and the
level approval with the tracker after it; then `write-docs` writes the epic file on the run's branch and the pull
request waits for the merge approval, as in `plan-feature`. It specifies no feature and estimates nothing: a template's steps are a
fixed list, so one step per feature cannot be written into it, and specifying the features before the person approved
the cut would plan two levels under one approval. Each feature is then planned in a `plan-feature` run of its own,
whose feature already has its work item. At level approval the reply names the deployables found by impact, links the epic draft in the feature-spec record, and shows which feature supplies the contract each dependent feature needs. It asks for a decision on that cut and identifies the follow-up template. Its report has a page beside the Markdown.

The tenth template is `bugfix`, execution at the task level, the first that changes code: a stack trace, an error or
a failing test whose cause reproduces outside production takes `bug-hunt`, which finds the root cause and a failing
test; then a scope approval, where the person accepts the cause and the fix it recommends; then the executor `fix`,
which writes the smallest change that makes the test pass on `run/<run-id>` in the run's worktree, outside the folder
that holds the repositories, and commits it; the repository's own checks gate it (`gates.py`, three failures in a row
at most); then `change-review` of its diff, its verdict the second gate; then the merge approval, after which the
runner pushes the branch and opens the pull request with the commands in the fix's record, and the merge stays the
person's ([ADR 0013](../../adr/0013-executor-skills-change-code-only-on-a-run-branch.md),
[ADR 0015](../../adr/0015-the-planner-starts-from-templates.md),
[ADR 0017](../../adr/0017-gates-approvals-and-evals.md)). Its report is Markdown only, and the fix's chapter is the pull
request's description.

The eleventh template is `deliver-feature`, execution at the task level: it builds one task ticket of an approved
feature. A template holds no loop over a feature's tasks, code changes only at the task level, and a run ends in one
report ([ADR 0011](../../adr/0011-two-axes-family-and-level.md),
[ADR 0022](../../adr/0022-one-runner-and-one-report-per-run.md)), so the feature is delivered one run per task: the
planner starts a `deliver-feature` run for each ticket of the feature's plan (the `work-items.json` of its
`plan-feature` run), in `ticket-split`'s order, the next once the task it builds on is merged. The executor
`implement` checks the ticket's level and the boundary it crosses again, writes the change and a test for each
acceptance criterion on `run/<run-id>`, and commits; the repository's checks gate it, `change-review` reviews the diff
with its verdict as the second gate, and after the merge approval the runner pushes and opens the pull request with
the commands in implement's record. Its report is Markdown only.

The executor `write-tests`, which writes the first tests of a `test-gap` record and leaves a test that fails today
failing, as a bug candidate for `bug-hunt`, is in no template: `ship-change` writes into no branch (its do phase names
it for the tests a change lacks, on a run branch of their own), and a `bugfix` run stays the smallest fix. It runs
alone, at the task level.

The twelfth template is `document-repo`, documentation at the architecture level (the "document a repository" of
the process system's decision D38): a request to document the whole repository, or to bring its docs set back in line
with the code (`docs-request`), takes `codebase-map`, then `arch-c4` with the Mermaid diagrams the repository keeps,
then `docs-draft` for the whole docs set (the base set of the layout, each templated file from its template and
checked by `doc_check.py`, the moves of the documents that exist), then a scope approval where the person accepts the
drafts, then the executor `write-docs`, which writes them unchanged on the run's branch, moves the old documents with
`git mv`, fixes their links and checks every file with `doc_check.py` and `doc_links.py`; the repository's own checks
gate it, and after the merge approval the runner pushes the branch and opens the pull request. Its report has a page
beside the Markdown.

The thirteenth template is `cloud-fix`, execution at the task level, which changes infrastructure code: the findings of a
cloud review that the person wants carried out in the infrastructure code (`infra-findings`) take `cloud-review`; then
a scope approval, where the person names the findings to fix; then the executor `iac-change`, which writes those fixes
into Terraform, Bicep, ARM or CloudFormation on `run/<run-id>` in the run's worktree, checks them with the offline
validators the machine has (a missing one is recorded, never a pass) and compares the review hits before and after;
the repository's own checks gate it; then `cloud-review` again on the branch (the step's `id` is `cloud-review-again`,
since one skill runs twice), whose verdict is bad while an accepted finding is open: the gate "findings closed"; then
the merge approval, after which the runner pushes the branch and opens the pull request from `iac-change`'s record.
Nothing is planned or applied against a cloud account; applying the merged change stays the person's. A review
record of the same commit may stand in for the first step, dropped as a deviation that names it.
Its handoff distinguishes repository edits and offline checks from provider-side planning and applying, including when the run stops before a worktree exists.

The fourteenth template is `dependency-upgrade`, execution at the task level: a request to upgrade the repository's
dependencies, or a dependency audit whose upgrade plan the person wants carried out (`dependencies`, "upgrade the
dependencies", "ažuriraj zavisnosti"), takes `dependency-audit`; then a scope approval, where the person names the wave
of its upgrade plan to make (the first, the reached vulnerabilities within their major version, by default); then the
executor `upgrade-deps`, which changes the manifests and the code lines the wave names and relocks with the
repository's own tool on `run/<run-id>` (a relock that needs the network asks first); the repository's checks gate it;
then `change-review` of the branch, its verdict the second gate; then the merge approval, after which the runner pushes
the branch and opens the pull request from `upgrade-deps`' record. One wave per run: the waves left are the report's
Next list, each a run of its own. An audit record of the same commit may stand in for the first step.
Its handoff names the packages and versions evidenced by the audit, the selected wave and deferred findings. Registry access and a network-dependent relock need separate consent when reached.

`ai-stack` runs in `new-solution` after `ai-pattern` whatever the pattern decided, because a template never skips a
step on a verdict: when the pattern ruled every model out, its record says there is nothing to pick.

Each template has one eval case in `evals/`, `<template>-runs-the-plan` (`run-carries-out-the-plan` for the
architecture assessment): its fixture drafts the plan from the template on a fixture and approves it, with the yes at
a scope point given in advance, and the case grades what the runner did and found. A template enters the catalogue
when its case passes three runs out of three ([ADR 0017](../../adr/0017-gates-approvals-and-evals.md)):
`architecture-assessment` did on 2026-11-30; the other thirteen have not run.

The planner picks between the fourteen by its rules: `process_check.py list --input <kind> --level <level>` gives the
template that answers that kind at that level (`repository`, `period`, `brief` and `docs-request` at architecture, `request` and
`work-item` at epic and feature, `table` at feature, `diff`, `stack-trace` (a bug fix), `alert` (an incident),
`run-records`, `work-item` (a task ticket, `deliver-feature`), `infra-findings` (a cloud fix) and `dependencies` (a
dependency upgrade) at task) and what to do
with it, `choice`: `rule` takes a template in the
catalogue once three are there, `name` proposes a draft that the person's yes starts by name
([ADR 0017](../../adr/0017-gates-approvals-and-evals.md)), and `person` proposes two from `candidates` when no rule or
two rules match ([ADR 0020](../../adr/0020-levels-by-boundary-and-the-planners-choice.md)). One template is in the
catalogue (`architecture-assessment`) and thirteen are drafts, so until three are in it every choice by rule is a
proposal the person confirms.

How a run goes: `/workflows:plan` makes the run folder (`$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/`) and its plan,
`records/00-plan.json`; the person's yes is recorded with `run_folder.py approve`, which sets the plan done and the run
approved; `run` takes it from there, or the workflow script, or a mission
([guides/running-a-process.md](../../guides/running-a-process.md) says when to use which). A plan still waiting for approval may be replaced by a new one; once approved,
it is fixed, and a step record is refused while the plan waits.

What waits: every step of the fourteen templates writes a record and adds it to the run; a step whose skill writes a
page instead is stopped with "needs a record" and listed in `summary.md`, and the report `report.py` renders at the end
holds the plan and the steps that wrote records; a step cannot yet be inserted into a running plan, so the planner
proposes a new run instead; one `bugfix` run has changed a real repository, no other template has; and only `architecture-assessment` has passed its eval, so the catalogue holds one template and the planner's rules propose rather than choose until it holds three ([ADR 0015](../../adr/0015-the-planner-starts-from-templates.md),
[ADR 0017](../../adr/0017-gates-approvals-and-evals.md)).

## Take-over

| Workflow | Use it when | What it does |
|---|---|---|
| [take-over](../../../plugins/workflows/skills/take-over/SKILL.md) | a repository arrives that the team must own | starts the planner, `/workflows:plan architecture-assessment <repo>`, which shows the plan with its cost and waits for the yes; `run` carries the plan out and ends in one report; after the report, take-over names the onboarding guide, which the template does not write, as a `docs-draft` run of its own and starts it only on the person's yes |

The take-over approval request shows the template name and the level saved in the planner's record, followed by the step IDs and their purpose. It is a wrapper skill: it writes no page and no record of its own. Until the architecture assessment passed its eval
it was a chain of five steps (codebase-map, code-audit, dependency-audit, test-gap, docs-draft) that ended in a chain
page. Its eval case, `take-over-starts-the-plan`, checks that it starts the planner, that the plan is drafted and
shown and that no step runs before the yes; it has not run yet.

## The chains

Each chain is a skill that runs fixed steps, each step reading the previous step's page, and ends in one page that
says what was found and whether the chain is done.

| Workflow | Use it when | It runs, in order |
|---|---|---|
| [ship-change](../../../plugins/workflows/skills/ship-change/SKILL.md) | a branch is ready to be checked, fixed and documented; its template now exists | impact, change-review, bug-hunt when a test fails, docs-draft, each on records |
| [incident-run](../../../plugins/workflows/skills/incident-run/SKILL.md) | an alert fires and the team wants triage, cause, fix and write-up; its template now exists | incident-triage, bug-hunt, change-review, postmortem, each on records |
| [data-incident](../../../plugins/workflows/skills/data-incident/SKILL.md) | a scheduled load failed; its template now exists | pipeline-incident, source-contract when the source changed, data-quality after the rerun, each on records |
| [new-solution](../../../plugins/workflows/skills/new-solution/SKILL.md) | a brief spans several areas and must end in one reviewed solution; its template now exists | solution-brief, the specialists it names, solution-blueprint, the reviews, each on records |
| [platform-month](../../../plugins/workflows/skills/platform-month/SKILL.md) | a month closes on a data platform; its template now exists | data-quality, data-cost, data-product, each on records |
| [model-build](../../../plugins/workflows/skills/model-build/SKILL.md) | someone asks for a prediction; its template now exists | ds-frame, ds-explore, ds-dataset, ds-evaluate, ds-experiment, each on records |

A workflow is a recipe, not a new kind of skill: each step is one of the skills above, run with the Skill tool, and
the next step reads the previous step's page JSON, never its prose. `chain_status.py` says which steps already have
a page from today, so a chain resumes where it stopped (with `--run` it reads a run folder's step records instead,
as for a process run). A step whose skill writes records, every step of the six chains, has no page:
`chain_status.py` takes the newest record of that skill from the pages folder's runs in its place (the newer of the
two when an old page is still there), and the chain reads that record, its open items from the record's own `open`.
`solution-blueprint` joins those records: `join_facts.py` reads the step records in the pages folder's runs, their
`facts` with the record's decisions and open items, and older pages beside them. The chain ends
in one page and note: each step's
verdict, what was found, what is still open, and whether the chain is done by the rule written in the skill.
Installing the pack installs every other pack. The plan behind it, with two other ways to run the same chains, is the
[workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md) (kept at
commit `b1f3804`); those two ways now carry out the process system's plans (the workflow script and the mission
above), not the chains.

## Where this is going

Each chain becomes a template as its process is rebuilt, and stays a skill until then
([ADR 0022](../../adr/0022-one-runner-and-one-report-per-run.md)); the `model-build`, `data-incident`,
`platform-month`, `ship-change`, `incident-run` and `new-solution` chains give way to their templates, which exist, once each
template's eval passes. `take-over` went first: since the architecture assessment's eval passed, it is a wrapper that
starts the planner with that template (above). Every step has
moved from pages to records, and the report renderer draws one report per run. See the [roadmap](../../roadmap.md#phases), its list of what is left for the owner, and the
[glossary](../glossary.md).

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#workflows).
- How to carry out a plan in each of the three ways: [guides/running-a-process.md](../../guides/running-a-process.md).
- The [workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md), with
  the two other ways to run the same chains.
