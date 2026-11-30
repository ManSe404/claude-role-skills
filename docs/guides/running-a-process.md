# Running a process

A run of a process goes in three moves: plan, approve, carry out. Planning and approving are the same every time. The
carrying out has three ways, and all three read the same plan file (`records/00-plan.json` in the run folder) and write
the same records, so a run started one way can be continued another
([ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md)). The words are in the [glossary](../product/glossary.md);
the commands and their flags are in [reference/cli.md](../reference/cli.md#the-process-system).

## 1. Plan

```text
/workflows:plan assess acme-index before we take it over
```

The planner sets the level, picks the template, drafts the plan, checks it and shows it to you with its cost: the
steps in order, which run together, the steps it dropped and why, the gates and the approvals. It makes the run folder,
`$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/`, outside the repository. Nothing has run yet. Which template answers which
task is in [The templates](#the-templates) below. The planner can select a catalogue template automatically.
It can propose a draft by name when the request matches its rule, and your approval starts it.

## 2. Approve

Say yes in your own words. The planner records it with `run_folder.py approve`, which sets the plan done and the run
approved. None of the three ways approves for you, and each stops on a plan you have not approved. On a change, the
planner drafts the plan again; on a no, it cancels the run.

## 3. Carry it out

| Way | Start it with | Use it for | Who decides "done" |
|---|---|---|---|
| 1. The `run` skill | `/workflows:run <run folder>` | a short run, a few steps, when you want to watch and answer in the session | the runner, from the records, the gates and the report |
| 2. The workflow script | `/workflows:run-plan <run folder>` | a long run with parallel steps; your session stays free while it works | the same checks, run by the agents the script starts |
| 3. A Mission Control mission | the mission written from the plan, then `mission-control start` once the run has ended | an unattended run, across sessions or days, or whenever the session's own word is not enough | Mission Control, by checks it runs outside the session |

Way 3 does not carry the steps out itself: it decides "done" once way 1 or way 2 has done the work, in this session, a
later one or a session left running on its own.

### Way 1: the run skill

`/workflows:run <run folder>` (or the planner starts it after your yes). The runner starts each step in its own
subagent with the records it reads, adds each record, writes each step's tokens into its record with
`run_folder.py cost` (the Agent tool gives the runner each subagent's usage, which the subagent cannot see), runs the
gates, stops and asks at every approval point in the session, and ends with the report, handing the summary to
`report.py` on standard input (`--summary -`), which keeps it as `summary.md`. Before the
first executor step it makes the run's worktree (`worktree.py`), where the executor commits on `run/<run-id>`; when
`worktree.py` refuses it, the executor's step still starts, tries the worktree itself and, refused too, records itself
`blocked`, so the run goes back to the planner with the reason in a record. A step after the executor reads the
change as `<base>...run/<run-id>`, not your checkout. At the `level` point of `plan-feature` or `plan-epic`, give
your yes with your name: the runner runs `tracker.py apply --links-later` on the split's
`work-items.json` with that name, which writes to the tracker only when the profile's `tracker.write` is `approved`
([ADR 0021](../adr/0021-the-tracker-writer.md)), and `write-docs` then writes the item file with those links on the
run's branch. At the `merge` point it shows the checks, the review's verdict and the pull request the executor wrote;
on your yes it pushes the branch, opens the pull request and writes its address into the executor's record
(`run_folder.py published`), so the report shows it. Even when the run stops early, its reply accounts for the
branch push, pull request and merge separately. The handoff lists who performs each publication action. Both pushing the branch and opening the pull request require your merge approval. You perform the actual merge. An interrupted publish can leave an outcome unknown. When a blocked
run could not be closed on disk, the reply names the blocking evidence, the planner responsible for preparing the revised plan and the status saved on disk. The handoff includes the planner command for this run folder. You decide whether to approve the revised plan when the planner presents it. The runner reads the saved plan and validated records through `handoff.py`. Its `--markdown` handoff gives the current approval first, then the merge approval and its timing. When a feature specification embeds the feature or epic draft, its handoff names the draft path and links to the numbered record before the step details. It reports how many acceptance criteria cite a named test and distinguishes declared check commands, named manual tests and unconfirmed references. The step record supplies any evidence of execution. Each step links to its record alongside the full verdict, decisive evidence, and any documented output or online check. The runner sends this text as the body of its reply and adds actions it observed outside the saved records. For documentation runs, the handoff highlights the diagrams and document drafts held in the numbered records. Long lists show a count, a few paths and the link to the complete record.
It suits a short run: you see each step end
and can answer at once. Its context stays small, because it reads only the records
([ADR 0023](../adr/0023-each-step-runs-in-its-own-subagent.md)).

### Way 2: the workflow script

`/workflows:run-plan <run folder>` runs `plugins/workflows/workflows/run-plan.js` as a Claude Code
[dynamic workflow](https://code.claude.com/docs/en/workflows): it runs in the background, and `/workflows` shows its
progress. It does what the runner does, with the steps of a parallel group running at the same time:

1. one agent reads where the run stands (`run_folder.py status`) and checks the plan against its template
   (`process_check.py check-plan`); for a plan with an executor step another makes the run's worktree
   (`worktree.py`, from the target the remote holds, fetched first; refused, the script stops before any step); an
   approval alone does not, so `ship-change`, which waits for your merge of your own branch, reads
   your branch and not a worktree made from the target;
2. one agent per step, with the step's skill, the run's ask, the records it reads and the record it writes, which it
   adds with `run_folder.py add`; it reads `started` and `ended` from the clock (`date -Iseconds`), and `add` refuses a
   time later than its own clock, so a time the agent worked out instead goes back to it; a step after the executor
   reads the run's branch as `<base>...run/<run-id>`;
3. after each group, `run_folder.py status` checks that every step's record was added;
4. the gates the plan names, after their step: `gates.py`, or a step's verdict;
5. after a yes at the `level` point, one agent runs `tracker.py apply --links-later` on `work-items.json` with the
   name of the approval, before `write-docs` writes the item file on the run's branch with the links;
6. after a yes at the `merge` point, one agent runs the executor's `work.publish` commands (the push and
   `gh pr create`) in the worktree and writes the address into its record with `run_folder.py published`, before the
   next step or the report;
7. at the end the summary from the records, the run closed when every step has its record and no approval waits,
   then `report.py` with the summary on standard input (`--summary - <<'END_OF_SUMMARY'`): `report.py`, not the
   agent, writes `summary.md`, because Claude Code refuses a workflow's agent the Write tool for a report file.

A workflow takes no input once it runs, so the script stops where the runner would ask: at an approval point, a
blocked step, a step that left no record, or a gate that failed three times or cannot run. It returns a status and
what to do next. After an approval, run it again: it reads the run folder and skips every step already recorded, so
it continues where it stopped, in this session or a new one. A blocked run goes back to `/workflows:plan`. A
workflow's agents return their answer but not their usage, so the records of a run carried out this way keep the
0 tokens each step wrote; only way 1 sets them.

Dynamic workflows need a plan of Claude Code that has them (on Pro, turn them on in `/config`), and Claude Code may
ask before the script runs, depending on your permission mode. The agents use your permission rules: allow what the steps need (running `python3` on the
scripts, the Skill tool) before a long run, or it pauses on each prompt.

### Way 3: a Mission Control mission

Mission Control runs a mission's shell checks itself, on the newest commit of the mission's branch each time it moves,
in its own export of that commit, once per commit, and shows the verdict next to what the session says. A run's
mission is written from its approved plan:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/mission_from_plan.py" write <run folder>
```

Ask the `run` skill to write it (in this repository, `python3 shared/mission_from_plan.py`). It writes
`<run folder>/mission.toml` and prints when to start it and the commands that start it (`steps`):

| In the mission | From the plan |
|---|---|
| `name`, `goal` | the run id, and the plan's ask |
| `branch` | `run/<run-id>` when the plan holds an executor step; none for a read-only plan (an approval alone, such as `ship-change`'s wait for your merge, makes none), so Mission Control takes the branch checked out at the start |
| a criterion per step | its record exists, passes `record_check.py`, was added to the run and ended done (`mission_from_plan.py check --step NN`) |
| a criterion per approval during the run | after the step it follows (the scope of `bugfix` or `data-incident`, the level of `plan-feature`, the merge): your yes is recorded in the plan (`check --approval POINT --after NN`); only `run_folder.py approve` with your yes passes it, so the mission is not done while the run waits for you |
| a criterion per gate command | the gate's command (the profile's commands for a gate on them), run as it is on the commit |
| a criterion per verdict gate | the step's verdict is not bad (`check --verdict NN`) |
| a criterion for the report | `report.md` exists, and `report.html` at the architecture and epic level |
| `protect` | repository paths you name with `--protect`; never the records, which live outside the repository |

Then, once the run has ended and with Mission Control running on your machine (checks run only while it is up),
start the mission and read its verdict. Mission Control is not installed as a command: run it from its own checkout,
`<mission-control>` below, as its README and command-line reference say. For a read-only plan:

```bash
make -C <mission-control> run    # the server on 127.0.0.1:8070; its checker runs the mission's checks
uv run -q --project <mission-control> mission-control start --repo <repository> --spec <run folder>/mission.toml
uv run -q --project <mission-control> mission-control status <mission id> --wait 600   # exit 0: every check passes
```

For a plan that changes code, start it in a clone of the repository at the commit `run/<run-id>` started from, which
does not have that branch yet, and fetch the branch into the clone once the mission has started (`<target>` is the
profile's `git.target`, the branch the run's branch was made from; `<clone>` any new folder outside the repository):

```bash
git clone -q --single-branch --branch <target> <repository> <clone>
git -C <clone> checkout -q --detach "$(git -C <repository> merge-base <target> run/<run-id>)"
uv run -q --project <mission-control> mission-control start --repo <clone> --spec <run folder>/mission.toml
git -C <clone> fetch -q <repository> run/<run-id>:run/<run-id>
uv run -q --project <mission-control> mission-control status <mission id> --wait 900
```

The clone is needed because Mission Control takes a branch that exists when the mission starts as its starting point:
started in the repository, where `run/<run-id>` already holds the work, the mission would check none of it. In the
clone the branch arrives after the start, and its newest commit is checked as work. Neither command changes the
repository. If the branch is gone from your machine, fetch it from the remote instead.

`start` prints the mission id, and the page's address on stderr, always on port 8070. The command line writes
Mission Control's missions database directly, so it gives the same verdict whether or not the page is open; the
checks themselves run only in the server.

A mission written by `mission_from_plan.py` starts no agent: its criteria are shell commands, which Mission Control's
checker runs, and Mission Control starts agents only for its own workflow runs (its orchestrator), which a mission
never creates. To be sure nothing else in its database starts one, and to keep the mission apart from your other
missions, run the server with the checks alone and a state folder of its own, and give the command line the same
missions database:

```bash
export ORCHESTRATOR_ENABLED=false COLLECTOR_ENABLED=false CHECKER_ENABLED=true \
  MISSIONS_DATABASE_PATH=<state>/missions.db DATABASE_PATH=<state>/mission-control.db CHECKS_DIR=<state>/checks
make -C <mission-control> run
```

The checks run `python3` from the server's `PATH`, which must be 3.11 or later.

When to start it: when the run has ended, for both kinds of plan.

- **A plan that changes code:** Mission Control checks a commit once, with the run folder as it is at that moment. The
  executor's last commit comes before its own record is added and before the review, the merge approval and the
  report, so a mission started before the run's first commit keeps a failing verdict for that commit, and nothing
  checks it again. Started when the run has ended, from the clone above, it checks the branch's newest commit with
  every record in place: the gates on the code as it will be merged, the records and the report.
- **A read-only plan:** Mission Control checks commits, and a read-only run makes none, so the check at the mission's
  starting point is the verdict, run outside the session. Mission Control marks a check that passes at the starting
  point as proving nothing about work on the branch; here the work is the run folder, outside the repository.

The run is done when `mission-control status` exits 0 with no warning lines. For a plan that changes code it names
`run/<run-id>` at its newest commit. For a read-only plan it also prints
"This is the starting commit: no work has been checked yet.", which is expected there and not a warning, and the page
shows "No commits to check yet", because it counts only commits after the start: read the verdict from `status`.
Finishing the mission is yours, after you have looked.

A run that stops for you in the middle has not ended: give your yes, let the run finish, then start its mission. Its
approval criteria pass only once `run_folder.py approve` recorded your yes, so a mission is never done while the run
waits for you.

What a mission cannot do yet:

- Mission Control sees commits, not the run folder, and checks each commit once: a record added after a checked
  commit is seen only at a new commit, or by a mission started again from a new file. That is why a mission starts
  when the run has ended; it cannot watch a run while it works.
- Mission Control checks the branch's newest commit when it moves, not every commit: commits that arrive together
  are checked as one, by their newest.
- Mission Control has no option to name the starting commit; a plan that changes code needs the clone above for that.
- The criteria name the scripts and the run folder by their absolute paths on your machine, because Mission Control
  runs them from its export of a commit; an update of the plugin that removes the version they name breaks them. Write
  the mission again and start a new one.
- `protect` holds repository paths only: Mission Control finds a protected change with `git diff` inside the
  repository, and a path outside it would fail every check after the start. The records are held by the criteria
  instead, which Mission Control freezes when the mission starts.

## Which way

- A few steps, and you are at the keyboard: way 1.
- Many steps or parallel groups, and you want your session free: way 2.
- Nobody watching, several sessions or days, or a run whose "done" must be proven outside the session: way 3, started
  once way 1 or 2 has ended the run.

Whichever way you start, the run folder is the hand-over: `run_folder.py status <run folder>` says which steps have
their records, and every way skips them. Ways 2 and 3 have each run on a real read-only run, and way 3 also on a
`bugfix` run that changed a repository ([roadmap](../roadmap.md#phase-3-the-pilot-in-mission-control)).

## The templates

Fourteen templates, in `plugins/workflows/processes/`. Every run first stops for your yes to the plan; the table says
where else it stops and what you decide there. A step marked "when" runs only when the repository (or, for
`new-solution`, the brief's framing) has what it names; the plan says which steps it dropped and why. The executors
change files only on `run/<run-id>` in the run's worktree; after your merge yes the runner pushes that branch and
opens the pull request, and merging stays yours. Every template is a draft until its eval passes
([roadmap](../roadmap.md#the-process-templates)).

| Template | Ask it, for example | Steps | Where it stops for you | Ends in |
|---|---|---|---|---|
| `architecture-assessment` | "assess this repository before we take it over", "preuzimamo ovaj repo, proceni ga" | codebase-map, arch-c4, code-audit with dependency-audit, test-gap; data-review, cloud-review and ai-review when the repository has data, cloud or AI code; security-audit and threat-model when it takes outside input (a route, a queue, a job table, a drop folder, a schedule, a published port) | the plan only | a read-only report, HTML beside the Markdown |
| `platform-month` | "October has closed on the data platform: do the monthly review" | data-quality with data-cost, then data-product when a served table gained consumers | the plan only | a read-only report: what to stop, what to fix, who decides |
| `model-build` | "do we need a model for churn", "napravi EDA za ovu tabelu" | ds-frame, ds-explore, then ds-dataset and ds-evaluate when there is a split or predictions, ds-experiment when there is an experiment | the plan only | a read-only report with the call: ship, do not ship or inconclusive |
| `new-solution` | "here is the client brief for a claims platform" | solution-brief; ai-pattern, data-platform and arch-style for the areas the brief needs; ai-stack after ai-pattern (a "nothing to pick" record when no model is needed); cloud-design; solution-blueprint; arch-review with threat-model | after solution-brief: you confirm the framing and its areas | a report with the joined design, its conflicts and its ADR drafts, which reach the repository only on your yes |
| `plan-epic` | "plan the order tracking epic across the API, the web shop and the app" | codebase-map when the repository has no map, impact, feature-spec (the epic file), ticket-split in its epic mode (the features), write-docs | after feature-spec (the epic file), after ticket-split (the cut into features, then the tracker writer), and the merge of the epic file | the epic file on the run's branch and its pull request; each feature is then planned with `plan-feature` |
| `plan-feature` | "finance needs the day's totals from our API; plan it" | codebase-map when the repository has no map, impact, feature-spec, ticket-split, estimate, write-docs | after feature-spec (the feature file), after estimate (the tasks and their ranges, then the tracker writer), and the merge of the feature file | the feature file on the run's branch and its pull request; each task is then built with `deliver-feature` |
| `document-repo` | "document this repository", "dokumentuj repo" | codebase-map, arch-c4, docs-draft (the whole docs set), write-docs | after docs-draft (you accept the drafts and the moves), and the merge | the docs set on the run's branch, old documents moved with `git mv`, and its pull request |
| `ship-change` | "review this pull request before I merge it", "pregledaj ovaj PR" | impact, change-review with bug-hunt when a test report fails, docs-draft, then release when the repository releases by tags | when it releases by tags: after docs-draft, until you have merged your branch | a report on your own branch; change-review's request changes stops the run before the documents |
| `bugfix` | "the import crashes on my machine with this traceback, fix it", "test_importer pada od jutros, popravi" | bug-hunt, fix (gated by the repository's checks), change-review (gated by its verdict) | after bug-hunt (you accept the root cause and the fix), and the merge | the fix with its regression test on the run's branch and its pull request |
| `incident-run` | "prod is down, the payment API returns 500", "stigao je alarm za bazu" | incident-triage, bug-hunt, fix (gated by the checks), change-review (gated by its verdict), postmortem | after bug-hunt (the cause and the fix; the mitigation stays yours), and the merge, before the postmortem | the fix's pull request, then the postmortem, which reaches the repository on your yes |
| `deliver-feature` | "build ticket 42 of the approved feature" | implement (gated by the checks), change-review (gated by its verdict) | the merge | one task ticket built with a test per criterion on the run's branch, and its pull request; one run per ticket, in the feature plan's order |
| `dependency-upgrade` | "upgrade the dependencies", "ažuriraj zavisnosti" | dependency-audit, upgrade-deps (gated by the checks), change-review (gated by its verdict) | after dependency-audit (you name the wave, the first by default), and the merge | one upgrade wave on the run's branch and its pull request; each later wave is a run of its own |
| `cloud-fix` | "the cloud review is in; fix F5 and F18 in the Terraform" | cloud-review, iac-change (gated by the checks), cloud-review again on the branch (gated on the findings closed) | after cloud-review (you name the findings to fix), and the merge | the infrastructure change on the run's branch and its pull request; nothing is planned or applied against an account |
| `data-incident` | "the nightly load failed; the run records are in ops/" | pipeline-incident, source-contract when the repository holds a contract, data-quality (its verdict is the gate) | after pipeline-incident (you approve the workaround, and the team reruns the load) | a report: the root cause, the workaround and which tables are safe; the fix itself goes through `bugfix` |
