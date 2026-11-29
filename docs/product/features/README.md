# Feature catalogue

Everything the repository offers, in one table: the ten packs and their skills, what every skill shares, what a
project that uses the skills gets, and the tools for working on the repository. Each pack's page says what each of
its skills is for and writes; this page does not repeat it.

| Feature | What you can do | Status | Where in code | Doc |
|---|---|---|---|---|
| **Packs** | | | | |
| software-engineering | map an unknown repository, find what a change reaches, trace a failure to its cause, pick the tests to write first, audit dependencies and code, review a change, draft documents from the code, triage an incident and write the postmortem (codebase-map, impact, bug-hunt, test-gap, dependency-audit, code-audit, change-review, docs-draft, incident-triage, postmortem) | shipped; an orchestrator and connectors are planned | `plugins/software-engineering/` | [software-engineering.md](software-engineering.md) |
| ai-architect | decide what an AI solution should be, pick and price its stack, draw it as an interactive page, review one that exists (ai-pattern, ai-stack, ai-architecture, ai-review) | shipped | `plugins/ai-architect/` | [ai-architect.md](ai-architect.md) |
| data-architect | decide and size a data platform, model a subject area, map what exists from its code, review it (data-platform, data-model, data-map, data-review) | shipped | `plugins/data-architect/` | [data-architect.md](data-architect.md) |
| data-engineer | profile a new source, write or check its contract, trace a failed run, summarise the checks, break down the cost, plan a migration, write a served table's consumer guide (source-profile, source-contract, pipeline-incident, data-quality, data-cost, data-migration, data-product) | shipped | `plugins/data-engineer/` | [data-engineer.md](data-engineer.md) |
| software-architect | decide a system's shape, draw it in C4, review a design before it is built, plan the way to a target in safe steps (arch-style, arch-c4, arch-review, arch-evolve) | shipped | `plugins/software-architect/` | [software-architect.md](software-architect.md) |
| cloud-architect | draw cloud infrastructure from its code, compare a design across options or clouds with list prices, review it against the provider's Well-Architected pillars (cloud-map, cloud-design, cloud-review) | shipped for Azure and AWS; Google Cloud is planned | `plugins/cloud-architect/`, `shared/cloud/` | [cloud-architect.md](cloud-architect.md) |
| solutions-architect | frame a brief that spans several areas and say which specialist skills to run, in which order, with shared facts, then join their pages into one solution with every conflict named (solution-brief, solution-blueprint); installs the four specialist packs | shipped | `plugins/solutions-architect/` | [solutions-architect.md](solutions-architect.md) |
| data-analyst | write the one definition of a metric, explain why a number moved, account for the gap between two numbers, check a report's counting (metric-spec, number-moved, number-reconcile, report-review) | shipped | `plugins/data-analyst/` | [data-analyst.md](data-analyst.md) |
| data-scientist | decide whether a model is worth building, explore a target, audit a training set for leakage, compare models so noise is called noise, size or read an A/B test (ds-frame, ds-explore, ds-dataset, ds-evaluate, ds-experiment) | shipped | `plugins/data-scientist/` | [data-scientist.md](data-scientist.md) |
| workflows | run a process as one chain of the skills above, resuming where it stopped and ending in one page (take-over, ship-change, incident-run, data-incident, new-solution, platform-month, model-build); installs every other pack | partial: the chains run, but the open items of six steps do not reach the chain page (see below) | `plugins/workflows/`, `shared/chain_status.py` | [workflows.md](workflows.md) |
| **What every skill shares** | | | | |
| The page | get one self-contained HTML page per run, with its JSON beside it; a text-only skill writes a Markdown note first (`--md`); refresh an index of a pages folder, its runs included (`--index`); write a set of pages with one header (`--site`); validate a page without writing it (`--check`), against a JSON Schema and the page's archetype (`decision`, `map`, `review`, `incident`, `chain`, `report`) | shipped | `shared/render_page.py`, copied into every skill | [page-format.md](../../../shared/page-format.md), [design/page-design.md](../../design/page-design.md), [ADR 0009](../../adr/0009-pages-declare-an-archetype-checked-against-a-schema.md) |
| The guard | have Claude Code ask before a skill changes anything or goes online, and keep personal data out of what the data skills read and write, during the turn that invoked the skill | shipped | `shared/guard.py`, the `hooks:` block of every `SKILL.md` | [architecture/crosscutting.md](../../architecture/crosscutting.md) |
| Pages that join | let a later skill read an earlier page's `facts` instead of its prose: `solution-blueprint` joins the specialists' pages, a workflow step reads the previous step's | partial: seven skills write no `facts` yet | `facts` in each skill's page JSON, `plugins/solutions-architect/skills/solution-blueprint/scripts/join_facts.py`, `shared/chain_status.py` | [architecture/data.md](../../architecture/data.md#the-page-and-its-json) |
| **For a project that uses the skills** | | | | |
| Install | install one pack, or all of them through `workflows`, from the marketplace; or copy the skills into one project | shipped | `.claude-plugin/marketplace.json`, `plugins/*/.claude-plugin/plugin.json` | [guides/setup.md](../../guides/setup.md) |
| Repository profile | describe once how a repository works (git flow, languages, coding standard, tracker with its names for the levels and its write lock, gates): a named profile in your configuration picked by the git remote, and a `.claude/process.toml` where one repository departs; print the merged profile with the layer that set each field, or check one profile file | partial: the loader, the default, the schema and an example exist; no skill reads the profile yet | `shared/profile.py`, `shared/profile-default.toml`, `shared/profile-schema.json`, `shared/profiles/example.toml` | [guides/setup.md](../../guides/setup.md#the-repository-profile), [ADR 0018](../../adr/0018-the-repository-profile.md) |
| Run worktree | give a run that changes code its own git worktree and branch `run/<run-id>` outside the repositories, from the profile's target branch; see how far it is ahead of or behind the base and what is not committed; remove it when the run closes, keeping the branch until it is merged | partial: the helper exists; no executor skill uses it yet | `shared/worktree.py` | [reference/configuration.md](../../reference/configuration.md), [ADR 0019](../../adr/0019-run-folder-and-worktree-layout.md) |
| Tracker writer | write an approved plan of epics, features and tasks to GitHub issues (the level's label, your labels, sub-issues) or Azure DevOps (the profile's work item types, tags, parent links); see the exact calls first; finish a broken write by running it again, without duplicates; get each link back in the item file's Plan table | partial: the script exists and is tested against fake `gh` and `az`; no process calls it yet, and nothing is written while the profile's `tracker.write` is `locked` | `shared/tracker.py`, `shared/work-items-schema.json` | [reference/cli.md](../../reference/cli.md#trackerpy), [ADR 0021](../../adr/0021-the-tracker-writer.md), [ADR 0025](../../adr/0025-tracker-item-types-in-the-profile.md) |
| Role starters | copy a CLAUDE.md starter that sets how Claude works with one role's skills (nine roles; none for `workflows`) | shipped | `roles/` | [guides/setup.md](../../guides/setup.md#a-claudemd-for-your-project) |
| **For working on the repository** | | | | |
| Shared-file sync | edit a shared script once and copy it into every skill that names it; `--check` fails CI when a copy differs | shipped | `tools/sync_shared.py` | [guides/development.md](../../guides/development.md#changing-a-shared-file) |
| Fixtures | build one of twelve made-up projects with planted problems, and its git history, into an empty folder | shipped | `fixtures/build_fixture.py`, `fixtures/acme-*/` | [reference/codebase.md](../../reference/codebase.md#fixtures) |
| Eval cases | run a pack's cases with `claude plugin eval` on a built fixture (64 cases, at least one per skill; they cost money) | shipped; no documented command for the `workflows` cases | `plugins/*/evals/` | [guides/testing.md](../../guides/testing.md#evals) |
| Eval summary | sum up the results of an eval run into one Markdown table, pack by pack and case by case | shipped | `tools/eval_table.py` | [guides/testing.md](../../guides/testing.md#summing-up-the-results) |
| Selection check | load every pack at once and see which skill Claude picks for each of the prompts in `tools/selection_cases.json` (real model calls); the results go to the pages folder, never the working tree | shipped | `tools/selection_check.py` | [guides/testing.md](../../guides/testing.md#selection-check) |
| Skills reference | regenerate the list of every pack and skill from the manifests and the `SKILL.md` files; `--check` fails `make lint` and the tests while the file is stale | shipped | `tools/skills_reference.py` | [reference/skills.md](../../reference/skills.md) |
| **Planned** | | | | |
| Planner | plan the children of a decision on every level, and pick the process template for a task, rules first and the model second | planned: the planning step comes with the first processes, the choice of process once three are in the catalogue | | [roadmap.md](../../roadmap.md#phase-4-two-more-processes-then-the-planners-choice), [ADR 0015](../../adr/0015-the-planner-starts-from-templates.md) |
| Step record | have every step write one JSON record in a fixed schema to a run folder outside the repository, so the next step, another session or a person can take over; check a record, a plan or a `run.json`; make a run folder, add each record to it, see where a run stands, close it, list a repository's runs | partial: the schema, its check and the run folder exist; no skill writes records yet (phase 2) | `shared/record-schema.json`, `shared/record_check.py`, `shared/run_folder.py`, `shared/chain_status.py --run` | [record-format.md](../../../shared/record-format.md), [roadmap.md](../../roadmap.md#phase-1-foundations), [ADR 0012](../../adr/0012-step-records-in-a-run-folder.md), [ADR 0019](../../adr/0019-run-folder-and-worktree-layout.md) |
| Gates | run a repository's own checks (the profile's `gates.commands`, by default `make lint`, `make typecheck`, `make test`) and get each one's exit code, duration and output tail in the shape a record keeps; stop with what is missing when a target is absent or runs nothing; count consecutive failures in the run folder, `blocked` at three | partial: the script exists; no runner calls it yet (phase 2) | `shared/gates.py` | [roadmap.md](../../roadmap.md#phase-1-foundations), [ADR 0017](../../adr/0017-gates-approvals-and-evals.md) |
| Report renderer | get one report per run, rendered from its records: a base per family, sections per level, each skill's section template and sections for what happened (changes, conflicts, decisions and security, a short postmortem), always opening with the problem and the approach, in Markdown and, at the architecture and epic level or on request, HTML; a line with the link for the person's notes | partial: the script and the templates exist; no runner calls it yet (phase 2), a rollback opens no Problem section, and the epic, feature and task levels have no sections of their own | `shared/report.py`, `shared/report-templates.json`, drawn by `shared/render_page.py` | [record-format.md](../../../shared/record-format.md#the-report), [design/page-design.md](../../design/page-design.md#the-report-of-a-run), [ADR 0014](../../adr/0014-reports-are-rendered-from-records.md), [ADR 0022](../../adr/0022-one-runner-and-one-report-per-run.md) |
| Process: architecture assessment | assess an existing system and get one report with services, development and security sections, plus data, cloud or AI when it has them; the pilot, reworking `take-over` | planned | | [roadmap.md](../../roadmap.md#phase-2-pilot-architecture-assessment) |
| Executor skills | have a process write the fix, the code, the tests or the documents on a run branch in a worktree, behind gates (fix, implement, write-tests, write-docs, upgrade-deps, iac-change) | planned | | [roadmap.md](../../roadmap.md#phase-5-the-rest-of-the-catalogue), [ADR 0013](../../adr/0013-executor-skills-change-code-only-on-a-run-branch.md) |
| Google Cloud | the cloud skills on a third provider: one `shared/cloud/` pair of files | planned | | [roadmap.md](../../roadmap.md) |
| Workflows, ways 2 and 3 | the same chains as Claude Code `Workflow` scripts, and Mission Control missions as the "done" layer | planned | | [roadmap/workflows.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md#three-ways-to-run-them) |
| engineering-lead, connectors | an orchestrator over software-engineering, then connectors that read first and post last | planned | | [roadmap/engineering-pack-v2.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md#phase-2-engineering-lead-the-orchestrator) |
| ai-engineering | a pack for LLM evals, error analysis, retrieval tuning and trace review | planned, not in detail | | [roadmap.md](../../roadmap.md) |

## Packs

Each pack is one Claude Code plugin with its own manifest and version, installed as `PACK@claude-role-skills` and
called as `/PACK:SKILL`. Every skill in it has a `SKILL.md` in the fixed sections, its own scripts or copies of the
shared ones, an example page made by running it on a fixture, at least one eval case and tests for its scripts. Each
pack's page lists what each skill is for and what it writes; the scripts and the guard of every skill are in
[reference/skills.md](../../reference/skills.md). `solutions-architect` and `workflows` declare `dependencies`, so
installing them installs the packs they build on.

`workflows` is partial because of the hand-over. `chain_status.py` takes a step's open items only from its page's
`facts.open`, and `codebase-map`, `impact`, `bug-hunt`, `test-gap`, `dependency-audit` and `code-audit` write no
`facts`. So the "still open" list of `take-over`, `ship-change` and `incident-run` holds those steps' open high
findings but none of their open questions. Adding `facts` to those skills is on the [roadmap](../../roadmap.md).

## What every skill shares

The renderer, the page format, the fonts and the guard are copied into every skill, because an installed plugin has
nothing outside its own folder. A page is JSON that `render_page.py` validates and draws, so every page has the same
layout and fetches nothing. Every skill names its page's archetype in SKILL.md (17 review, 11 decision, 8 map,
7 chain, 4 report, 3 incident; the list is in [reference/skills.md](../../reference/skills.md)) and runs
`render_page.py --check` before the page is done, so pages of one kind have the same structure. The guard runs as a hook only while the skill's turn lasts and steps aside after the
person's next message. `facts` is the part of a page meant for other skills rather than for people; `ai-review` is
the seventh skill without it.

## For a project that uses the skills

The packs install from this repository as a marketplace. `roles/` holds one CLAUDE.md starter per role, to copy into a
project and adapt; `workflows` has none, because its skills only chain the others. The repository profile, the run
worktree and the tracker writer are the parts of the process system a project meets first; the tracker writer writes
only a plan a person approved, and only once that project's profile sets `tracker.write = "approved"`.

## For working on the repository

Shared scripts live in `shared/` and reach the skills only through `tools/sync_shared.py`. The fixtures back the
scripts' tests, the example pages and the evals. The evals and the selection check start real Claude sessions and are
run by hand; their results are kept outside the repository.
