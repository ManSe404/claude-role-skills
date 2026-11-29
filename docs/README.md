# Documentation

claude-role-skills is becoming a process system built on Claude Code skills by role: a planner composes a process (one
family at one level) from the skills, each skill writes a step record, and the process ends in one report. Most of
that is planned (ADRs 0010 to 0024); today each skill counts with its own scripts and ends in one self-contained page.
Read in this order:

| # | Document | What it answers | Status | Last checked |
|---|---|---|---|---|
| 1 | [product/vision.md](product/vision.md) | the problem the process system solves and how, why this way, for whom, what it is not, how we know it works | current | 2026-11-29 |
| 1a | [product/glossary.md](product/glossary.md) | the words: family, level, process, step, record, run, gate, planner, report | current | 2026-11-29 |
| 2 | [product/features/README.md](product/features/README.md) | the feature catalogue: every pack, what every skill shares, the tools, with status and where each lives in the code | current | 2026-11-29 |
| 3 | [product/features/software-engineering.md](product/features/software-engineering.md) | what each software-engineering skill is for and writes | current | 2026-11-29 |
| 4 | [product/features/ai-architect.md](product/features/ai-architect.md) | the same for the ai-architect pack | current | 2026-11-29 |
| 5 | [product/features/data-architect.md](product/features/data-architect.md) | the same for the data-architect pack | current | 2026-11-29 |
| 6 | [product/features/data-engineer.md](product/features/data-engineer.md) | the same for the data-engineer pack | current | 2026-11-16 |
| 7 | [product/features/data-analyst.md](product/features/data-analyst.md) | the same for the data-analyst pack | current | 2026-11-16 |
| 8 | [product/features/data-scientist.md](product/features/data-scientist.md) | the same for the data-scientist pack | current | 2026-11-16 |
| 9 | [product/features/software-architect.md](product/features/software-architect.md) | the same for the software-architect pack | current | 2026-11-29 |
| 10 | [product/features/cloud-architect.md](product/features/cloud-architect.md) | the same for the cloud-architect pack | current | 2026-11-29 |
| 11 | [product/features/solutions-architect.md](product/features/solutions-architect.md) | the same for the solutions-architect pack | current | 2026-11-16 |
| 12 | [product/features/workflows.md](product/features/workflows.md) | the process chains, the skills each one runs, and where they are going | current | 2026-11-29 |
| 13 | [guides/setup.md](guides/setup.md) | how to install the packs or copy the skills, where pages go, and how to write a repository profile | current | 2026-11-29 |
| 14 | [roadmap.md](roadmap.md) | the status of each pack, the phases of the process system, the open decisions | current | 2026-11-29 |
| 15 | [architecture/overview.md](architecture/overview.md) | how packs, skills, shared files, the renderer, the guard and the evals fit together, and what the process system moves | current | 2026-11-29 |
| 15a | [diagrams/process-model.md](diagrams/process-model.md) | levels × families, and one run from the plan to the report (planned) | current | 2026-11-29 |
| 16 | [diagrams/context.md](diagrams/context.md) | who uses the skills, what they run in and what they reach | current | 2026-11-16 |
| 17 | [diagrams/container.md](diagrams/container.md) | the parts of the repository and how they connect | current | 2026-11-16 |
| 18 | [diagrams/skill-run.md](diagrams/skill-run.md) | a skill run from the request to the page | current | 2026-11-16 |
| 19 | [diagrams/workflow-chain.md](diagrams/workflow-chain.md) | how a workflow runs its steps | current | 2026-11-16 |
| 20 | [architecture/crosscutting.md](architecture/crosscutting.md) | the guard hook, paths, errors, untrusted text | current | 2026-11-16 |
| 21 | [design/page-design.md](design/page-design.md) | the look of every page and what the reader can do on it | current | 2026-11-16 |
| 22 | [reference/codebase.md](reference/codebase.md) | what is where in the repository | current | 2026-11-29 |
| 23 | [reference/skills.md](reference/skills.md) | every pack and skill, generated from the manifests and the SKILL.md files | current, regenerated | 2026-11-29 |
| 24 | [guides/development.md](guides/development.md) | the checks, shared files, adding a skill, a provider or a fixture | current | 2026-11-29 |
| 25 | [guides/testing.md](guides/testing.md) | unit tests, evals and the selection check | current | 2026-11-16 |

