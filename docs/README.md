# claude-role-skills

claude-role-skills is a process system built on Claude Code skills by role: a planner composes a process (one family
at one level) from the skills, each skill writes a step record, and the process ends in one report (ADRs 0010 to
0026).

Fifty-nine skills in ten role packs write records, including six executors. The planner, the runner, the run folder,
the gates and the report renderer support all fourteen catalogue templates. A new template stays a draft until its
eval passes. The [roadmap](roadmap.md) lists the open work and the owner's next steps. Read in this order:

| # | Document | What it answers | Status | Last checked |
|---|---|---|---|---|
| 0 | [Documentation overview](index.html) | the reading order, features, architecture diagrams, decisions, code map, roadmap and guides on one generated page | current | 2026-12-01 |
| 1 | [product/vision.md](product/vision.md) | the problem the process system solves and how, why this way, for whom, what it is not, how we know it works | current | 2026-11-30 |
| 1a | [product/glossary.md](product/glossary.md) | the words: family, level, process, step, record, run, gate, planner, report | current | 2026-11-30 |
| 1b | [product/users-and-problems.md](product/users-and-problems.md) | who uses the skills and the process system, by role, and the problems that bring them | current | 2026-11-30 |
| 2 | [product/features/README.md](product/features/README.md) | the feature catalogue: every pack, what every skill shares, the tools, with status and where each lives in the code | current | 2026-11-30 |
| 3 | [product/features/software-engineering.md](product/features/software-engineering.md) | what each software-engineering skill is for and writes | current | 2026-11-30 |
| 4 | [product/features/ai-architect.md](product/features/ai-architect.md) | the same for the ai-architect pack | current | 2026-11-30 |
| 4a | [product/features/ai-engineering.md](product/features/ai-engineering.md) | the same for the ai-engineering pack | current | 2026-11-30 |
| 5 | [product/features/data-architect.md](product/features/data-architect.md) | the same for the data-architect pack | current | 2026-11-30 |
| 6 | [product/features/data-engineer.md](product/features/data-engineer.md) | the same for the data-engineer pack | current | 2026-11-30 |
| 7 | [product/features/data-analyst.md](product/features/data-analyst.md) | the same for the data-analyst pack | current | 2026-11-30 |
| 8 | [product/features/data-scientist.md](product/features/data-scientist.md) | the same for the data-scientist pack | current | 2026-11-30 |
| 9 | [product/features/software-architect.md](product/features/software-architect.md) | the same for the software-architect pack | current | 2026-11-30 |
| 10 | [product/features/cloud-architect.md](product/features/cloud-architect.md) | the same for the cloud-architect pack | current | 2026-11-30 |
| 11 | [product/features/solutions-architect.md](product/features/solutions-architect.md) | the same for the solutions-architect pack | current | 2026-11-30 |
| 12 | [product/features/workflows.md](product/features/workflows.md) | the process system and its templates, take-over, the skills each one runs, and where they are going | current | 2026-11-30 |
| 13 | [guides/setup.md](guides/setup.md) | how to install the packs or copy the skills, where pages go, and how to write a repository profile | current | 2026-11-30 |
| 13a | [guides/onboarding.md](guides/onboarding.md) | the first hour on the repository, in order, for a person or an agent | current | 2026-11-30 |
| 13b | [guides/running-a-process.md](guides/running-a-process.md) | how to plan, approve and carry out a process run in each of the three ways (the `run` skill, the workflow script, a Mission Control mission), when to use which, and what each of the fourteen templates asks and where it stops | current | 2026-11-30 |
| 14 | [roadmap.md](roadmap.md) | the status of each pack, the process templates with their status, the phases of the process system, what is left for the owner, the open decisions | current | 2026-11-30 |
| 14a | [product/features/project-intro-from-markdown.md](product/features/project-intro-from-markdown.md) | the planned epic: one intro page per project drawn from its Markdown documents by `/uvod`, seven more document templates with their checks, run reports in Markdown with HTML on request; its criteria, its four features and its decisions | planned | 2026-12-05 |
| 15 | [architecture/overview.md](architecture/overview.md) | the context, goals and constraints, how it is checked, what is open, and where each part of the architecture is described | current | 2026-11-30 |
| 15a | [diagrams/flow-process-run.md](diagrams/flow-process-run.md) | levels × families, and one run from the plan to the report | current | 2026-11-30 |
| 16 | [diagrams/context.md](diagrams/context.md) | who uses the skills, what they run in and what they reach | current | 2026-11-30 |
| 17 | [diagrams/container.md](diagrams/container.md) | the parts of the repository and how they connect | current | 2026-11-30 |
| 18 | [diagrams/flow-skill-run.md](diagrams/flow-skill-run.md) | a skill run from the request to the record, summary and optional report | current | 2026-12-01 |
| 19a | [architecture/building-blocks.md](architecture/building-blocks.md) | every part of the repository and what it does, how a shared file reaches a skill, the process system's blocks | current | 2026-11-30 |
| 19b | [architecture/runtime.md](architecture/runtime.md) | a skill run, and a run of the process system from the plan to the report, with the ADRs | current | 2026-11-30 |
| 19c | [architecture/data.md](architecture/data.md) | what the skills read, what they write and where it lives, the page JSON and the step record | current | 2026-11-30 |
| 19d | [architecture/deployment.md](architecture/deployment.md) | how a pack reaches a machine, where it runs, versions, CI | current | 2026-11-30 |
| 20 | [architecture/crosscutting.md](architecture/crosscutting.md) | the guard and hand-back hooks, paths, errors, untrusted text | current | 2026-12-02 |
| 20a | [architecture/risks.md](architecture/risks.md) | what could make it fail or hard to change, what holds each risk, and the debt | current | 2026-11-30 |
| 21 | [design/page-design.md](design/page-design.md) | the look of every page and what the reader can do on it, and the layout of the report of a run | current | 2026-11-30 |
| 22 | [reference/codebase.md](reference/codebase.md) | what is where in the repository | current | 2026-11-30 |
| 22a | [reference/configuration.md](reference/configuration.md) | every environment variable and configuration file, its default and the code that reads it | current | 2026-11-30 |
| 22b | [reference/cli.md](reference/cli.md) | every shared script, tool and make target, with its commands, flags and exit codes | current | 2026-11-30 |
| 22c | [reference/data-model.md](reference/data-model.md) | the file formats the repository defines, each with its schema, prose and check | current | 2026-11-30 |
| 22d | [reference/ai.md](reference/ai.md) | which model runs, what it may do, how it is measured, what data reaches the provider | current | 2026-11-30 |
| 22e | [reference/api.md](reference/api.md) | not applicable: no API is served; where the file contracts are | current | 2026-11-30 |
| 22f | [reference/services/](reference/services/README.md) | not applicable: nothing runs as a service | current | 2026-11-30 |
| 23 | [reference/skills.md](reference/skills.md) | every pack and skill, generated from the manifests and the SKILL.md files by `tools/skills_reference.py` | current, checked by `make lint` | 2026-11-30 |
| 24 | [guides/development.md](guides/development.md) | the checks, shared files, adding a skill, a provider or a fixture | current | 2026-11-30 |
| 24a | [guides/release.md](guides/release.md) | how the shared version moves (`tools/bump_version.py`), the skills list, CI, and how people get it | current | 2026-12-01 |
| 25 | [guides/testing.md](guides/testing.md) | unit tests, evals (each process template's case among them) and the selection check | current | 2026-11-30 |
| 25a | [operations/](operations/README.md) | not applicable: nothing runs as a service, so no runbooks | current | 2026-11-30 |
| 25b | [operations/postmortems/](operations/postmortems/README.md) | none yet, and where one would go | current | 2026-11-30 |

The step record every skill writes, the plan, `run.json` and the report rendered from the records are in
[shared/record-format.md](../shared/record-format.md), the blocks of a record's section and of a page in
[shared/page-format.md](../shared/page-format.md), and the rules for agents working in the repository are in
[CLAUDE.md](../CLAUDE.md).

## Decisions

One decision per record, in the Nygard form, written down from the plans that record their reasons. A record is not
edited once accepted; a new one supersedes it.

| # | Decision | Status | Last checked |
|---|---|---|---|
| 26 | [0001 Scripts count, Claude reads and tags](adr/0001-scripts-count-claude-reads-and-tags.md) | accepted | 2026-11-16 |
| 27 | [0002 Shared files are copied into each skill](adr/0002-shared-files-are-copied-into-each-skill.md) | accepted | 2026-11-16 |
| 28 | [0003 A `facts` section on every page](adr/0003-a-facts-section-on-every-page.md) | accepted | 2026-11-16 |
| 29 | [0004 A guard hook enforces the Never rules](adr/0004-a-guard-hook-enforces-the-never-rules.md) | accepted | 2026-11-16 |
| 30 | [0005 code-audit reviews code, arch-review reviews designs](adr/0005-code-audit-reviews-code-arch-review-reviews-designs.md) | accepted | 2026-11-16 |
| 31 | [0006 One cloud pack, with a pair of files per provider](adr/0006-one-cloud-pack-with-a-pair-of-files-per-provider.md) | accepted | 2026-11-16 |
| 32 | [0007 Deciding skills rule options out and never choose](adr/0007-deciding-skills-rule-options-out-and-never-choose.md) | accepted | 2026-11-16 |
| 33 | [0008 Descriptions name their subject, checked with every pack loaded](adr/0008-descriptions-name-their-subject.md) | accepted | 2026-11-16 |
| 34 | [0009 Pages declare an archetype, checked against a schema](adr/0009-pages-declare-an-archetype-checked-against-a-schema.md) | accepted; the page per skill is superseded by 0010 | 2026-11-29 |
| 35 | [0010 Processes compose skills; skills write records, processes write reports](adr/0010-processes-compose-skills-skills-write-records.md) | accepted | 2026-11-29 |
| 36 | [0011 Two axes: family and level, one skeleton per level](adr/0011-two-axes-family-and-level.md) | accepted | 2026-11-29 |
| 37 | [0012 Step records in a run folder](adr/0012-step-records-in-a-run-folder.md) | accepted; `schema` and `work.rolled_back` added by 0026 | 2026-11-29 |
| 38 | [0013 Executor skills change code only on a run branch](adr/0013-executor-skills-change-code-only-on-a-run-branch.md) | accepted | 2026-11-29 |
| 39 | [0014 Reports are rendered from records](adr/0014-reports-are-rendered-from-records.md) | accepted | 2026-11-29 |
| 40 | [0015 The planner starts from templates](adr/0015-the-planner-starts-from-templates.md) | accepted | 2026-11-29 |
| 41 | [0016 Where processes run and where work items live](adr/0016-where-processes-run-and-where-work-items-live.md) | accepted | 2026-11-29 |
| 42 | [0017 Gates, approvals and evals](adr/0017-gates-approvals-and-evals.md) | accepted | 2026-11-29 |
| 43 | [0018 The repository profile](adr/0018-the-repository-profile.md) | accepted; `tracker.types` added by 0025 | 2026-11-29 |
| 44 | [0019 The run folder and the worktree](adr/0019-run-folder-and-worktree-layout.md) | accepted | 2026-11-29 |
| 45 | [0020 Levels by boundary and the planner's choice](adr/0020-levels-by-boundary-and-the-planners-choice.md) | accepted | 2026-11-29 |
| 46 | [0021 The tracker writer](adr/0021-the-tracker-writer.md) | accepted | 2026-11-29 |
| 47 | [0022 One runner and one report per run](adr/0022-one-runner-and-one-report-per-run.md) | accepted; partly replaced by 0030 (proposed): HTML by level, and no PDF or Word | 2026-12-05 |
| 48 | [0023 Each step runs in its own subagent](adr/0023-each-step-runs-in-its-own-subagent.md) | accepted | 2026-11-29 |
| 49 | [0024 How work enters the process system](adr/0024-how-work-enters-the-process-system.md) | accepted | 2026-11-29 |
| 50 | [0025 The tracker's item types are mapped in the profile](adr/0025-tracker-item-types-in-the-profile.md) | accepted; amends the field list of 0018 | 2026-11-29 |
| 51 | [0026 Records name their schema version, and a change taken back says so](adr/0026-record-schema-version-and-rollback.md) | accepted; amends the field list of 0012 | 2026-11-29 |
| 52 | [0027 Every pack shares one version](adr/0027-every-pack-shares-one-version.md) | accepted | 2026-12-01 |
| 53 | [0028 One generated overview page of the docs](adr/0028-one-generated-overview-page-of-the-docs.md) | accepted | 2026-12-01 |
| 54 | [0029 The hand-back is checked at Stop](adr/0029-the-hand-back-is-checked-at-stop.md) | accepted | 2026-12-02 |
| 55 | [0030 Every document is Markdown from a template; HTML is drawn on request, and PDF is only an export](adr/0030-markdown-documents-html-on-request.md) | proposed; once accepted, it replaces two lines of 0022 | 2026-12-05 |
| 56 | [0031 A project intro page is written in one pass by /uvod, beside the generated docs overview](adr/0031-a-project-intro-page-written-by-uvod.md) | proposed | 2026-12-05 |

Links into the old plans in accepted records 0001 to 0008 were pointed at the permalinks below when the plans left the
repository; nothing else in those records changed.

## Plans written before building

The plan behind each pack was written before it was built and describes the state at that time. Those plans left the
repository on 2026-11-29 (planned work now lives one file per item in `product/features/`, ADR 0016) and stay
readable at commit `b1f3804`: [docs/roadmap/ at b1f3804](https://github.com/ManSe404/claude-role-skills/tree/b1f3804/docs/roadmap).

## Open decisions

- **Versions and release channels:** the design is proposed, not agreed, and not in the repository. Once agreed it gets
  its own file in `product/features/` and a line in [roadmap.md](roadmap.md).
- The open decisions of the process system are at the end of [roadmap.md](roadmap.md#open-decisions).

## Layout

Every folder and file of the repository standard's base set is here; one that does not apply holds one line saying so
and why. `product/` holds why and what (`product/features/README.md` is the catalogue, one file per pack or planned
item), `roadmap.md` what comes next, one line per item, `adr/` the decisions, `design/` the look of the pages,
`architecture/` how it is built, `diagrams/` the Mermaid drawings (`context.md`, `container.md`, `flow-<flow>.md`),
`reference/` what exists, checkable against the code, `guides/` how to set up, develop, test and release, and
`operations/` says why there is nothing to operate. Eval and selection-check results are not kept in the repository.
A change updates the documents it makes wrong in the same commit.
