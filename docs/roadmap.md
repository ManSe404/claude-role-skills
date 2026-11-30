# Roadmap

What is built, what comes next in priority order, and what is still open. The decisions that shape the code are in
[adr/](adr/), and the words used here (family, level, process, step, record, run, gate) are in the
[glossary](product/glossary.md). The code, [reference/skills.md](reference/skills.md) and the
[feature catalogue](product/features/README.md) are the current truth.

Plans for the work ahead live in the repository, one file per epic or feature in `product/features/<item>.md`,
written from the plan template ([ADR 0016](adr/0016-where-processes-run-and-where-work-items-live.md)). This page
holds one line per item and links to its file, so several people can plan at once without editing the same lines.
Each pack also had a plan written before it was built. Those plans have left the repository and stay readable at
commit `b1f3804`, linked below.

## Goal

A system of processes. A process (a workflow) is one family of work on one level
([ADR 0011](adr/0011-two-axes-family-and-level.md)):

- the families are assessment (with research), decision and plan, execution, and documentation;
- the levels are architecture, epic, feature and task, with research beside each of them.

Every level runs the same skeleton: assess, decide, plan the children, and wait for the person's approval. Code
changes only at the task level. A planner composes each run from the catalogue of process templates and skills
([ADR 0015](adr/0015-the-planner-starts-from-templates.md)). The skills of the role packs are the steps: each writes
one record in a fixed schema and no page ([ADR 0010](adr/0010-processes-compose-skills-skills-write-records.md),
[ADR 0012](adr/0012-step-records-in-a-run-folder.md)). The process ends in one report rendered from the records by a
template ([ADR 0014](adr/0014-reports-are-rendered-from-records.md)). Executor skills change code only on a run branch
in a worktree ([ADR 0013](adr/0013-executor-skills-change-code-only-on-a-run-branch.md)). Gates, the person's
approvals and an eval decide when a process may enter the catalogue
([ADR 0017](adr/0017-gates-approvals-and-evals.md)). The model is drawn in
[diagrams/flow-process-run.md](diagrams/flow-process-run.md).

The role packs stay as they are. They are the catalogue of steps, and one role gives steps to several families.

## Packs

| Pack | Status | Plan |
|---|---|---|
| [software-engineering](product/features/software-engineering.md) | built: the first round, phase 1 of the second round (change-review, docs-draft, incident-triage, postmortem, the security and performance rules of code-audit), security-audit and threat-model, and the planning skills feature-spec, ticket-split, estimate and release (phase 5, item 1), and the executors fix, implement, write-tests, write-docs and upgrade-deps (phase 5, item 2); every skill writes a step record (phase 2, item 1); phases 2 and 3 of the second round are plans | [engineering-pack-v2.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md), [code-audit.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/code-audit.md) |
| [ai-architect](product/features/ai-architect.md) | built | [ai-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/ai-architect.md) |
| [ai-engineering](product/features/ai-engineering.md) | built (phase 5, item 3); every skill writes a step record | named in [ai-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/ai-architect.md), not planned in detail |
| [data-architect](product/features/data-architect.md) | built | [data-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-architect.md) |
| [software-architect](product/features/software-architect.md) | built; every skill writes a step record (phase 2, item 1) | [software-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/software-architect.md) |
| [cloud-architect](product/features/cloud-architect.md) | built for Azure, AWS and Google Cloud; every skill writes a step record (phase 2, item 1); the executor iac-change (phase 5, item 2) | [cloud-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/cloud-architect.md) |
| [solutions-architect](product/features/solutions-architect.md) | built; every skill writes a step record (phase 2, item 1) | [solutions-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/solutions-architect.md) |
| [data-engineer](product/features/data-engineer.md) | built; every skill writes a step record (phase 2, item 1) | [data-engineer.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-engineer.md) |
| [data-analyst](product/features/data-analyst.md) | built | [data-analyst.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-analyst.md) |
| [data-scientist](product/features/data-scientist.md) | built; every skill writes a step record (phase 2, item 1) | [data-scientist.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-scientist.md) |
| [workflows](product/features/workflows.md) | built as one workflow skill per process (the first of three ways in its plan); the hand-over of open items is done (phase 2, item 2); the other two ways now carry out the process system's plans (phase 3, item 1, partial); the home of the process system, whose planner, runner and thirteen templates, `architecture-assessment`, `model-build`, `data-incident`, `platform-month`, `ship-change`, `incident-run`, `new-solution`, `plan-feature`, `plan-epic`, `bugfix`, `deliver-feature`, `document-repo` and `cloud-fix`, are partly built (phase 2, item 0; phases 4 and 5), the planner picking between them by its rules | [workflows.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md) |

