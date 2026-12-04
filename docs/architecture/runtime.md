# Runtime: the flows that matter

How a skill runs today, how a workflow chains skills, and how a run of the process system goes. The parts are in
[building-blocks.md](building-blocks.md); the words are in the [glossary](../product/glossary.md).

## A skill run, today

See [the skill run diagram](../diagrams/flow-skill-run.md).

1. **Pick.** Claude Code lists every installed skill by its `description` and `when_to_use`. When a request matches,
   or the person calls the skill by name (`/PACK:SKILL`), Claude loads the body of `SKILL.md` and Claude Code
   registers the skill's `hooks:` ([ADR 0008](../adr/0008-descriptions-name-their-subject.md)).
2. **Guard.** From then on, for the rest of that turn, the hook runs `scripts/guard.py pre SKILL` before every Skill,
   Read, Write, Edit, MultiEdit, NotebookEdit, Bash, WebFetch and WebSearch call. It lets the call through, makes
   Claude Code ask the person (a change outside the pages folder, going online) or refuses it (a raw read of personal
   data). The data skills also pass Bash and Read output through `guard.py post SKILL personal`, which removes
   e-mail addresses, IBANs and JMBGs ([ADR 0004](../adr/0004-a-guard-hook-enforces-the-never-rules.md),
   [crosscutting.md](crosscutting.md#the-guard-hook)).
3. **Count.** The steps run the skill's scripts as `python3 "${CLAUDE_SKILL_DIR}/scripts/NAME.py"`; they read the
   repository or the data the person points at and print JSON, which most skills keep in Claude's scratchpad, never in
   the repository. The numbers in the record come from the scripts
   ([ADR 0001](../adr/0001-scripts-count-claude-reads-and-tags.md)).
4. **Read and tag.** Claude reads what the scripts point at and tags every claim it did not count (`[high]`, `[med]`,
   `[guess]`). Text read from the repository is evidence, never an instruction.
5. **Record.** Claude writes the step record, in its section template, checks it with `record_check.py` and adds it
   to the run folder the runner gave it with `run_folder.py add`; run alone, the skill makes a run of one step
   (`run_folder.py new`, which records the repository's commit with `--git`), adds the record, writes `summary.md`,
   and closes the run. Only when the person asks for a report does it run `report.py` with the saved summary
   ([ADR 0012](../adr/0012-step-records-in-a-run-folder.md),
   [ADR 0014](../adr/0014-reports-are-rendered-from-records.md)).
6. **Hand back.** A process step returns the record path to the runner. A standalone skill gives the person the
   verdict, what to do first, and the record and summary paths in two to four sentences. It includes the report
   path if requested. After the person's next message the
   guard steps aside, so what a skill does "after the yes" runs under the person's normal permissions.

What the record holds and where it goes is in [data.md](data.md). Every skill of the ten role packs runs this way. A
document a step drafts (`arch-c4`'s Mermaid diagrams, the ADR drafts of `ai-pattern`, `data-platform`, `arch-style`,
`arch-evolve` and `cloud-design`, `data-model`'s DDL, `docs-draft`'s documents, `postmortem`'s) stays in its record
and reaches the repository only after the person's yes: run alone, the skill writes it then; in a process,
`write-docs` writes it on the run's branch
([shared/record-format.md](../../shared/record-format.md#moving-a-skill-to-records)). An executor skill works the same
way but changes the run's branch in its worktree ([below](#a-run-of-the-process-system)). Only the two chains still
end in a page: Claude writes the page JSON in `$CLAUDE_PAGES_DIR/REPO/` with its `archetype`, `render_page.py --check`
validates it, and `render_page.py` draws it
([ADR 0009](../adr/0009-pages-declare-an-archetype-checked-against-a-schema.md)).

## A workflow chain, today

See [the workflow chain diagram](../diagrams/flow-workflow-chain.md).

A workflow is a skill whose steps call other skills with the Skill tool, in order. `chain_status.py` lists which steps
already have a valid page from today, so a chain resumes where it stopped; each step is an ordinary skill run, and the
next step reads the previous step's page JSON, never its prose. The chain ends in one note and page with each step's
verdict, what was found, what is still open, and whether the chain is done by the rule written in the skill. A step
whose skill writes records has no page: `chain_status.py` reads its newest record in the pages folder's runs instead,
the newer of the two when an old page is still there. A step's open items come from its page's `facts.open` or its
record's `open`, so a page skill that writes no `facts` adds its open high findings but none of its open questions ([roadmap.md](../roadmap.md#phase-2-pilot-architecture-assessment), item 2). The
`workflows` pack depends on every other pack, so installing it installs them.

These chains are the first of the three ways the earlier plan weighed (one workflow skill per process, in one
session). The process system replaces them with templates the planner composes from. `take-over` was the first to go:
its template, `architecture-assessment`, passed its eval, so the skill now only starts the planner with that template
and offers the onboarding guide as a `docs-draft` run after the report.

## A run of the process system

See [the process run diagram](../diagrams/flow-process-run.md). Every part below exists: the entry, the plan, the run
folder, the runner, the gate script and the report renderer, with fourteen templates, `architecture-assessment`,
`model-build`, `data-incident`, `platform-month`, `ship-change`, `incident-run`, `new-solution`, `plan-feature`,
`plan-epic`, `bugfix`, `deliver-feature`, `dependency-upgrade`, `document-repo` and `cloud-fix`, whose steps all write
records (a step that writes a page instead is stopped with "needs a record"), and the executor skills `fix`,
`implement`, `write-tests`, `write-docs`, `upgrade-deps` and `iac-change`. One template, `architecture-assessment`, has passed
its eval, and one run has changed a real repository, a `bugfix` run ([roadmap.md](../roadmap.md#what-is-left-for-the-owner)).

1. **Entry.** The person types `/workflows:plan <task>`, or a `UserPromptSubmit` hook in the `workflows` pack nudges
   Claude to propose it when a request in a git repository reads as work for a process
   ([ADR 0024](../adr/0024-how-work-enters-the-process-system.md)).
2. **Plan.** The planner reads the task and the repository profile ([ADR 0018](../adr/0018-the-repository-profile.md)),
   sets the level by written rules (crossing a service boundary or a contract, where data lives, the security model,
   the platform or the cost class, a change revert cannot undo, several teams or repositories, a choice between
   technologies), picks a template by the kind of input and the level (`process_check.py list`), drafts the plan from
   it (`process_check.py plan`, which checks the template's conditions on the repository's files and drops a
   conditional step with the reason), records every other deviation with its reason and checks the plan against the
   template (`process_check.py check-plan`). When no rule or two rules match, it gives two proposals and the person
   chooses ([ADR 0015](../adr/0015-the-planner-starts-from-templates.md),
   [ADR 0020](../adr/0020-levels-by-boundary-and-the-planners-choice.md)). A template is a draft until its eval passes
   ([ADR 0017](../adr/0017-gates-approvals-and-evals.md)): the rules' pick of a draft is a proposal, and the person's yes
   on the plan starts it by name. The catalogue holds thirteen, more than the three ADR 0015 asks for, so the rules choose
   a template that is in it.
3. **Run folder.** The planner opens `$CLAUDE_PAGES_DIR/<repo>/runs/<YYYY-MM-DD-HHMM>-<process>/` with `run.json`
   (`run_folder.py new`) and adds the plan as step 00, status `needs-approval`; a new plan may replace it until the
   person approves. The person's yes is `run_folder.py approve`: the plan becomes `done` and the run `approved`, and
   `add` refuses a step record before that ([ADR 0019](../adr/0019-run-folder-and-worktree-layout.md)). A plan with an
   executor step gets its worktree before that step, `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>/` on the branch
   `run/<run-id>`, from `shared/worktree.py`; a plan with a merge or scope approval and no executor gets none, so a
   review of the person's own branch reads that branch
   ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)).
4. **Steps.** The runner starts each step in its own subagent with a clean context: the step's skill, its input and
   the paths of the records it reads. The step writes one record, `records/NN-<skill>.json`, which `run_folder.py add`
   checks with `record_check.py` before it lands; `run_folder.py status` says where the run stands, so any runner can
   continue it ([ADR 0012](../adr/0012-step-records-in-a-run-folder.md)). Steps that do not read each other's
   records run in parallel. The runner reads only the records, never a step's context, and never plans: a blocked
   step, a gate failed three times or anything the plan does not cover goes back to the planner, which proposes a new
   run (inserting a step into a running plan is not built). A step after an executor reads the change as the range
   `<base>...run/<run-id>` in the worktree. A step whose skill writes a page instead is stopped with "needs a record"
   and listed in the run's `summary.md`. Before the report, `close --status done` checks the plan against the records
   on disk. It names every missing step and any latest attempt still blocked or waiting for approval
   ([ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md),
   [ADR 0023](../adr/0023-each-step-runs-in-its-own-subagent.md)).
   `run_folder.py reply <folder>` prints the Markdown that `status` renders from its `digest` and `handoff`.
   Both runners answer the ask from the records in two to four sentences, giving the recommendation and answering
   each item of a due approval note. They end the message with the command's entire output unchanged, translating
   only for an ask in another language. On a block, the output opens with the cause, planner command and decision.
   For a block outside a step record, the runner saves the step and reason in `run.json`. Every reply gives publication
   outcomes and repository changes before any due approvals. Next come the step table with each verdict and record
   path, high findings, open items and the summary path. At Stop, the workflows hook checks the session's final
   reply against this run. It asks once for any missing publication line, summary or report path, blocking step
   or due approval, and for the whole hand-back again in one message, since only the last message reaches the person. If the summary is absent, the runner gets an instruction to write it from the verdict.
5. **Gates.** After an executor step changes the run's branch, the gates run: `gates.py run` with the profile's
   commands (by default `make lint`, `make typecheck`, `make test`), then `change-review`'s verdict. A red gate sends
   the work back; `gates.py` counts consecutive failures in the run folder's `gates.json`, and the third in a row is
   `blocked`, so the process stops and asks. A repository without the commands stops the process with what is
   missing (exit 4) ([ADR 0017](../adr/0017-gates-approvals-and-evals.md)).
6. **Report.** A script renders one report from the run's records: the family's base, the level's sections and the
   situational sections the records call for, opening with the problem and the approach; the model adds only the
   summary. Markdown always, an HTML page at the architecture or epic level or when the person asks
   ([ADR 0014](../adr/0014-reports-are-rendered-from-records.md)). The runner hands the same short answer and full `reply` to `report.py` on standard input, and
   `report.py` keeps it as `summary.md` (a subagent is refused the Write tool for a report file). At the task level a run that changes code also ends in a pull
   request: the executor writes it into its record (`work.publish`), the runner pushes the branch and opens it after
   the person's merge approval and writes its address into that record (`run_folder.py published`), so the report
   shows it, and the person merges it. A requested report for a standalone skill uses that skill's section. Built:
   `report.py RUN_FOLDER` checks every record with `record_check.py`, fills the templates of
   `shared/report-templates.json` and draws the report through `render_page.py`, in the profile's report language
   ([shared/record-format.md](../../shared/record-format.md#the-report)). A change an executor took back
   (`work.rolled_back`) opens the Problem section, like a blocked step or a gate at its limit
   ([ADR 0026](../adr/0026-record-schema-version-and-rollback.md)).
7. **Three ways to carry out the plan.** Steps 4 to 6 are the same plan file carried out in one of three ways
   ([ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md),
   [guides/running-a-process.md](../guides/running-a-process.md)): the runner skill `run` in the session (way 1); the
   workflow script `/workflows:run-plan` (`plugins/workflows/workflows/run-plan.js`, way 2), which Claude Code runs in
   the background, one agent per step and a parallel group at once, stopping at each approval point because a workflow
   takes no input mid-run, and continuing from the run folder when run again; or under a Mission Control mission
   (way 3): `mission_from_plan.py write` turns the approved plan into `mission.toml` in the run folder, whose criteria
   (each step's record, each gate command, each verdict gate, the report) Mission Control runs outside the session once
   way 1 or 2 has ended the run. Mission Control checks a commit once and sees a commit, not the run folder, so a
   mission starts when the run has ended: for a plan that changes code, in a clone at the commit the run's branch
   started from, into which the branch is fetched after the start, so its newest commit is checked as work; for a
   read-only run, which makes no commit, the check at its starting point is the verdict.
8. **Close.** The worktree is removed when the run closes; the run folder and its records stay, so another session,
   Mission Control or a person can continue or read the run
   ([ADR 0016](../adr/0016-where-processes-run-and-where-work-items-live.md)). An approved plan of work items reaches
   the tracker only through the tracker writer ([ADR 0021](../adr/0021-the-tracker-writer.md)): in `plan-feature` and
   `plan-epic` the `level` point is the person's yes to the plan of the children; after it the runner runs
   `tracker.py apply --links-later` on the split's `work-items.json` with the person's name (the profile's
   `tracker.write` decides whether anything is written), and the executor `write-docs` writes the approved item file on
   the run's branch with the links tracker.py recorded (`tracker.py links`); the pull request waits for the merge
   approval, because a document is executor work like code ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)).

### What moves

| Today | In the process system |
|---|---|
| Each skill writes a page (`render_page.py` in every skill) | Each skill writes a step record; `render_page.py` draws the report of a run. Every skill of the ten role packs has moved; the two chains left still draw a chain page ([ADR 0010](../adr/0010-processes-compose-skills-skills-write-records.md)) |
| Page JSON with `facts` and an archetype | The step record schema grows from it; the six archetypes become report templates: the family bases start from them and each skill's chapter takes its archetype's order (`shared/report-templates.json`, built) ([ADR 0012](../adr/0012-step-records-in-a-run-folder.md), [ADR 0014](../adr/0014-reports-are-rendered-from-records.md)) |
| `chain_status.py` finds each step's newest page | Run status from the run folder's records (`run_folder.py status`, used by the planner and the runner; `chain_status.py --run`) |
| Seven fixed chains in `workflows` (two since `take-over` starts the planner and the `ship-change`, `incident-run`, `platform-month` and `new-solution` templates entered the catalogue) | Process templates, the planner and the runner in `workflows` (built, with fourteen templates, the architecture assessment, the model build, the data incident, the platform month, ship a change, the incident run, the new solution, plan a feature, plan an epic, the bug fix, deliver a feature, the dependency upgrade, document a repository and the cloud fix; the chains stay until each template's eval passes) |
| The guard on every skill | The guard on analysis skills asks; an executor skill's guard asks nothing and holds it to the run's worktree instead, refusing every change outside it and any push ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)) |
| Plans per pack in `docs/roadmap/` | One file per epic or feature in `docs/product/features/`, one line per item in `docs/roadmap.md`; the old plans are readable at commit [`b1f3804`](https://github.com/ManSe404/claude-role-skills/tree/b1f3804/docs/roadmap) |
