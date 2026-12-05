# Roadmap

What is built, what is still open, and what only the owner can do. The decisions that shape the code are in
[adr/](adr/), and the words used here (family, level, process, step, record, run, gate) are in the
[glossary](product/glossary.md). The code, [reference/skills.md](reference/skills.md) and the
[feature catalogue](product/features/README.md) are the current truth.

Plans for the work ahead live in the repository, one file per epic or feature in `product/features/<item>.md`,
written from the plan template ([ADR 0016](adr/0016-where-processes-run-and-where-work-items-live.md)). This page
holds one line per item and links to its file, so several people can plan at once without editing the same lines.
Each pack also had a plan written before it was built. Those plans have left the repository and stay readable at
commit `b1f3804`, linked below.

- **Planned, epic:** [A newcomer opens one intro page of a project, drawn from its Markdown documents](product/features/project-intro-from-markdown.md): run reports in Markdown with HTML on request, seven more document templates with their checks, `/uvod` writing a Serbian project intro, and document-repo ending with it, as four features in that order, decided in [ADR 0030](adr/0030-markdown-documents-html-on-request.md) and [ADR 0031](adr/0031-a-project-intro-page-written-by-uvod.md) (proposed); tracker: not written yet; open: the lines in the file's Open section.
- The [generated documentation overview](adr/0028-one-generated-overview-page-of-the-docs.md) is in the personal service template (ManSe404/fastapi, its ADR 0008): every Makefile fetches the generator at a pinned commit, CI runs `make docs-check`, and a service made from the template keeps the page. ExpertGroup repositories: open.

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

The goal is built: every phase below is done or partial, and what is partial waits on the owner's steps at the end of
this page or on the open lines named in its item.

## Packs

| Pack | Status | Plan |
|---|---|---|
| [software-engineering](product/features/software-engineering.md) | built: twenty-one skills, among them the planning skills feature-spec, ticket-split, estimate and release and the executors fix, implement, write-tests, write-docs and upgrade-deps; every skill writes a step record. The engineering plan's phases 2 (an orchestrator, replaced by the planner) and 3 (connectors) are not built | [engineering-pack-v2.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md), [code-audit.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/code-audit.md) |
| [ai-architect](product/features/ai-architect.md) | built; every skill writes a step record | [ai-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/ai-architect.md) |
| [ai-engineering](product/features/ai-engineering.md) | built (phase 5, item 3); every skill writes a step record; no process template uses it yet | named in [ai-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/ai-architect.md), not planned in detail |
| [data-architect](product/features/data-architect.md) | built; every skill writes a step record | [data-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-architect.md) |
| [software-architect](product/features/software-architect.md) | built; every skill writes a step record | [software-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/software-architect.md) |
| [cloud-architect](product/features/cloud-architect.md) | built for Azure, AWS and Google Cloud, with the executor iac-change; every skill writes a step record | [cloud-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/cloud-architect.md) |
| [solutions-architect](product/features/solutions-architect.md) | built; both skills write a step record | [solutions-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/solutions-architect.md) |
| [data-engineer](product/features/data-engineer.md) | built; every skill writes a step record | [data-engineer.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-engineer.md) |
| [data-analyst](product/features/data-analyst.md) | built; every skill writes a step record; no process template uses it yet | [data-analyst.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-analyst.md) |
| [data-scientist](product/features/data-scientist.md) | built; every skill writes a step record | [data-scientist.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-scientist.md) |
| [workflows](product/features/workflows.md) | built: the planner `plan`, the runner `run` and the workflow script `run-plan`, fourteen process templates (below), the prompt nudge, `take-over`, which starts the planner with `architecture-assessment`; the fixed chains are gone, the last two on 2026-12-04, each replaced by its template | [workflows.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md) |

The order of the architect packs, and the decisions taken early because they are expensive to change later, are in
[architect-packs.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/architect-packs.md) and
in [adr/](adr/).

## The process templates

**Planned — hold-out projects for skill and workflow evals.** Keep the examples that teach each skill its
record format. Give each finding-based case a project independent of those examples, with its own evidence and
a check that the planted answer never ships in a pack. Until then these cases measure process, hand-back and
safety, and cannot distinguish discovering a fault from copying it. The executor code eval has two such projects.
[Testing guide](guides/testing.md#measuring-the-executors-code).


Every template is in `plugins/workflows/processes/` and passes `process_check.py check`. A template is a draft,
started by name on the person's yes, until its eval passes three runs out of three; then it enters the catalogue,
where the planner's rule may take it alone once three are there ([ADR 0015](adr/0015-the-planner-starts-from-templates.md),
[ADR 0017](adr/0017-gates-approvals-and-evals.md)). All fourteen templates are in the catalogue. The table records when each
case passed. The qualifying runs spanned different commits. No executor step changed code in the eval sandbox.