The order of the architect packs, and the decisions taken early because they are expensive to change later, are in
[architect-packs.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/architect-packs.md) and
in [adr/](adr/).

## Phases

### Phase 0: decisions and documents

Done with the pull request that added ADRs 0010 to 0017: the vision, the glossary, those ADRs, the process model
diagram, this roadmap and the planned rows of the catalogue. The per-pack plans left `docs/roadmap/`.

### Phase 1: foundations

0. **Templates of the repository standard.** Done: `shared/templates/` and `shared/doc_check.py`, followed by
   `docs-draft`, `postmortem` and the five skills that draft an ADR (`ai-pattern`, `data-platform`, `cloud-design`,
   `arch-style`, `arch-evolve`); headings in English and Serbian. What was planned: Templates in `shared/templates/` for the item file
   (Problem, Approach, Acceptance criteria, Plan, Decisions, Status, Open), the task ticket, the postmortem (the nine
   sections in [ADR 0014](adr/0014-reports-are-rendered-from-records.md)), the ADR, and the Mermaid diagram skeletons
   (the conventions in [ADR 0016](adr/0016-where-processes-run-and-where-work-items-live.md)). `docs-draft` and
   `postmortem` follow them at once: the `references/repo-layout.md` of `docs-draft` still says "only what applies"
   instead of the same base set, and lacks the model card and dataset documents, `operations/postmortems/`, the
   Mermaid conventions, the work items and the wiki rule; `postmortem` has other sections and writes no file in
   `docs/operations/postmortems/`. `arch-c4` gets Mermaid output when it moves to records in the pilot. Touches
   `shared/templates/`, both skills, the sync, `tests/` and patch versions of the pack.
1. **Step record schema and validator.** Done: `shared/record-schema.json` holds the step record, the plan and
   `run.json` (a section's stats and blocks are the page's, by reference), `shared/record_check.py` checks them and
   `shared/record-format.md` describes them; an example run folder is in `tests/data/runs/`. Every file names its
   schema version, `record/1`, and a record's `work.rolled_back` says a change was taken back
   ([ADR 0026](adr/0026-record-schema-version-and-rollback.md)). The planner writes the plan record;
   `codebase-map`, `arch-c4`, `code-audit`, `dependency-audit`, `test-gap`, `data-review`, `cloud-review` and
   `ai-review` write theirs since phase 2, item 1, and so do every other skill but the seven workflow chains,
   `solution-brief` and `solution-blueprint`
   ([ADR 0012](adr/0012-step-records-in-a-run-folder.md)).
2. **Run id and run folder.** Done: `shared/run_folder.py` makes a run folder (`new`), checks and adds each record
   (`add`), says where a run stands (`status`), closes it (`close`) and lists a repository's runs (`list`);
   `chain_status.py --run` reads a run folder's records instead of pages
   ([ADR 0012](adr/0012-step-records-in-a-run-folder.md), [ADR 0019](adr/0019-run-folder-and-worktree-layout.md)).
   The planner and the runner use it; phase 2 item 0 added `approve` (the person's yes in the plan) and a plan that
   replaces one still waiting for approval.
3. **Report renderer.** Done: `shared/report.py` renders one report per run from its records, by the templates in
   `shared/report-templates.json` (a base per family, sections per level, each skill's section template, situational
   sections from what the records hold), as `report.md` and, at the architecture and epic level or on request,
   `report.html` through `render_page.py`; `render_page.py --index` lists runs. A change taken back opens the Problem
   section, the epic, feature and task levels have their sections, and the report is in the profile's
   `language.reports` (English or Serbian). The runner calls it (phase 2). Open: the words inside a drawing stay
   English in `render_page.py`, and the level sections of epic and feature read `facts` keys no skill writes yet
   ([ADR 0014](adr/0014-reports-are-rendered-from-records.md), [ADR 0022](adr/0022-one-runner-and-one-report-per-run.md)).
4. **Gate script.** Done: `shared/gates.py` runs the profile's gate commands (by default `make lint`, `make typecheck`,
   `make test`) without a shell and with a timeout each, stops with exit 4 and what is missing when a target is absent
   or runs nothing, prints each gate in the shape of a record's `work.tests`, and counts consecutive failures in the run
   folder's `gates.json` (three in a row: `blocked`). The runner calls it where a plan has gates (phase 2)
   ([ADR 0017](adr/0017-gates-approvals-and-evals.md)).
