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
[diagrams/process-model.md](diagrams/process-model.md).

The role packs stay as they are. They are the catalogue of steps, and one role gives steps to several families.

## Packs

| Pack | Status | Plan |
|---|---|---|
| [software-engineering](product/features/software-engineering.md) | built: the first round, and phase 1 of the second round (change-review, docs-draft, incident-triage, postmortem, the security and performance rules of code-audit); phases 2 and 3 are plans | [engineering-pack-v2.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md), [code-audit.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/code-audit.md) |
| [ai-architect](product/features/ai-architect.md) | built | [ai-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/ai-architect.md) |
| [data-architect](product/features/data-architect.md) | built | [data-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-architect.md) |
| [software-architect](product/features/software-architect.md) | built | [software-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/software-architect.md) |
| [cloud-architect](product/features/cloud-architect.md) | built for Azure and AWS; Google Cloud is a plan | [cloud-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/cloud-architect.md) |
| [solutions-architect](product/features/solutions-architect.md) | built | [solutions-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/solutions-architect.md) |
| [data-engineer](product/features/data-engineer.md) | built | [data-engineer.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-engineer.md) |
| [data-analyst](product/features/data-analyst.md) | built | [data-analyst.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-analyst.md) |
| [data-scientist](product/features/data-scientist.md) | built | [data-scientist.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-scientist.md) |
| [workflows](product/features/workflows.md) | built as one workflow skill per process (the first of three ways in its plan); the hand-over of open items is partial (phase 2, item 2); the other two ways are plans; becomes the home of the process system | [workflows.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md) |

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
   `shared/record-format.md` describes them; an example run folder is in `tests/data/runs/`. No skill writes records
   yet (phase 2) ([ADR 0012](adr/0012-step-records-in-a-run-folder.md)).
2. **Run id and run folder.** Done: `shared/run_folder.py` makes a run folder (`new`), checks and adds each record
   (`add`), says where a run stands (`status`), closes it (`close`) and lists a repository's runs (`list`);
   `chain_status.py --run` reads a run folder's records instead of pages
   ([ADR 0012](adr/0012-step-records-in-a-run-folder.md), [ADR 0019](adr/0019-run-folder-and-worktree-layout.md)).
   No skill names it yet. Open: how an approved plan replaces the plan that waited for approval, since `add` refuses
   step 00 a second time.
3. **Report renderer.** Planned. Renders one report from a run's records: a base per family, sections per level, and
   situational sections chosen from what the records hold, always opening with the problem and the approach. The
   model adds only the summary; the output is Markdown and one line for the person's notes, and an HTML page for a
   run at the architecture or epic level or when the person asks ([ADR 0022](adr/0022-one-runner-and-one-report-per-run.md)).
   Each skill's Output section becomes its section template, used alone for a run of that one skill and as a chapter
   in a process report. The six page archetypes become report templates; the layout follows the reference pages, the
   colours stay the hive design.
   The folder index (`--index`) lists a run by its `run.json` and links its `report.html`; today it lists only page
   JSON with `skill` and `sections`, so it shows no run.
   Touches `shared/render_page.py`, `shared/page-schema.json`, `shared/page-archetypes.json`,
   [design/page-design.md](design/page-design.md) ([ADR 0014](adr/0014-reports-are-rendered-from-records.md),
   [ADR 0019](adr/0019-run-folder-and-worktree-layout.md)).
4. **Gate script.** Done: `shared/gates.py` runs the profile's gate commands (by default `make lint`, `make typecheck`,
   `make test`) without a shell and with a timeout each, stops with exit 4 and what is missing when a target is absent
   or runs nothing, prints each gate in the shape of a record's `work.tests`, and counts consecutive failures in the run
   folder's `gates.json` (three in a row: `blocked`). No runner calls it yet (phase 2)
   ([ADR 0017](adr/0017-gates-approvals-and-evals.md)).
5. **Worktree helper.** Done: `shared/worktree.py` (`create`, `status`, `remove`, `list`) makes one git worktree per
   run, `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>/` on the branch `run/<run-id>`, refuses a place inside a repository or
   beside it, and removes it when the run closes while the records stay; no skill names it yet
   ([ADR 0013](adr/0013-executor-skills-change-code-only-on-a-run-branch.md),
   [ADR 0019](adr/0019-run-folder-and-worktree-layout.md)).