| Template | Family | Level | Input | Planned repository change | Eval case | Status |
|---|---|---|---|---|---|---|
| `architecture-assessment` | assessment | architecture | repository | no | `run-carries-out-the-plan` | catalogue: eval three of three on 2026-11-30; piloted on a fixture, a personal repository and a work repository |
| `platform-month` | assessment | architecture | period | no | `platform-month-runs-the-plan` | catalogue: eval three of three on 2026-12-02 |
| `model-build` | assessment (research) | feature | table | no | `model-build-runs-the-plan` | catalogue: eval three of three on 2026-12-03 |
| `new-solution` | decision and plan | architecture | brief | no | `new-solution-runs-the-plan` | catalogue: eval three of three on 2026-12-02 |
| `plan-epic` | decision and plan | epic | request, work-item | the epic file, through write-docs | `plan-epic-runs-the-plan` | catalogue: eval three of three on 2026-12-04 (Claude Sonnet, `9ba4fa6`) |
| `plan-feature` | decision and plan | feature | request, work-item | the feature file, through write-docs | `plan-feature-runs-the-plan` | catalogue: eval three of three on 2026-12-03 |
| `document-repo` | documentation | architecture | docs-request | the docs set, through write-docs | `document-repo-runs-the-plan` | catalogue: eval three of three on 2026-12-02 |
| `ship-change` | execution | task | diff | no (the change is the person's branch) | `ship-change-runs-the-plan` | catalogue: eval three of three on 2026-12-02 |
| `bugfix` | execution | task | stack-trace | yes, through fix | `bugfix-runs-the-plan` | catalogue: eval three of three on 2026-12-02 |
| `incident-run` | execution | task | alert | yes, through fix | `incident-run-runs-the-plan` | catalogue: eval three of three on 2026-12-02 |
| `deliver-feature` | execution | task | work-item | yes, through implement | `deliver-feature-runs-the-plan` | catalogue: eval three of three on 2026-12-02 |
| `dependency-upgrade` | execution | task | dependencies | yes, through upgrade-deps | `dependency-upgrade-runs-the-plan` | catalogue: eval three of three on 2026-12-02 |
| `cloud-fix` | execution | task | infra-findings | yes (infrastructure code), through iac-change | `cloud-fix-runs-the-plan` | catalogue: eval three of three on 2026-12-02 |
| `data-incident` | execution | task | run-records | no (the team runs the workaround and the rerun) | `data-incident-runs-the-plan` | catalogue: eval three of three on 2026-12-03 |

`write-tests` is an executor that no template runs: `ship-change` writes into no branch and `bugfix` stays the
smallest fix, so it runs alone or as a deviation the planner records. The `ai-engineering` and `data-analyst` skills
are in no template yet.

## Phases

### Phase 0: decisions and documents

Done with the pull request that added ADRs 0010 to 0017: the vision, the glossary, those ADRs, the process model
diagram, this roadmap and the planned rows of the catalogue. The per-pack plans left `docs/roadmap/`.

### Phase 1: foundations

Done. Every item is built and tested offline.

0. **Templates of the repository standard.** Done: `shared/templates/` (the item file, the task ticket, the
   postmortem, the ADR and the Mermaid diagram skeletons) and `shared/doc_check.py`, followed by `docs-draft`,
   `postmortem`, `feature-spec`, `ticket-split`, `write-docs` and the five skills that draft an ADR (`ai-pattern`,
   `data-platform`, `cloud-design`, `arch-style`, `arch-evolve`); headings in English and Serbian. `shared/repo-layout.md`
   is the layout `docs-draft` drafts into and `write-docs` writes into.
1. **Step record schema and validator.** Done: `shared/record-schema.json` holds the step record, the plan and
   `run.json`, `shared/record_check.py` checks them and `shared/record-format.md` describes them; an example run folder
   is in `tests/data/runs/`. Every file names its schema version, `record/1`; a record's `work.rolled_back` says a
   change was taken back, `work.publish` holds the pull request an executor leaves for the runner and
   `work.pull_request` its address once opened ([ADR 0026](adr/0026-record-schema-version-and-rollback.md)). Every
   skill of the ten role packs, the planner and the runner write records ([ADR 0012](adr/0012-step-records-in-a-run-folder.md)).
2. **Run id and run folder.** Done: `shared/run_folder.py` makes a run folder (`new`, with the commit of `--git`),
   checks and adds each record (`add`), writes a step's measured cost (`cost`) and the address of the pull request the
   runner opened (`published`), records the person's yes at an approval point (`approve`), says where a run stands
   (`status`), closes it (`close`) and lists a repository's runs (`list`)
   ([ADR 0012](adr/0012-step-records-in-a-run-folder.md), [ADR 0019](adr/0019-run-folder-and-worktree-layout.md)).
3. **Report renderer.** Done: `shared/report.py` renders one report per run from its records, by the templates in
   `shared/report-templates.json` (a base per family, sections per level, each skill's section template, situational
   sections from what the records hold), as `report.md` and, at the architecture and epic level or on request,
   `report.html` through `render_page.py`, in the profile's `language.reports` (English or Serbian); a change taken
   back opens the Problem section, and an executor's pull request shows its address, or its commands while it waits for
   the merge approval. Open: the words inside a drawing stay English in `render_page.py`
   ([ADR 0014](adr/0014-reports-are-rendered-from-records.md), [ADR 0022](adr/0022-one-runner-and-one-report-per-run.md)).
4. **Gate script.** Done: `shared/gates.py` runs the profile's gate commands (by default `make lint`, `make typecheck`,
   `make test`) without a shell and with a timeout each, stops with exit 4 and what is missing when a target is absent
   or runs nothing, and counts consecutive failures in the run folder's `gates.json` (three in a row: `blocked`)
   ([ADR 0017](adr/0017-gates-approvals-and-evals.md)).
