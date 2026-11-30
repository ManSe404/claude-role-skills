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
`$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/`, outside the repository. Nothing has run yet.

## 2. Approve

Say yes in your own words. The planner records it with `run_folder.py approve`, which sets the plan done and the run
approved. None of the three ways approves for you, and each stops on a plan you have not approved. On a change, the
planner drafts the plan again; on a no, it cancels the run.

## 3. Carry it out

| Way | Start it with | Use it for | Who decides "done" |
|---|---|---|---|
| 1. The `run` skill | `/workflows:run <run folder>` | a short run, a few steps, when you want to watch and answer in the session | the runner, from the records, the gates and the report |
| 2. The workflow script | `/workflows:run-plan <run folder>` | a long run with parallel steps; your session stays free while it works | the same checks, run by the agents the script starts |
| 3. A Mission Control mission | the mission written from the plan, then `mission-control start` | an unattended run, across sessions or days, or whenever the session's own word is not enough | Mission Control, by checks it runs outside the session |

Way 3 does not carry the steps out itself: it decides "done", while way 1 or way 2 does the work, in this session, a
later one or a session left running on its own.

### Way 1: the run skill

`/workflows:run <run folder>` (or the planner starts it after your yes). The runner starts each step in its own
subagent with the records it reads, adds each record, writes each step's tokens into its record with
`run_folder.py cost` (the Agent tool gives the runner each subagent's usage, which the subagent cannot see), runs the
gates, stops and asks at every approval point in the session, and ends with `summary.md` and the report. At the
`level` point of `plan-feature` or `plan-epic`, give your yes with your name: the runner then writes the item file you
approved into the repository and runs `tracker.py apply` on the split's `work-items.json` with that name, which writes
to the tracker only when the profile's `tracker.write` is `approved` ([ADR 0021](../adr/0021-the-tracker-writer.md)).
It suits a short run: you see each step end and can answer at once. Its context stays small, because it reads only the records ([ADR 0023](../adr/0023-each-step-runs-in-its-own-subagent.md)).

### Way 2: the workflow script

`/workflows:run-plan <run folder>` runs `plugins/workflows/workflows/run-plan.js` as a Claude Code
[dynamic workflow](https://code.claude.com/docs/en/workflows): it runs in the background, and `/workflows` shows its
progress. It does what the runner does, with the steps of a parallel group running at the same time:

1. one agent reads where the run stands (`run_folder.py status`) and checks the plan against its template
   (`process_check.py check-plan`); for a plan that changes code another makes the run's worktree (`worktree.py`);
2. one agent per step, with the step's skill, the run's ask, the records it reads and the record it writes, which it
   adds with `run_folder.py add`;
3. after each group, `run_folder.py status` checks that every step's record was added;
4. the gates the plan names, after their step: `gates.py`, or a step's verdict;
5. after a yes at the `level` point, one agent runs `tracker.py apply --links-later` on `work-items.json` with the
   name of the approval, before `write-docs` writes the item file on the run's branch with the links;
6. at the end `summary.md` from the records, the run closed when every step has its record, then `report.py`.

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

Mission Control runs a mission's shell checks itself, on each commit of the mission's branch, in its own export of the
commit, and shows the verdict next to what the session says. A run's mission is written from its approved plan:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/mission_from_plan.py" write <run folder>
```

Ask the `run` skill to write it (in this repository, `python3 shared/mission_from_plan.py`). It writes
`<run folder>/mission.toml` and prints the start command and when to start it:

| In the mission | From the plan |
|---|---|
| `name`, `goal` | the run id, and the plan's ask |
| `branch` | `run/<run-id>` when the plan changes code; none for a read-only plan, so Mission Control takes the branch checked out at the start |
| a criterion per step | its record exists, passes `record_check.py`, was added to the run and ended done (`mission_from_plan.py check --step NN`) |
| a criterion per gate command | the gate's command (the profile's commands for a gate on them), run as it is on the commit |
| a criterion per verdict gate | the step's verdict is not bad (`check --verdict NN`) |
| a criterion for the report | `report.md` exists, and `report.html` at the architecture and epic level |
| `protect` | repository paths you name with `--protect`; never the records, which live outside the repository |

Then, with Mission Control running on your machine (checks run only while it is up), start it from the repository and
read its verdict:

```bash
mission-control start --repo <repository> --spec <run folder>/mission.toml   # prints the mission id
mission-control status <mission id> --wait 600                               # exit 0: every check passes
```

When to start it:

- **A plan that changes code:** before the first commit on `run/<run-id>`, then carry the plan out by way 1 or 2.
  Every commit on the run's branch is checked: the gates on the code, the records and the report as they stand.
- **A read-only plan:** when the run has ended. Mission Control checks commits, and a read-only run makes none, so the
  check at the mission's starting point is the verdict, run outside the session. Mission Control marks a check that
  passes at the starting point as proving nothing about work on the branch; here the work is the run folder, outside
  the repository.

The run is done when `mission-control status` exits 0 with no warning lines. Finishing the mission is yours, after you
have looked.

What a mission cannot do yet:

- Mission Control sees commits, not the run folder: a record added after the last commit is seen at the next commit,
  or by a mission started again from a new file.
- The criteria name the scripts and the run folder by their absolute paths on your machine, because Mission Control
  runs them from its export of a commit; an update of the plugin that removes the version they name breaks them. Write
  the mission again and start a new one.
- `protect` holds repository paths only: Mission Control finds a protected change with `git diff` inside the
  repository, and a path outside it would fail every check after the start. The records are held by the criteria
  instead, which Mission Control freezes when the mission starts.

## Which way

- A few steps, and you are at the keyboard: way 1.
- Many steps or parallel groups, and you want your session free: way 2.
- Nobody watching, several sessions or days, or a run whose "done" must be proven outside the session: way 3, with way
  1 or 2 doing the work.

Whichever way you start, the run folder is the hand-over: `run_folder.py status <run folder>` says which steps have
their records, and every way skips them. What is not tried yet: no mission has run in Mission Control on a real run,
and the workflow script has run only offline in the tests, with every agent answered from a scenario
([roadmap](../roadmap.md#phase-3-the-pilot-in-mission-control)).