6. **What the archetypes recommend.** Open. `render_page.py --check` warns where a page holds less than its kind
   asks: the review pages of `ai-review`, `bug-hunt`, `code-audit`, `dependency-audit`, `impact` and `test-gap` have no
   `facts.open` (the same gap as phase 2, item 2), `codebase-map` has no `facts.components`, and the decision pages of
   `ai-stack`, `metric-spec`, `data-migration`, `ds-experiment` and `arch-evolve` have no `decision` block. Touches
   those skills' Output sections and examples ([ADR 0009](adr/0009-pages-declare-an-archetype-checked-against-a-schema.md)).
   With item 3 the archetypes become report templates, so these gaps move to the records of those skills.
7. **The guard asks before `gh`.** Open. `change-review` takes a PR number "when `gh` is available (fetching it goes
   online, so the guard asks)", but `gh` is not in `NETWORK_COMMANDS` in `shared/guard.py`, so `gh pr diff 123` runs
   without a prompt during the skill's turn. Touches `shared/guard.py`, `tests/test_guard.py`, the sync, a patch
   version of every pack. Open: whether every `gh` call asks, or only the ones that reach the network.
8. **A test that `reference/skills.md` is current.** Open. The generator lives at the end of the file and nothing
   runs it in CI; the file still said software-engineering 0.4.4 after two pull requests had moved it to 0.4.6.
   Touches `tools/` (the generator as a tool), `tests/`, [guides/development.md](guides/development.md).
9. **The selection check writes outside the repository by default.** Open. `tools/selection_check.py` defaults
   `--out` to `selection-results` in the current folder, which `.gitignore` does not list, so a run from the root
   leaves results and costs in the working tree for the next `git add`. Touches `tools/selection_check.py` or
   `.gitignore`.
10. **Small fixes.** The `cloud-architect` `plugin.json` description still ends in "Azure first" although AWS is
    built. Eleven of the fourteen shared scripts lack the "Single source ... never edit a copy" line that
    `render_page.py`, `chain_status.py` and `ai_inventory.py` carry. `pyproject.toml` leaves
    `plugins/workflows/skills` out of mypy (it holds only shared copies today). The copy command in
    [guides/setup.md](guides/setup.md) leaves out the workflow skills, and whether they are meant to be copied is not
    stated.
11. **The base set of documents.** Open. Every repository with `docs/` has the same folders and files; what does not
    apply holds one line saying so and why. Missing here: `product/users-and-problems.md`,
    `architecture/building-blocks.md`, `runtime.md`, `data.md`, `deployment.md`, `risks.md`, `reference/services/`,
    `api.md`, `configuration.md`, `data-model.md`, `cli.md`, `guides/release.md` and `operations/`. Touches `docs/`
    and `docs/README.md`.
12. **Repository profile.** Done: `shared/profile.py` merges `shared/profile-default.toml`, the named profile in
    `$CLAUDE_PROCESS_DIR` that the git remote picks, and the repository's `.claude/process.toml`, checks the result
    against `shared/profile-schema.json` and prints it with the layer that set each field; `shared/profiles/example.toml`
    is the example ([ADR 0018](adr/0018-the-repository-profile.md)). No skill reads it yet. Open:
    [ADR 0021](adr/0021-the-tracker-writer.md) takes the Azure DevOps work item type names from the profile, but the
    fields ADR 0018 fixes have none for them.

### Phase 2: pilot, architecture assessment

The first process built end to end on the new model, to prove that reports come out to the standard: an assessment
on the architecture level, reworking `take-over`. Its report has sections for services, development, security, and
data, cloud or AI when the repository has them. Security comes from the existing skills (`dependency-audit` and the
security rules of `code-audit`), and the report says what they do not cover: a security review of the code and a
threat model. It is tried on a fixture and on two real repositories, one personal and one from work, read only. Done
when its eval passes three runs out of three and the process enters the catalogue.

0. **The runner and the first template.** Planned. The skill `run` in `workflows` carries out an approved plan:
   it calls the steps, hands each the records before it, runs the gates, waits for approvals and renders the report;
   it never plans. Each step works in its own subagent with a clean context, and independent steps run in parallel
   ([ADR 0023](adr/0023-each-step-runs-in-its-own-subagent.md)). Work enters through `/workflows:plan <task>`; a
   `UserPromptSubmit` hook in the pack nudges a plain request toward it, and `tools/selection_cases.json` gets Serbian
   and short requests with the planner as the expected skill ([ADR 0024](adr/0024-how-work-enters-the-process-system.md)). The architecture assessment is the first process template, a data file in `workflows`; `take-over`
   stays a skill until this template replaces it. Touches `plugins/workflows/`, `shared/`, `tests/`
   ([ADR 0022](adr/0022-one-runner-and-one-report-per-run.md), [ADR 0015](adr/0015-the-planner-starts-from-templates.md)).
