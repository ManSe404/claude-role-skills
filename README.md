# claude-role-skills

[![CI](https://github.com/ManSe404/claude-role-skills/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ManSe404/claude-role-skills/actions/workflows/ci.yml)

Work that keeps coming back in Claude Code, such as assessing a system, planning a feature or fixing a bug, runs
differently each time: one-off chats or single skills, with no shared steps, hand-over or report. This repository
makes it a process: a planner composes the steps for the task from skills by role, each skill writes a standard
record, and the process ends in one report of a standard shape. Why and how:
[docs/product/vision.md](docs/product/vision.md).

The skills exist today and are the catalogue of steps: scripts do the counting, Claude tags every claim it did not
count, and each skill run ends in one self-contained web page you can read and share (or a Markdown note with the
page beside it). The step record has its schema and check, and the report its renderer; the planner
(`/workflows:plan <task>`) and the runner carry a first process template, the architecture assessment, from an
approved plan through its steps, and its ten steps write a step record instead of a page, run in a process or alone;
the executor skills `fix`, `implement`, `write-tests`, `write-docs` and `upgrade-deps` write a bug's fix, a task
ticket, the first tests, accepted documents or one dependency upgrade wave on a run branch of their own (in the
`bugfix`, `deliver-feature`, `document-repo`, `plan-feature` and `plan-epic` processes), and the other executors and
the move of the remaining skills to records are planned; the [roadmap](docs/roadmap.md) says in which
order.

| Pack | For | Skills |
|---|---|---|
| [software-engineering](docs/product/features/software-engineering.md) | software engineers | codebase-map, impact, bug-hunt, test-gap, dependency-audit, code-audit, security-audit, threat-model, change-review, docs-draft, incident-triage, postmortem, feature-spec, ticket-split, estimate, release, fix, write-docs, upgrade-deps |
| [ai-architect](docs/product/features/ai-architect.md) | AI solutions architects | ai-pattern, ai-stack, ai-architecture, ai-review |
| [ai-engineering](docs/product/features/ai-engineering.md) | AI engineers who run an LLM feature | llm-eval, error-analysis, retrieval-tune, trace-review |
| [data-architect](docs/product/features/data-architect.md) | data architects | data-platform, data-model, data-map, data-review |
| [data-engineer](docs/product/features/data-engineer.md) | data engineers who run a platform | source-profile, source-contract, pipeline-incident, data-quality, data-cost, data-migration, data-product |
| [software-architect](docs/product/features/software-architect.md) | software architects | arch-style, arch-c4, arch-review, arch-evolve |
| [cloud-architect](docs/product/features/cloud-architect.md) | cloud architects | cloud-map, cloud-design, cloud-review |
| [solutions-architect](docs/product/features/solutions-architect.md) | solutions architects, who join the specialists' work | solution-brief, solution-blueprint |
| [data-analyst](docs/product/features/data-analyst.md) | data analysts | metric-spec, number-moved, number-reconcile, report-review |
| [data-scientist](docs/product/features/data-scientist.md) | data scientists | ds-frame, ds-explore, ds-dataset, ds-evaluate, ds-experiment |
| [workflows](docs/product/features/workflows.md) | teams running a process over the skills above: the planner, the runner and the process templates (twelve so far, picked by the planner's rules), and seven fixed chains | plan, run, take-over, ship-change, incident-run, data-incident, new-solution, platform-month, model-build |

Every pack and tool with its status, and where each lives in the code: the
[feature catalogue](docs/product/features/README.md). What comes next: [docs/roadmap.md](docs/roadmap.md).

## Try it

You need Claude Code, `git` and Python 3.11 or newer. The scripts use the standard library only. Inside Claude Code:

```text
/plugin marketplace add ManSe404/claude-role-skills
/plugin install software-engineering@claude-role-skills
```

Then, in a repository you do not know, `/software-engineering:codebase-map`. Claude also picks a skill by itself when
your request matches its description. The page goes outside your repository, to `$CLAUDE_PAGES_DIR/<repo>/`, or
`~/claude-pages/<repo>/` when the variable is not set.

The architecture page is the one to try first: click a component, press Play on a flow, switch
between the routed workflow and agentic RAG, turn on the trust view.
[`ai-architecture/references/example-record.json`](plugins/ai-architect/skills/ai-architecture/references/example-record.json)
is the record its report draws.

Each `SKILL.md` says its job, its input, its steps, its output, what it reads, what it writes and
what it never does. Read a skill before you use it. None of them changes your code unless you say
yes; bug-hunt and test-gap write tests and fixes only after that yes.

Every pack, and copying the skills into one project: [docs/guides/setup.md](docs/guides/setup.md).

## Documentation

Start at [docs/README.md](docs/README.md): the vision, the [glossary](docs/product/glossary.md) (family, level,
process, step record, gate), the [feature catalogue](docs/product/features/README.md) and what each pack does, the
roadmap, how it is built (packs, shared files, the page renderer, the guard hooks, the evals, and the
[process model](docs/diagrams/flow-process-run.md)), the decisions behind it, the list of every skill, and the guides
for development and testing. Rules for agents working here are in [CLAUDE.md](CLAUDE.md).

## License

MIT, see [LICENSE](LICENSE). Notices for the page design and the fonts are in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Everything
in the fixtures and the example pages is fictional, except the public Azure and AWS list prices saved in
`fixtures/acme-cloud` and `fixtures/acme-cloud-aws`; the Google Cloud price answers in `fixtures/acme-cloud-gcp` are
made up.