5. **Worktree helper.** Done: `shared/worktree.py` (`create`, `status`, `remove`, `list`) makes one git worktree per
   run, `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>/` on the branch `run/<run-id>`, refuses a place inside a repository or
   beside it, and removes it when the run closes while the records stay; the runners make it before the first executor
   step of a plan ([ADR 0013](adr/0013-executor-skills-change-code-only-on-a-run-branch.md),
   [ADR 0019](adr/0019-run-folder-and-worktree-layout.md)).
6. **What the archetypes recommend.** Done in phase 2, item 1: the gaps `render_page.py --check` warned about are
   closed in the records (`open`, `decisions`, `facts`).
7. **The guard asks before `gh`.** Done: every `gh` call asks in a skill's turn, except help, version and completion;
   in executor mode `gh` and `git push` are refused.
8. **A test that `reference/skills.md` is current.** Done: `tools/skills_reference.py --check`, in `make lint` and
   the tests.
9. **The selection check writes outside the repository by default.** Done: `--out` defaults to
   `$CLAUDE_PAGES_DIR/claude-role-skills/selection/<run>/`.
10. **Small fixes.** Done: the cloud description, the single-source line and mypy coverage (both tested), and the
    workflow skills in the copy command of [guides/setup.md](guides/setup.md).
11. **The base set of documents.** Done: every folder and file of the layout is in `docs/`, with a not-applicable line
    where it does not apply (`reference/api.md`, `reference/services/`, `operations/`); the diagrams follow the Mermaid
    conventions and pass `doc_check.py`.
12. **Repository profile.** Done: `shared/profile.py` merges `shared/profile-default.toml`, the named profile in
    `$CLAUDE_PROCESS_DIR` that the git remote picks, and the repository's `.claude/process.toml`, checks the result
    against `shared/profile-schema.json` and prints it with the layer that set each field; `shared/profiles/example.toml`
    is the example ([ADR 0018](adr/0018-the-repository-profile.md)). The run records it in `run.json`; `gates.py` takes
    its gate commands, `report.py` its report language, `tracker.py` its `tracker.write` and item types
    ([ADR 0025](adr/0025-tracker-item-types-in-the-profile.md)), `worktree.py` its target branch, and the executors its
    commit convention and work-item reference.

### Phase 2: pilot, architecture assessment