5. **Worktree helper.** Done: `shared/worktree.py` (`create`, `status`, `remove`, `list`) makes one git worktree per
   run, `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>/` on the branch `run/<run-id>`, refuses a place inside a repository or
   beside it, and removes it when the run closes while the records stay; the runner names it for steps that change
   code, which no template has yet
   ([ADR 0013](adr/0013-executor-skills-change-code-only-on-a-run-branch.md),
   [ADR 0019](adr/0019-run-folder-and-worktree-layout.md)).
6. **What the archetypes recommend.** Moved to phase 2, item 1: the archetypes become report templates, so the gaps
   `render_page.py --check` warns about are closed in those skills' records; `code-audit`, `dependency-audit` and
   `test-gap` close theirs (`facts.open`) through the record's `open`.
7. **The guard asks before `gh`.** Done: every `gh` call asks in a skill's turn, except help, version and completion.
8. **A test that `reference/skills.md` is current.** Done: `tools/skills_reference.py --check`, in `make lint` and
   the tests.
9. **The selection check writes outside the repository by default.** Done: `--out` defaults to
   `$CLAUDE_PAGES_DIR/claude-role-skills/selection/<run>/`.
10. **Small fixes.** Done: the cloud description, the single-source line and mypy coverage (both tested), and the
    workflow skills in the copy command of [guides/setup.md](guides/setup.md).
11. **The base set of documents.** Done: every folder and file of the layout is in `docs/`, with real content where the
    repository has something to say (configuration, command line, runtime, data, deployment, risks, release, users)
    and a not-applicable line where it does not (`reference/api.md`, `reference/services/`, `operations/`); the
    diagrams follow the Mermaid conventions and pass `doc_check.py`.
12. **Repository profile.** Done: `shared/profile.py` merges `shared/profile-default.toml`, the named profile in
    `$CLAUDE_PROCESS_DIR` that the git remote picks, and the repository's `.claude/process.toml`, checks the result
    against `shared/profile-schema.json` and prints it with the layer that set each field; `shared/profiles/example.toml`
    is the example ([ADR 0018](adr/0018-the-repository-profile.md)). No skill reads it yet. The tracker's name for
    each level is `[tracker.types]` ([ADR 0025](adr/0025-tracker-item-types-in-the-profile.md)).

### Phase 2: pilot, architecture assessment

The first process built end to end on the new model, to prove that reports come out to the standard: an assessment
on the architecture level, reworking `take-over`. Its report has sections for services, development, security, and
data, cloud or AI when the repository has them. Security comes from `dependency-audit` and the security rules of
`code-audit`, and, when the repository takes outside input, from `security-audit` and `threat-model` (phase 5, item 1);
the report names whichever of the two a run did not use. It is tried on a fixture and on two real repositories, one personal and one from work, read only. Done
when its eval passes three runs out of three and the process enters the catalogue.

