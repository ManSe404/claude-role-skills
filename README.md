# claude-role-skills

[![CI](https://github.com/ManSe404/claude-role-skills/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ManSe404/claude-role-skills/actions/workflows/ci.yml)

Work that keeps coming back in Claude Code, such as assessing a system, planning a feature or fixing a bug, runs
differently each time: one-off chats or single skills, with no shared steps, hand-over or report. This repository
makes it a process: a planner composes the steps for the task from skills by role, each skill writes a standard
record, and the process ends in one report of a standard shape. Why and how:
[docs/product/vision.md](docs/product/vision.md).

It is built. Fifty-nine skills in ten role packs are the steps: scripts do the counting, Claude tags every claim it
did not count, and each skill writes one step record. Run alone, it returns the verdict, the first action, and the
paths to the record and summary. Ask for a report to render one from that run.
Six of them are executors that change code, tests, documents, dependencies or infrastructure code only on a run branch
in a worktree of their own, and never push. The `workflows` pack holds the process system: the planner
(`/workflows:plan <task>`) sets the level, picks one of fourteen process templates by its rules and drafts the plan
for your yes; the runner (`/workflows:run`, the workflow script `/workflows:run-plan`, or a Mission Control mission)
carries it out, each step in its own subagent, with gates and approvals, and ends in one report; after your merge
approval it pushes the run's branch and opens the pull request. A template is a draft, started by name on your yes, until its
eval has passed three runs out of three; ten have (the architecture assessment, bug fix, ship change, incident run, platform month, dependency upgrade, document a repository, cloud fix, deliver a feature and new solution), so they are in the catalogue and the planner's rules choose them; one `bugfix` run has changed a real repository. What is built,
what is open and what only the owner can do: the [roadmap](docs/roadmap.md).

| Pack | For | Skills |
|---|---|---|
| [software-engineering](docs/product/features/software-engineering.md) | software engineers | codebase-map, impact, bug-hunt, test-gap, dependency-audit, code-audit, security-audit, threat-model, change-review, docs-draft, incident-triage, postmortem, feature-spec, ticket-split, estimate, release, and the executors fix, implement, write-tests, write-docs, upgrade-deps |
| [ai-architect](docs/product/features/ai-architect.md) | AI solutions architects | ai-pattern, ai-stack, ai-architecture, ai-review |
| [ai-engineering](docs/product/features/ai-engineering.md) | AI engineers who run an LLM feature | llm-eval, error-analysis, retrieval-tune, trace-review |
| [data-architect](docs/product/features/data-architect.md) | data architects | data-platform, data-model, data-map, data-review |
| [data-engineer](docs/product/features/data-engineer.md) | data engineers who run a platform | source-profile, source-contract, pipeline-incident, data-quality, data-cost, data-migration, data-product |
| [software-architect](docs/product/features/software-architect.md) | software architects | arch-style, arch-c4, arch-review, arch-evolve |
| [cloud-architect](docs/product/features/cloud-architect.md) | cloud architects | cloud-map, cloud-design, cloud-review, and the executor iac-change |
| [solutions-architect](docs/product/features/solutions-architect.md) | solutions architects, who join the specialists' work | solution-brief, solution-blueprint |
| [data-analyst](docs/product/features/data-analyst.md) | data analysts | metric-spec, number-moved, number-reconcile, report-review |
| [data-scientist](docs/product/features/data-scientist.md) | data scientists | ds-frame, ds-explore, ds-dataset, ds-evaluate, ds-experiment |
| [workflows](docs/product/features/workflows.md) | teams running a process over the skills above: the planner, the runner and fourteen process templates, picked by the planner's rules, take-over, which starts the planner with the architecture assessment, and three fixed chains that stay until their templates' evals pass | plan, run, take-over, data-incident, new-solution, model-build |

Every pack and tool with its status, and where each lives in the code: the
[feature catalogue](docs/product/features/README.md). What comes next: [docs/roadmap.md](docs/roadmap.md).

## Try it

You need Claude Code, `git` and Python 3.11 or newer. The scripts use the standard library only. Inside Claude Code:

```text
/plugin marketplace add ManSe404/claude-role-skills
/plugin install software-engineering@claude-role-skills
```

Then, in a repository you do not know, `/software-engineering:codebase-map`. Claude also picks a skill by itself when
your request matches its description. The run folder with its record and report goes outside your repository, to
`$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/`, or `~/claude-pages/<repo>/runs/<run-id>/` when the variable is not set.
For a whole process, install `workflows` (it installs every other pack) and ask `/workflows:plan <the task>`; how to
approve and carry out the plan is in [docs/guides/running-a-process.md](docs/guides/running-a-process.md).

The architecture report is the one to try first (`/ai-architect:ai-architecture`): click a component, press Play
on a flow, switch between the routed workflow and agentic RAG, turn on the trust view.
[`ai-architecture/references/example-record.json`](plugins/ai-architect/skills/ai-architecture/references/example-record.json)
is the record its report draws.

Each `SKILL.md` says its job, its input, its steps, its output, what it reads, what it writes and
what it never does. Read a skill before you use it. Only the six executors change anything, and only on a run branch
in a worktree outside your repository; the push and the pull request wait for your merge approval, and the merge
stays yours.

Every pack, and copying the skills into one project: [docs/guides/setup.md](docs/guides/setup.md).

## Documentation

Open the [documentation overview](docs/index.html) or follow the reading order in [docs/README.md](docs/README.md): the vision, the [glossary](docs/product/glossary.md) (family, level,
process, step record, gate), the [feature catalogue](docs/product/features/README.md) and what each pack does, the
roadmap, how it is built (packs, shared files, the record and the report renderer, the guard hooks, the evals, and
the [process model](docs/diagrams/flow-process-run.md)), the decisions behind it, the list of every skill, and the
guides for running a process, development and testing. Rules for agents working here are in [CLAUDE.md](CLAUDE.md).

## License

MIT, see [LICENSE](LICENSE). Notices for the page design and the fonts are in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Everything
in the fixtures and the example records is fictional, except the public Azure and AWS list prices saved in
`fixtures/acme-cloud` and `fixtures/acme-cloud-aws`; the Google Cloud price answers in `fixtures/acme-cloud-gcp` are
made up.