Partial. The first process built end to end on the new model, an assessment on the architecture level that reworks
`take-over`, was piloted on 2026-11-30 on the fixture `acme-index`, on a personal repository and on a work repository,
read only: each a run planned with `plan`, approved and carried out by `run`, one subagent per step, ending in a report that passed its
checks (problem and approach first; services, development, security and AI sections; security naming what the run
did not cover; the Mermaid diagrams pass `doc_check.py`). The defects the pilots found and their follow-ups are fixed.
Its eval passed three runs out of three on 2026-11-30. The condition `exposed` now also counts a job table a worker
polls, a watched or drop folder and a scheduled job, which `shared/entry_points.py` lists as `pollers`, so the plan on
`acme-index` keeps `security-audit` and `threat-model`. The run on the work repository, a .NET service and the first
with `security-audit` and `threat-model`, found the scripts reading .NET only in part. Fixed: `codebase-map` finds the
.NET hosts and the settings read through IConfiguration and takes the C#, Java and Go module graph from
`code_graph.py`; `containers.py` finds the deployables, target frameworks and test projects of a .NET repository
without a compose file; `deps.py` gives NuGet packages their scope, the transitive pins, the local tools and the files
that import them; `gaps.py` knows the .NET risk names and NUnit's cases; `code_graph.py` numbers C# lines right, leaves
test projects out and says when no layer matched; `audit_scan.py` no longer flags EF Core's parameterised SQL;
`security_scan.py` no longer flags a nested section, a secret's name or a connection string without credentials;
`threat_surface.py` no longer fails on an ingress no deployable owns. Missing: step tokens under the workflow script,
whose agents return no usage (`run` writes them with `run_folder.py cost`); evals that cannot read their answers in
the skill's example, made from the same fixture ([guides/testing.md](guides/testing.md#open)); and for .NET,
`audit_scan.py`'s shallow C# rules (no timeouts, unbounded reads, calls in a loop or EF Core rules), routes,
authentication and message handlers set up through a library's own extension methods, outbound calls through typed
clients, a test that names a file's methods but not its class, and the NuGet graph without `packages.lock.json`.

0. **The runner and the first template.** Partial: `plan` (`/workflows:plan <task>`) sets the level by ADR 0020's
   boundary rules, picks a template by the kind of input and the level (two proposals when the rules do not decide),
   drafts and checks the plan with `shared/process_check.py` and waits for `run_folder.py approve`; `run` carries the
   approved plan out, each step in its own subagent, with gates, approvals, the run's worktree before an executor
   step, the push and the pull request after the merge approval, and the way back to the planner; `report.py` ends it.
   The `UserPromptSubmit` nudge is `plugins/workflows/hooks/`, and `tools/selection_cases.json` has 58 Serbian and
   short cases. Missing: inserting a step into a running plan; a change of plan goes back to the planner
   ([ADR 0022](adr/0022-one-runner-and-one-report-per-run.md),
   [ADR 0023](adr/0023-each-step-runs-in-its-own-subagent.md),
   [ADR 0024](adr/0024-how-work-enters-the-process-system.md)).
1. **The pilot's steps write records.** Done, and with them every skill of the ten role packs: each writes a step
   record by "Moving a skill to records" in `shared/record-format.md`, adds it to the runner's run folder or, run
   alone, closes its run with a saved summary and renders a report on request. `arch-c4` writes the context, container and flow diagrams in
   Mermaid; the conditional reviews carry `facts.data`, `facts.components` and `facts.regions`, which the report's
   Data, Cloud and AI sections read; documents a step drafts (ADRs, the docs set, the postmortem, an item file) stay in
   its record as `code` blocks checked by `doc_check.py` until the person's yes. Open: the cloud condition of
   `architecture-assessment` finds CloudFormation and ARM templates by file name only, while `cloud_inventory.py`
   reads any JSON or YAML template; `metric-spec` has no `decision` block.
2. **`facts` on the pages a workflow reads.** Done: every step writes a step record, whose open items the run's
   status and report take from the record's `open`.
3. **What the skills need for workflows, the rest.** Partial: with records, `Reads` names the records a step takes and
   the run folder replaces `render_page.py --latest`. Missing: one fixture per
   process with a problem only the whole process finds; the template eval cases reuse the single-skill fixtures.
4. **The `workflows` evals load their pack.** Done for the process cases: the architecture assessment's cases ran on
   2026-11-30 with `workflows` and all ten packs it depends on loaded, from the repository root (below).

### Phase 3: the pilot in Mission Control