Piloted on 2026-11-30 on the fixture `acme-index` and on a personal repository, read only: each a run planned with
`plan`, approved and carried out by `run`, one subagent per step, ending in a report that passed its checks (problem
and approach first; services, development, security and AI sections; security naming what the run did not cover; the
Mermaid diagrams pass `doc_check.py`). The defects the pilot found are fixed: entry points and the gap factor the
scripts did not print, npm packages counted as transitive, framework build output scanned, and two runner steps
(a running plan stopped by a template that changed since, and the report rendered before the run closed). The
follow-ups are fixed too: `ai_inventory.py` counts a model called over plain HTTP and an agent started as a program
(`claude -p`, `codex exec`), the `ai` condition catches both (acme-index now keeps `ai-review`), and `ai-review` checks
such an agent as item 12; the JavaScript graphs of `imports.py` and `code_graph.py` follow path aliases (tsconfig
`paths`, `#lib/*`, Vite, `$lib`) through `js_aliases.py`; `test-gap` counts a weak risk word (`session`, `token`,
`total`) only near its context; and the runner writes each step's tokens into its record with `run_folder.py cost`.
Still open: the run from work, by its owner from the work account; the eval; a run with `security-audit` and
`threat-model`, which joined the template after both plans were approved; step tokens under the workflow script,
whose agents return no usage; and evals that can read their answers in the skill's example, made from the same
fixture (`code-audit` the plainest, [guides/testing.md](guides/testing.md#open)).

0. **The runner and the first template.** Partial: `plan` (`/workflows:plan <task>`) sets the level by ADR 0020's
   boundary rules, picks a template by input and level (two proposals when the rules do not decide), drafts and checks
   the plan with `shared/process_check.py` and waits for `run_folder.py approve`; `run` carries the approved plan out,
   each step in its own subagent, with gates, approvals and the way back to the planner. Templates are TOML in
   `plugins/workflows/processes/` (schema `shared/process-schema.json`), the first `architecture-assessment`, the
   second `model-build` (research at the feature level, ADR 0011: a table with a yes/no question or a target, the
   input kind `table`, from `ds-frame` to `ds-experiment`; the `model-build` chain stays until its eval passes), the
   third `data-incident` (execution at the task level: the input kind `run-records`, `pipeline-incident`, the scope
   approval for the workaround and the team's rerun, `source-contract` when there is a contract, `data-quality` with a
   gate on its verdict), the fourth `platform-month` (an assessment at the architecture level: the input kind
   `period`, `data-quality` and `data-cost` together, then `data-product`), `ship-change`, `incident-run`,
   `plan-feature` and `plan-epic` (phase 4), and `new-solution` (decision and plan at the architecture level: the input kind `brief`,
   `solution-brief` as the planning step with a scope approval after it, the specialists of the areas its record
   names, `ai-pattern`, `data-platform` and `arch-style` together, then `ai-stack` and `cloud-design`, then
   `solution-blueprint`, then `arch-review` and `threat-model`; `process_check.py plan --record` drafts the
   specialists from the framing), and `bugfix` (phase 4); their chains stay until their evals pass; the `UserPromptSubmit` nudge is
   `plugins/workflows/hooks/`, and `tools/selection_cases.json` has 48 Serbian and short cases for the planner; at the
   end the runner calls `report.py` with its summary. Every step of the thirteen templates writes a record since item 1; a step that writes a page instead is stopped with "needs a record". Inserting a step into a
   running plan is not
   built ([ADR 0022](adr/0022-one-runner-and-one-report-per-run.md),
   [ADR 0023](adr/0023-each-step-runs-in-its-own-subagent.md),
   [ADR 0024](adr/0024-how-work-enters-the-process-system.md)).
1. **The pilot's steps write records.** Done: all ten steps of the architecture assessment write a step record (five
   of them run only when their condition holds, the two security steps among them, born on records in phase 5,
   item 1),
   add it to the runner's run folder or, run alone, make a run of one step, whose `run.json` holds the repository's
   commit (`run_folder.py new --git`), and render its report: `codebase-map` and `arch-c4` (section template `map`),
   `code-audit`, `dependency-audit`, `test-gap`, `data-review`, `cloud-review`, `ai-review`, `security-audit` and
   `threat-model` (`review`). `arch-c4`
   also writes the context, container and flow diagrams in Mermaid, checked by `doc_check.py`, into its record and,
   after the yes, into `docs/diagrams/`; the records of the three conditional reviews carry `facts.data`,
   `facts.components` and `facts.regions`, which the report's Data, Cloud and AI sections read, and the AI condition of
   the template names the model libraries `ai_inventory.py` knows. The pattern is "Moving a skill to records" in
   `shared/record-format.md` ([ADR 0010](adr/0010-processes-compose-skills-skills-write-records.md)). Open: the cloud
   condition finds CloudFormation and ARM templates by file name only, while `cloud_inventory.py` reads any JSON or
   YAML template.
   The data-scientist pack writes records too, the steps of `model-build` (section templates `decision` for
   `ds-frame`, `ds-evaluate` and `ds-experiment`, `review` for `ds-explore` and `ds-dataset`): research runs beside the
   level whose decision it feeds, so run alone each makes a feature-level run with a Markdown report.
   The whole data-engineer pack writes records, the steps of `data-incident` and `platform-month` among them (section
   templates `review` for `source-profile`, `source-contract`, `data-quality` and `data-cost`, `incident` for
   `pipeline-incident`, `decision` for `data-migration`, `map` for `data-product`); run alone, each makes a run at the
   level of its work, a feature for a source or a served table, a task for a failed run, the architecture for the
   platform's checks, its bill or an estate to move.
   The data-analyst pack writes records as well, though no template uses it yet: `metric-spec` (`decision`) runs alone
   at the feature level, one definition every report reads being a contract, and `number-moved`, `number-reconcile`
   (`report`) and `report-review` (`review`) at the task level, each with a Markdown report.
   The rest of the AI and data architect packs writes records too: `ai-pattern`, `ai-stack` and `data-platform`
   (section template `decision`; the ADR drafts of `ai-pattern` and `data-platform` are `code` blocks from the `adr`
   template, checked by `doc_check.py`, that go into `docs/adr/` after the yes), and `ai-architecture`, `data-model`
   and `data-map` (`map`; the drawing, the model with its DDL draft and the lineage are blocks of the section, which the
   report draws). Run alone, each makes an architecture-level run with an HTML report. `solution-blueprint` reads the
   step records in the pages folder's runs as it reads pages (`join_facts.py`), so the `new-solution` chain still
   joins `ai-pattern`, `ai-stack` and `data-platform`.
   The rest of the software-architect and cloud-architect packs writes records too (section templates `decision` for
   `arch-style`, `arch-evolve` and `cloud-design`, `review` for `arch-review`, `map` for `cloud-map`), each run alone
   at the architecture level: the ADR drafts of the three decisions stay in the record as `code` blocks checked by
   `doc_check.py`, named by their decisions and written into `docs/adr/` only after the yes, `cloud-map` keeps its
   nested drawing as a block of its section, and `cloud-design`'s costs keep the date and source of their price table.
   With them every deciding skill `solution-blueprint` expects writes a record, and the join reads all five.
   The rest of software-engineering writes records too, the steps of `ship-change` and `incident-run`: `impact`,
   `bug-hunt` and `change-review` (section template `review`, at the task level, so run alone each makes a Markdown
   report; `change-review`'s record holds the review comment to paste on the pull request, and its verdict's tone is the
   gate), `docs-draft` (`report`) and `incident-triage` and `postmortem` (`incident`); `docs-draft` and `postmortem`
   give their document in the record, checked by `doc_check.py`, and a short report, and write it into the repository
   on the person's yes. `impact` and `change-review` write `facts.contracts`, which the feature level of a report reads.
   The solutions-architect pack writes records too, the first and the joining step of `new-solution`:
   `solution-brief` (section template `report`; its `facts.areas` say which areas a brief needs, which the planner
   reads with `--record`) and `solution-blueprint` (`map`; its conflicts are findings, and given a run folder
   `join_facts.py` joins that run's records alone and never an earlier blueprint), each run alone at the architecture
   level.
   The moved skills close the gaps their archetype warns about (from phase 1, item 6): `codebase-map`'s record has
   `facts.components`, and `code-audit`, `dependency-audit`, `test-gap`, `ai-review`, `impact` and `bug-hunt` carry
   their open items in the record's `open`, `ds-experiment`, `data-migration` and `arch-evolve` their calls in the
   record's `decisions`, and `ai-stack` its variants in a `decision` block. Still open: a `decision` block on
   `metric-spec`.
2. **`facts` on the pages a workflow reads.** Done: every step a workflow chain reads writes a step record, whose
   open items `chain_status.py` takes from the record's `open`, so `take-over`, `ship-change`, `incident-run`,
   `data-incident`, `platform-month` and `model-build` show every step's open questions. From the
   [workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md#what-the-skills-need-before-a-workflow-can-use-them);
   item 1 replaced it: the record carries the open items.
3. **What the skills need for workflows, the rest.** Open: `render_page.py --latest SKILL FOLDER`; `Reads` sections
   that name the earlier pages a step takes (`solution-blueprint`, `postmortem` and the workflow skills do, the steps
   they call do not); one fixture per process with a problem only the chain finds (the `workflows` eval cases reuse
   the single-skill fixtures). Done: the cost line before a run, in all seven workflow skills. With records, `Reads`
   names the records a step takes, and the run folder of phase 1 replaces `--latest`.
4. **The `workflows` evals load their pack.** Unverified. Each case loads `workflows` and only some of the packs it
   depends on (`take-over` loads software-engineering alone), while [guides/setup.md](guides/setup.md) says Claude
   Code drops a pack whose dependencies are missing under `--plugin-dir`. Running one case settles it (it costs
   money); then document the command in [guides/testing.md](guides/testing.md). Touches
   `plugins/workflows/evals/*/case.yaml`.

### Phase 3: the pilot in Mission Control

The same process as a Mission Control mission, for long and unattended runs, once Mission Control runs again.

1. **workflows, ways 2 and 3.** Partial: an approved plan, not a fixed chain, is carried out by the workflow script
   `/workflows:run-plan` (`plugins/workflows/workflows/run-plan.js`) or under a Mission Control mission written by
   `shared/mission_from_plan.py`, as [guides/running-a-process.md](guides/running-a-process.md) describes; both are
   tested offline. Waiting: the script has not run in Claude Code on a real run, and no mission has run, because that
   needs Mission Control running; Mission Control checks commits, not the run folder, so a read-only run's mission is
   started when the run has ended
   ([ADR 0022](adr/0022-one-runner-and-one-report-per-run.md); the earlier
   [workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md#three-ways-to-run-them)).

### Phase 4: two more processes, then the planner's choice

Two more processes enter the catalogue; thirteen templates exist as drafts (phase 2, item 0). Then the planner picks the process for a task, by rules
first; when they do not decide, the person chooses between two proposals. It needs at least three processes to choose
from, and the selection check measures it ([ADR 0015](adr/0015-the-planner-starts-from-templates.md),
[ADR 0020](adr/0020-levels-by-boundary-and-the-planners-choice.md)). The step that plans a level's children is part of every
process from the start. Built as templates, beside the data engineer's `data-incident` and `platform-month`: `ship-change` (execution at the task level, a diff: `impact`,
then `change-review` and, on a failing test report, `bug-hunt` together, then `docs-draft`, the review's verdict as the
gate, and, when the repository releases by tags, a wait for the person's merge and `release`), `incident-run`
(execution at the task level, an alert or a trace from production: `incident-triage`, `bug-hunt`, the scope approval
of the cause and the fix, the executor `fix` with the repository's checks as a gate, `change-review` of its diff with
its verdict as the gate, the merge approval, after which the runner pushes and opens the pull request, then
`postmortem`, which writes the postmortem document), `bugfix` (execution at the task level, a stack trace or a failing
test that reproduces outside production: `bug-hunt`, the scope approval, `fix` gated by the repository's checks,
`change-review` gated by its verdict, then the merge approval and the pull request; the first template that changes
code), `cloud-fix` (execution at the task level, accepted findings of a cloud review: `cloud-review`, the scope
approval, `iac-change` gated by the repository's checks, `cloud-review` again on the branch gated on the findings
closed, then the merge approval; nothing planned or applied against an account), `plan-feature` (decision and plan at the feature level, a request or a work item: `codebase-map`
when the repository has no map of its code, `impact`, `feature-spec`, a scope approval, `ticket-split`, `estimate` on
the split, then the level approval, after which the runner runs `tracker.py apply --links-later`, which writes only
when the profile allows it, and the executor `write-docs` writes the approved feature file on the run's branch, its
pull request after the merge approval, ADR 0013) and `plan-epic` (the same at the epic level, ending in
`ticket-split`'s epic mode, which cuts the epic into features, then `write-docs` for the epic file; each feature is
then planned with `plan-feature`,
because a template's steps are a fixed list and the features' files wait for the approval of the cut, ADR 0011). All are drafts and their chains stay until their evals pass; then they enter
the catalogue ([ADR 0017](adr/0017-gates-approvals-and-evals.md)). `take-over` stays a chain until the architecture
assessment's eval passes: the template does not write the onboarding guide, so the chain then becomes a thin wrapper
that starts the planner with `architecture-assessment`, the guide following as a `docs-draft` run.

1. **software-engineering, phase 2:** an `engineering-lead` orchestrator, started only when phase 1 has run on a real
   repository. **Phase 3:** connectors, reading first and posting last. See the
   [engineering plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md#phase-2-engineering-lead-the-orchestrator).
   The planner takes the orchestrator's place; the connectors stay a plan.
2. **The planner's rules.** Done: `plan` picks between the thirteen templates by its rules instead of starting one by
   name only. `process_check.py list --input KIND --level LEVEL` gives the template that answers the kind at the level
   (`repository`, `period`, `brief` and `docs-request` at architecture, `request` and `work-item` at epic and feature, `table` at
   feature, `diff`, `stack-trace`, `alert`, `run-records`, `work-item` and `infra-findings` at task) and `choice`:
   `rule` takes a template in the catalogue once three are there, `name` proposes a draft that the person's yes starts
   by name (ADR 0017), and `person` proposes two from `candidates` when no rule or two rules match. The rules are tested
   on English and Serbian examples in `tests/test_process_check.py`, and the selection cases have six more for a diff
   or an alert, two for a brief, four for a feature or an epic to plan, four for a bug fix and four for a cloud fix. A brief across areas is `new-solution`, as ADR 0015 names it, and the planner
   drafts its specialists from `solution-brief`'s record (`--record`). A stack trace or a failing test that reproduces
   outside production is `stack-trace` and goes to `bugfix`; an alert or a trace from production is `alert` and goes
   to `incident-run` (ADR 0015). A task ticket of an approved feature is `work-item` at task and goes to
   `deliver-feature`, one run per ticket in the feature plan's order. A request to document the whole repository is
   `docs-request` and goes to `document-repo` ("dokumentuj repo"; one document is a task). Accepted findings of a cloud
   review are `infra-findings` and go to `cloud-fix`. Open: all thirteen templates are drafts, so every choice is still the person's
   ([ADR 0020](adr/0020-levels-by-boundary-and-the-planners-choice.md)).
3. **The tracker writer.** Done: `shared/tracker.py` (`plan`, `apply`, `status`) writes an approved work-item plan
   (`shared/work-items-schema.json`) through `gh api` or `az boards` only when the profile allows it, records each id
   beside the plan and in the item file so a rerun continues, and is tested with fake `gh` and `az`; the runner calls
   it after the person's yes at the level point of `plan-feature` and `plan-epic`, the workflow script too ([ADR 0021](adr/0021-the-tracker-writer.md), [ADR 0025](adr/0025-tracker-item-types-in-the-profile.md)).

### Phase 5: the rest of the catalogue

1. **Assessment and planning skills.** Done: `security-audit` (a security review of the code, with
   `security_scan.py`, which shares `code-audit`'s rules through `audit_scan.py`) and `threat-model` (STRIDE per
   boundary crossing, with `threat_surface.py`) write step records, take their entry points from the new
   `shared/entry_points.py`, and run in `architecture-assessment` when the repository takes outside input.
   `feature-spec` (the epic or feature file, `spec_check.py`), `ticket-split` (tasks and the work-item plan
   `tracker.py` reads, `split_check.py`), `estimate` (ranges with their basis, `estimate_facts.py`) and `release`
   (changelog, bump, checks and rollback, `release_facts.py`) write step records, with the boundary rule of ADR 0020
   in the new `shared/boundary.py`. They are the steps of `plan-feature` and `plan-epic` (`ticket-split` has an epic
   mode that cuts an epic into features) and `release` closes `ship-change` (phase 4).
2. **Executor skills:** `fix`, `implement`, `write-tests`, `write-docs`, `upgrade-deps`, `iac-change`. Done: all six
   are built. `fix` is the first executor: from an accepted bug-hunt record it writes the smallest fix with the regression test
   on `run/<run-id>` in the run's worktree, runs the gates before and after (three failures, `blocked`, the change
   taken back), commits, and leaves the push and the pull request in `work.publish` for the runner after the merge
   approval; its guard runs in executor mode; `bugfix` and `incident-run` use it. The pattern for the others is
   "Writing an executor skill" in `shared/record-format.md`. Done since: `implement` builds one task ticket (the
   work-item plan of `ticket-split`, or a ticket file), refusing one above the task level or one that crosses a
   deployable or a contract it does not name (`boundary.py`), with a test for each acceptance criterion; the template
   `deliver-feature` runs it, gated by the repository's checks and `change-review`, one run per task, which the planner
   starts in the order of the feature's plan (a template holds no loop). `write-tests` writes the first tests of a
   `test-gap` record, only tests and fixtures, and records a test that fails today as a bug candidate for `bug-hunt`,
   ending `needs-approval`; `ship-change` names it for missing tests, but no template runs it, because ship-change
   writes into no branch and `bugfix` stays the smallest fix. `write-docs` writes the documents a step drafted at their
   places in the layout, moves old ones with `git mv`, and gates them with `doc_check.py` and its `doc_links.py`; it
   ends `plan-feature` and `plan-epic`, whose runner no longer writes the item file (`tracker.py apply
   --links-later`, then `tracker.py links` on the run's branch), and the new `document-repo` template (decision D38).
   `upgrade-deps` makes one wave of `dependency-audit`'s plan, the lock tool's network opt-in through the guard. Each
   has an example record from a real run on `acme-orders`, an eval and selection cases. `iac-change` (cloud-architect)
   writes accepted `cloud-review` findings as edits to Terraform, Bicep, ARM or CloudFormation on the run's branch,
   runs the offline validators the machine has (`iac_validate.py`; a missing one recorded, never a pass), compares
   the review hits before and after, and never plans or applies (its guard refuses a cloud account and credentials);
   `cloud-fix` runs it between `cloud-review` and `cloud-review` again on the branch; its example record is a real run
   on `acme-cloud`. Open: the evals of `fix`, `implement`, `write-tests`, `write-docs`, `upgrade-deps` and
   `iac-change`; a profile field that lets `write-tests` mark a failing test expected-to-fail (ADR
   0018 fixes the fields, so it needs an ADR); a run that changes a real repository; the workflow script stops at the merge approval, so publishing goes through `run`, and the pull
   request's address is kept in `summary.md`, not in a record
   ([ADR 0013](adr/0013-executor-skills-change-code-only-on-a-run-branch.md)).
3. **ai-engineering.** Done: the pack `plugins/ai-engineering/` with `llm-eval`, `error-analysis`, `retrieval-tune`
   and `trace-review`, born on step records, reading eval files, outputs, retrieval logs and trace exports only, on
   the `acme-llm` fixture; no process template uses them yet.
4. **cloud-architect, Google Cloud.** Done: `shared/cloud/gcp.md` and `gcp.json` (Terraform `google_*`, an asset
   inventory export, the six pillars), prices from the Cloud Billing Catalog API with a key from
   `GOOGLE_CLOUD_PRICING_API_KEY` (no key, no price), and the `acme-cloud-gcp` fixture.

## Versions and release channels

A proposal for pack versions people can pull, a stable channel and a regression gate, not agreed and not built.

## Open decisions

Settled by ADRs 0010 to 0021: where the workflow definitions live, who says "done" and whether a workflow may change
code (the open questions of the
[workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md#open-questions)),
and whether the orchestrator is a separate pack (the
[engineering plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md#open-decisions)).

Also settled: the folder layout for runs and worktrees ([ADR 0019](adr/0019-run-folder-and-worktree-layout.md)), the
rules the planner uses to set a level and choose a template
([ADR 0020](adr/0020-levels-by-boundary-and-the-planners-choice.md)), how work items are written to a tracker
([ADR 0021](adr/0021-the-tracker-writer.md)), where the tracker's names for the levels come from
([ADR 0025](adr/0025-tracker-item-types-in-the-profile.md)), and how a record names its schema version and a change
taken back ([ADR 0026](adr/0026-record-schema-version-and-rollback.md)). The pilot runs on a fixture, a personal repository and one from work,
read only (phase 2).

Still open:

- the code skeletons for a data platform and for infrastructure as code.