1. **The pilot's steps write records.** Planned. `codebase-map`, `arch-c4`, `code-audit`, `dependency-audit`,
   `test-gap` and, when the repository has them, `data-review`, `cloud-review` and `ai-review` move from pages to
   records when the pilot takes them in ([ADR 0010](adr/0010-processes-compose-skills-skills-write-records.md)).
2. **`facts` on the pages a workflow reads.** Partly done: `incident-triage`, `docs-draft` and `postmortem` write
   `facts`, and `change-review`'s example page has it although its `SKILL.md` does not ask for it. Still missing on
   `codebase-map`, `impact`, `bug-hunt`, `test-gap`, `dependency-audit` and `code-audit` (and `ai-review`).
   `chain_status.py` takes a step's open items only from `facts.open`, so `take-over`, `ship-change` and
   `incident-run` show none of those steps' open questions. Touches each skill's `SKILL.md` Output section and
   `references/example.json`, and the pack versions. From the
   [workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md#what-the-skills-need-before-a-workflow-can-use-them).
   For the pilot's steps, item 1 replaces this: the record carries the open items.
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

1. **workflows, ways 2 and 3.** Plans: Claude Code `Workflow` scripts for the new solution and the take-over, and
   Mission Control missions as the "done" layer for ship-change and the incident. See the
   [workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md#three-ways-to-run-them).

### Phase 4: two more processes, then the planner's choice

Two more processes enter the catalogue; which two is open. Then the planner picks the process for a task, by rules
first; when they do not decide, the person chooses between two proposals. It needs at least three processes to choose
from, and the selection check measures it ([ADR 0015](adr/0015-the-planner-starts-from-templates.md),
[ADR 0020](adr/0020-levels-by-boundary-and-the-planners-choice.md)). The step that plans a level's children is part of every
process from the start.

1. **software-engineering, phase 2:** an `engineering-lead` orchestrator, started only when phase 1 has run on a real
   repository. **Phase 3:** connectors, reading first and posting last. See the
   [engineering plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md#phase-2-engineering-lead-the-orchestrator).
   The planner takes the orchestrator's place; the connectors stay a plan.
2. **The planner's rules.** Planned. Levels by the boundary a change crosses, templates by the kind of input and the
   level; when no rule or two rules match, two proposals with reason and cost and the person chooses. Rules tested on
   examples. Touches the `workflows` pack, `tools/selection_check.py`, `tests/`
   ([ADR 0020](adr/0020-levels-by-boundary-and-the-planners-choice.md)).
3. **The tracker writer.** Planned. `tracker.py plan|apply` writes the approved plan of work items through `gh api`
   (issues, labels, sub-issues) or `az`, writes the ids back into the item file, and is tested with fake `gh` and `az`
   and no network. Touches `shared/`, `tests/` ([ADR 0021](adr/0021-the-tracker-writer.md)).

### Phase 5: the rest of the catalogue

1. **Assessment and planning skills:** `security-audit`, `threat-model`, `feature-spec`, `ticket-split`,
   `estimate`, `release`. Planned.
2. **Executor skills:** `fix`, `implement`, `write-tests`, `write-docs`, `upgrade-deps`, `iac-change`. Planned
   ([ADR 0013](adr/0013-executor-skills-change-code-only-on-a-run-branch.md)).
3. **ai-engineering:** a later pack for LLM evals, error analysis, retrieval tuning and trace review, named in the
   [ai-architect plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/ai-architect.md) and
   the [architect packs plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/architect-packs.md);
   not planned in detail.
4. **cloud-architect, Google Cloud:** a provider is one pair of files in `shared/cloud/`; its price API needs a key.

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
([ADR 0020](adr/0020-levels-by-boundary-and-the-planners-choice.md)), and how work items are written to a tracker
([ADR 0021](adr/0021-the-tracker-writer.md)). The pilot runs on a fixture, a personal repository and one from work,
read only (phase 2).

Still open:

- the code skeletons for a data platform and for infrastructure as code.