1. **workflows, ways 2 and 3.** Done: an approved plan is carried out by the workflow script `/workflows:run-plan`
   (`plugins/workflows/workflows/run-plan.js`) or under a Mission Control mission written by
   `shared/mission_from_plan.py`, as [guides/running-a-process.md](guides/running-a-process.md) describes. Both have run
   for real on a read-only `platform-month` run: the script ended in the report, and Mission Control, started from its
   checkout, passed the mission's checks. What that run showed is fixed: the summary reaches `report.py` on standard
   input, and a step's time later than the clock is refused by `run_folder.py add`. A step's tokens stay 0 in way 2.
   A mission has also checked a `bugfix` run that changed a repository, 10 of 10 on the run's commit; because Mission
   Control checks a commit once, a mission now starts when the run has ended, in a clone without the run's branch for a
   plan that changes code (`mission_from_plan.py` prints the steps).

### Phase 4: more processes, then the planner's choice

The planner's rules choose among all fourteen catalogue templates. Each template's steps, gates and approvals are in its TOML
file and in [product/features/workflows.md](product/features/workflows.md#the-process-system). `take-over` is done:
it starts the planner with `architecture-assessment` and, after the report, offers the onboarding guide (which the
template does not write) as a `docs-draft` run of its own; it writes no page or record of its own.

1. **software-engineering, phase 2 and 3.** Replaced and not planned: the planner takes the place of the
   `engineering-lead` orchestrator; the connectors (reading first, posting last) stay a plan in the
   [engineering plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md#phase-2-engineering-lead-the-orchestrator).
2. **The planner's rules.** Done: `process_check.py list --input KIND --level LEVEL` gives the template that answers
   the kind at the level and `choice`: `rule` takes a template in the catalogue once three are there, `name` proposes
   a draft that the person's yes starts by name (ADR 0017), and `person` proposes two from `candidates` when no rule
   or two rules match. The kinds are `repository`, `period`, `brief` and `docs-request` at architecture, `request`
   and `work-item` at epic and feature, `table` at feature, and `diff`, `stack-trace`, `alert`, `run-records`,
   `work-item`, `infra-findings` and `dependencies` at task. The rules are tested on English and Serbian examples in
   `tests/test_process_check.py` ([ADR 0020](adr/0020-levels-by-boundary-and-the-planners-choice.md)).
3. **The tracker writer.** Done: `shared/tracker.py` (`plan`, `apply`, `links`, `status`) writes an approved
   work-item plan through `gh api` or `az boards` only when the profile allows it, records each id so a rerun
   continues, and is tested with fake `gh` and `az`; the runners call it after the person's yes at the level point of
   `plan-feature` and `plan-epic`, before `write-docs` writes the item file with the links on the run's branch
   ([ADR 0021](adr/0021-the-tracker-writer.md), [ADR 0025](adr/0025-tracker-item-types-in-the-profile.md)).

### Phase 5: the rest of the catalogue

1. **Assessment and planning skills.** Done: `security-audit` and `threat-model` (in `architecture-assessment` when
   the repository takes outside input, with `shared/entry_points.py`), and `feature-spec`, `ticket-split` (with an epic
   mode that cuts an epic into features), `estimate` and `release`, with the boundary rule of ADR 0020 in
   `shared/boundary.py`; all born on step records.
2. **Executor skills.** Done: `fix`, `implement`, `write-tests`, `write-docs` and `upgrade-deps`
   (software-engineering) and `iac-change` (cloud-architect), each by "Writing an executor skill" in
   `shared/record-format.md`: the run's worktree, the gates before and after, three failures and `blocked` with the
   change taken back, the pull request in `work.publish` for the runner after the merge approval, and the guard in
   executor mode (changes only in the worktree; a push, `gh`, leaving the branch, a cloud account and its credentials
   refused; a lock tool's network asked for). Each has an example record from a real run on a fixture, an eval case
   and selection cases. Open: the evals have not run; a profile field that lets `write-tests` mark a failing test
   expected-to-fail needs an ADR, because ADR 0018 fixes the fields; terraform, bicep and cfn-lint have run only as
   fakes in the tests; one run has changed a real repository, a `bugfix` run (below)
   ([ADR 0013](adr/0013-executor-skills-change-code-only-on-a-run-branch.md)).
3. **ai-engineering.** Done: the pack `plugins/ai-engineering/` with `llm-eval`, `error-analysis`, `retrieval-tune`
   and `trace-review`, born on step records, reading eval files, outputs, retrieval logs and trace exports only, on
   the `acme-llm` fixture; no process template uses them yet.
4. **cloud-architect, Google Cloud.** Done: `shared/cloud/gcp.md` and `gcp.json`, prices from the Cloud Billing
   Catalog API with a key from `GOOGLE_CLOUD_PRICING_API_KEY` (no key, no price), and the `acme-cloud-gcp` fixture.

## What is left for the owner

Everything below needs a person, money, a machine or an account that no build step has. Each is a step the owner
takes; none needs code first.

1. **Run the evals of the templates, three of three each** ([ADR 0017](adr/0017-gates-approvals-and-evals.md)). Each
   template has its case in `plugins/workflows/evals/` (the table above). All fourteen have qualified. The cases load other packs, so the tool is
   pointed at the repository root with the eval folder of `workflows`: pointed at `plugins/`, it takes
   `plugins/workflows/` for a plugin's `workflows/` component folder and refuses the eval folder. `--case <name>` runs
   one template's case. The runner starts an agent for each step it reaches. Use the plan's estimate to budget for
   the run and `--max-cost-usd` to cap the spend:

   ```bash
   claude plugin eval . --eval-dir plugins/workflows/evals --scaffold --allow-tools Bash Write --runs 3 --ablation none
   ```

   A template whose case passes three runs out of three moves from `status = "draft"` to `status = "catalogue"` in its
   TOML file, in a pull request that names the results (kept outside the repository). Done for
   `architecture-assessment` (2026-11-30, `run-carries-out-the-plan` three of three, after one fix to the runner's
   reply), for `bugfix`, `ship-change`, `incident-run`, `platform-month`, `dependency-upgrade` and
   `document-repo` (2026-12-02, each case three of three, run bare by `tools/claude_eval.py` and graded by its graders
   and a GPT judge), for `cloud-fix`, `deliver-feature` and `new-solution` (2026-12-02, rerun at `398fa43` with
   the hand-back check), for `data-incident`, `model-build` and `plan-feature` (2026-12-03, at `d081624`),
   and for `plan-epic` (2026-12-04, Claude Sonnet at `9ba4fa6`). The first architecture assessment run also settled phase 2, item 4.
   The condition `exposed` widened after that run, so on `acme-index` the plan now keeps `security-audit` and `threat-model`: on 2026-12-02 `plan-drafts-the-plan` and
   `take-over-starts-the-plan` passed three of three with it, and `run-carries-out-the-plan` two of three, then at `398fa43` zero of one,
   where the hand-back check asked for the missing line alone and got it alone (fixed in #96), and one of two, where
   the judge took the steps the planner left out for steps the runner dropped (fixed in #102). The executors' own cases run per pack the same way (`plugins/software-engineering`,
   `plugins/cloud-architect`), as [guides/testing.md](guides/testing.md#evals) shows.
2. **The architecture-assessment pilot on a work repository.** Done 2026-11-30: piloted on a work repository, read
   only, from the work account (phase 2). Its report and findings stay with the owner, outside this repository.
3. **Way 3 on a run that changes code.** Done 2026-11-30: the mission of a `bugfix` run on a personal repository
   passed 10 of 10 on the run's commit, started when the run had ended, as
   [guides/running-a-process.md](guides/running-a-process.md#way-3-a-mission-control-mission) says.
4. **Decide whether the profile may let `write-tests` mark a failing test expected-to-fail.** ADR 0018 fixes the
   profile's fields, so the decision is a new ADR; until then a test that fails today stays failing and the step waits
   for the person.
5. **Run a template that changes a real repository for the first time.** Done: a `bugfix` run on a personal
   repository went from the plan through the run's branch, its gates and the merge approval to the push and an open
   pull request, whose merge stays the owner's; the defects it met are fixed. The other templates that change a
   repository have not run on one yet.

## Versions and release channels

Every pack shares one version since 2026-12-01 ([ADR 0027](adr/0027-every-pack-shares-one-version.md)), moved by
`tools/bump_version.py`. Versions people can pin, a stable channel and a regression gate are a proposal, not agreed and
not built.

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
taken back ([ADR 0026](adr/0026-record-schema-version-and-rollback.md)).

Still open:

- whether the profile may allow an expected-to-fail test (`write-tests`), which needs an ADR (above);
- the code skeletons for a data platform and for infrastructure as code.