The page JSON format every skill writes is [shared/page-format.md](../shared/page-format.md), the step record a step
of a process will write is [shared/record-format.md](../shared/record-format.md), and the rules for agents working in
the repository are in [CLAUDE.md](../CLAUDE.md).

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
| 37 | [0012 Step records in a run folder](adr/0012-step-records-in-a-run-folder.md) | accepted | 2026-11-29 |
| 38 | [0013 Executor skills change code only on a run branch](adr/0013-executor-skills-change-code-only-on-a-run-branch.md) | accepted | 2026-11-29 |
| 39 | [0014 Reports are rendered from records](adr/0014-reports-are-rendered-from-records.md) | accepted | 2026-11-29 |
| 40 | [0015 The planner starts from templates](adr/0015-the-planner-starts-from-templates.md) | accepted | 2026-11-29 |
| 41 | [0016 Where processes run and where work items live](adr/0016-where-processes-run-and-where-work-items-live.md) | accepted | 2026-11-29 |
| 42 | [0017 Gates, approvals and evals](adr/0017-gates-approvals-and-evals.md) | accepted | 2026-11-29 |
| 43 | [0018 The repository profile](adr/0018-the-repository-profile.md) | accepted | 2026-11-29 |
| 44 | [0019 The run folder and the worktree](adr/0019-run-folder-and-worktree-layout.md) | accepted | 2026-11-29 |
| 45 | [0020 Levels by boundary and the planner's choice](adr/0020-levels-by-boundary-and-the-planners-choice.md) | accepted | 2026-11-29 |
| 46 | [0021 The tracker writer](adr/0021-the-tracker-writer.md) | accepted | 2026-11-29 |
| 47 | [0022 One runner and one report per run](adr/0022-one-runner-and-one-report-per-run.md) | accepted | 2026-11-29 |
| 48 | [0023 Each step runs in its own subagent](adr/0023-each-step-runs-in-its-own-subagent.md) | accepted | 2026-11-29 |
| 49 | [0024 How work enters the process system](adr/0024-how-work-enters-the-process-system.md) | accepted | 2026-11-29 |

Links into the old plans in accepted records 0001 to 0008 were pointed at the permalinks below when the plans left the
repository; nothing else in those records changed.

## Plans written before building

The plan behind each pack was written before it was built and describes the state at that time. Those plans left the
repository on 2026-11-29 (planned work now lives one file per item in `product/features/`, ADR 0016) and stay
readable at commit `b1f3804`: [docs/roadmap/ at b1f3804](https://github.com/ManSe404/claude-role-skills/tree/b1f3804/docs/roadmap).

## Open decisions

- **Versions and release channels:** the design is proposed, not agreed, and not in the repository. Once agreed it gets
  its own file in `product/features/` and a line in [roadmap.md](roadmap.md).
- **[reference/skills.md](reference/skills.md)** is regenerated by a script kept at the end of the file itself, and
  nothing checks that it is current ([roadmap.md](roadmap.md#phase-1-foundations), item 8).
- **The base set of documents** (the same folders and files in every repository) is not complete here yet: see
  [roadmap.md](roadmap.md#phase-1-foundations).
- The open decisions of the process system are at the end of [roadmap.md](roadmap.md#open-decisions).

## Layout

`product/` holds why and what (`product/features/README.md` is the catalogue, one file per pack or planned item),
`roadmap.md` what comes next, one line per item, `adr/` the decisions, `design/` the look of the pages, `architecture/` how it is
built, `diagrams/` the Mermaid drawings, `reference/` what exists, checkable against the code, and `guides/` how to set
up, develop and test. Eval and selection-check results are not kept in the repository. A change updates the documents
it makes wrong in the same commit.
