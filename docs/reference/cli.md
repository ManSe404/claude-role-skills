# Command line

Every shared script and every repository tool, with its commands and flags as its `--help` prints them. The shared
scripts are Python 3.11+, standard library only, and normally print JSON on stdout. Writers have specific destinations.
`worktree.py` manages a run's worktree and branch, `run_folder.py` its records, and `gates.py` its `gates.json`.
`tracker.py` writes approved work items, their links and its state file. `process_check.py plan -o` writes a plan
and `mission_from_plan.py write` a mission file. `docs_page.py` refreshes the repository overview in `docs/index.html`.
In a skill, run a shared script as `python3 "${CLAUDE_SKILL_DIR}/scripts/NAME.py"`. In this repository, run
`python3 shared/NAME.py`. A skill's own scripts are listed per skill in [skills.md](skills.md), and its `SKILL.md`
says how it runs them. The environment variables they read are in [configuration.md](configuration.md).

Exit codes, unless a script says otherwise below: `0` done, `1` a check found a problem or the script refused,
`2` a usage error or an input it cannot read (`argparse` also exits `2` on a bad flag).

## Make targets

One command per verb; CI calls the same targets ([guides/development.md](../guides/development.md)).

| Target | What it runs |
|---|---|
| `make help` | lists the targets |
| `make install` | `uv sync --frozen`: the dev tooling from the lockfile |
| `make docs` | builds [the repository overview](../index.html) from the Markdown under `docs/` |
| `make lint` | `ruff format --check .`, `ruff check .`, `python3 tools/sync_shared.py --check`, `python3 tools/skills_reference.py --check`, `python3 shared/docs_page.py . --check` |
| `make format` | `ruff format .`, `ruff check --fix .` |
| `make typecheck` | `mypy`, strict, over the files listed in `pyproject.toml` |
| `make test` | `pytest -q`: the offline tests |
| `make check` | `lint`, `typecheck` and `test`: everything CI runs |

`claude plugin validate .` and `claude plugin eval` are Claude Code commands, outside the Makefile
([guides/testing.md](../guides/testing.md)).

## Pages, records and documents

### docs_page.py

| Command | Result |
|---|---|
| `docs_page.py REPO` | Writes `REPO/docs/index.html` and prints JSON with `path` and `changed`. Identical content keeps its modification time. |
| `docs_page.py REPO --check` | Prints JSON with `ok` and `reason`. A missing or stale page exits 1. |
| `docs_page.py --hook` | Reads the Stop event's JSON from stdin, finds the Git root from `cwd`, and refreshes an existing marked page. Silent, exit 0. |

Use the generator from the installed software-engineering pack or a checkout of claude-role-skills pinned to a
commit in CI. Run the pinned checkout's `shared/docs_page.py` with the repository to document as its argument.

### render_page.py

Validates a page JSON and draws it.

```text
render_page.py PAGE.json -o PAGE.html        # the page, one self-contained file
render_page.py PAGE.json --md -o PAGE.md     # the same page as a Markdown note; drawings become tables
render_page.py PAGE.json --check             # validate only, write nothing
render_page.py --site SITE.json              # every page of a set, with a header linking them
render_page.py --index FOLDER                # FOLDER/index.html, listing every page and run under it
```

| Flag | What it does |
|---|---|
| `-o`, `--output OUTPUT` | where to write the HTML, or the Markdown with `--md` |
| `--md` | write a Markdown note instead of HTML |
| `--site SITE` | write all the pages of a site JSON; nothing is written when one of them is invalid |
| `--index INDEX` | write `index.html` in that folder: every page under it, and every run folder (`<repo>/runs/<run-id>/` with `run.json`), with a report link when one exists |
| `--check` | validate against `page-format.md`, `page-schema.json` and the page's archetype; write nothing |

Exit `1` when the page is invalid, with each problem and its JSON path.

### chain_status.py

Where a chain of skills stands: each step's newest page in a pages folder, with its date, verdict, findings and open
items, each page checked with the `render_page.py` beside it; or, with `--run`, each step's record in a run folder.
With `--folder`, a step whose skill writes records instead of a page (`codebase-map`, `arch-c4`, `code-audit`,
`dependency-audit`, `test-gap`, `data-review`, `cloud-review`, `ai-review`, the five `ds-` skills, the data-engineer and data-analyst packs, `ai-pattern`, `ai-stack`, `ai-architecture`, `data-platform`, `data-model`, `data-map`) is read from its newest record in the
folder's `runs/*/records/`, listed as the step's `record`, its open items from the record's `open`; when an old page of
that skill is still there, the newer of the two wins, and on the same day the record.

```text
chain_status.py --folder FOLDER --steps STEPS [--since YYYY-MM-DD]
chain_status.py --run RUN [--steps STEPS] [--since YYYY-MM-DD]
```

| Flag | What it does |
|---|---|
| `--folder FOLDER` | the pages folder of one repository or project; this or `--run` |
| `--run RUN` | a run folder: read its step records instead of pages |
| `--steps STEPS` | the skills of the chain, in order, comma-separated; with `--run` it defaults to the plan's |
| `--since SINCE` | a page or record dated before this day is stale and counts as missing |

Exit `2` when the folder does not exist.

### record_check.py

Checks a step record, a run's plan or a `run.json` against `record-schema.json`, plus the cross-checks the schema
cannot express ([shared/record-format.md](../../shared/record-format.md)).

```text
record_check.py FILE [--kind record|plan|run]
```

| Flag | Default | What it does |
|---|---|---|
| `--kind` | detected: `run.json` or a file with `profile` is a run, one with `template` a plan, anything else a record | what the file is |

Exit `1` on a problem, a file without its `schema` version or with one the checker does not read among them
([ADR 0026](../adr/0026-record-schema-version-and-rollback.md)); `2` when the file or the schema cannot be read.

### doc_check.py

Checks a document against a template in `shared/templates/`, or prints a template as a skeleton.

```text
doc_check.py FILE --template NAME [--lang en|sr]
doc_check.py --skeleton NAME [--lang en|sr]
doc_check.py --list
```

| Flag | Default | What it does |
|---|---|---|
| `--template TEMPLATE` | | the template the document follows: `adr`, `item`, `task-ticket`, `postmortem`, `diagram-context`, `diagram-container`, `diagram-flow` |
| `--skeleton NAME` | | print the template as a skeleton to fill |
| `--list` | | the templates and their headings, as JSON |
| `--lang {en,sr}` | detected; `en` for `--skeleton` | the language of the headings |
| `--templates TEMPLATES` | the folder beside the script (`references/templates/` in a skill) | another templates folder |

Exit `1` on a problem (a missing or misplaced heading, a placeholder or guide comment left, Mermaid C4 syntax, a
node id without a kind prefix, a class never defined); warnings do not fail.

## The process system

The planner (`plan`) and the runner (`run`) in the `workflows` pack use these ([roadmap.md](../roadmap.md), phase 2,
item 0); `worktree.py` serves the plans with an executor step. The same scripts serve the two other ways of carrying
out an approved plan ([guides/running-a-process.md](../guides/running-a-process.md)): the workflow script
`/workflows:run-plan` (below) starts agents that call them, and `mission_from_plan.py` writes a Mission Control
mission whose criteria call them.

### /workflows:run-plan

The Claude Code workflow script `plugins/workflows/workflows/run-plan.js` (way 2): it carries out an approved plan
as the `run` skill does, one agent per step, a parallel group at once, `run_folder.py status` after each group, the
plan's gates through `gates.py` or a step's verdict, a stop at every approval point, the run's worktree before the first executor step (a plan with an executor step changes code; an approval alone does not), a step after the executor told to read `<base>...run/<run-id>`, after the person's yes at the level point `tracker.py apply --links-later` on `work-items.json` (one agent, `tracker`) before `write-docs` writes the item file on the run's branch, after the person's yes at the merge point the executor's `work.publish` commands and `run_folder.py published` (one agent, `publish`), and `report.py` at the end
([ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md), [ADR 0023](../adr/0023-each-step-runs-in-its-own-subagent.md)).
It is not a Python script: Claude Code runs it as `/workflows:run-plan`, in the background, and `/workflows` shows
its progress.

```text
/workflows:run-plan [RUN_FOLDER]
```

| Input (`args`) | Default | What it is |
|---|---|---|
| the run folder, as a string, or `folder` | the newest run of the current repository (`run_folder.py list`) | the run whose plan the person approved |
| `repo` | the git top-level of the current folder | the repository the run works on |
| `scripts` | the `scripts/` folder of the installed `run` skill | where `run_folder.py` and the other scripts are |

It returns `status`: `done` (the report written and the run closed), `open` (the report written, a step needing a
record or the merge still waiting), `needs-approval` (an unapproved plan, or an approval point reached: the person
approves with `run_folder.py approve`, then the script runs again and skips the recorded steps), `blocked` (a step
blocked, no record and no page, a gate failed three times or a gate that cannot run: the run is closed blocked and goes
back to `/workflows:plan`) or `stopped` (the plan has problems, or an agent gave no answer; the run is left as it
was). `tracker` says what the tracker writer did after a level approval: `written`, `locked` (the profile's
`tracker.write`), `failed` or `invalid`, or null when the plan has no approved level point and split. `pull_requests`
lists the step and address of each pull request opened after the merge approval; a publish that fails returns
`stopped` with what failed, and running the script again retries only what is not in a record yet. A failed gate on a read-only plan goes back at once, since nothing in it may change code; on a plan that changes
code an agent fixes what the gate names in the run's worktree, up to three rounds.

### mission_from_plan.py

Writes a Mission Control mission for a run from its approved plan, and checks one of its criteria (way 3;
[ADR 0017](../adr/0017-gates-approvals-and-evals.md), [ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md)).

```text
mission_from_plan.py write FOLDER [-o MISSION.toml] [--protect PATH ...]
mission_from_plan.py check FOLDER (--step NN | --verdict NN | --approval POINT [--after NN])
```

| Command or flag | What it does |
|---|---|
| `write` | the mission file in Mission Control's format: `name` (the run id), `goal` (the plan's ask), `branch` (`run/<run-id>` when the plan holds an executor step, `EXECUTORS` in the script; left out otherwise, whatever the approvals), `protect`, and `[[criteria]]`: one per step (`check --step`), after each step the approval that follows it, level, scope or merge (`check --approval`; one with no step named comes after the last step), one per distinct gate command (the profile's commands in `run.json` for a gate on them, `make lint`, `make typecheck` and `make test` by default, run as they are in Mission Control's export of the commit), one per verdict gate (`check --verdict`), and one for the report (`report.md`, and `report.html` at the architecture and epic level). Refused when the plan is not approved; checked against the rules of Mission Control's parser before it is written |
| `-o MISSION.toml` | where to write it; default `FOLDER/mission.toml`; refused when the file exists, because a started mission is frozen |
| `--protect PATH` | a repository-relative path whose change Mission Control flags; repeatable. The records live outside the repository, so they are held by the criteria, never listed here |
| `check --step NN` | the plan's step `NN` has its record, which passes `record_check.py`, belongs to the run, is listed in `run.json` and ended `done` |
| `check --verdict NN` | step `NN`'s record exists and passes, and its verdict's tone is not `bad` |
| `check --approval POINT [--after NN]` | every approval of the plan at `POINT` (`level`, `scope` or `merge`; after step `NN` when given) is `approved`; `pending` or `declined` fails, so only the person's yes, recorded by `run_folder.py approve`, passes it |

`write` prints `{"ok", "mission", "run", "branch", "criteria", "start", "when"}`: the file, the criterion ids, the
`mission-control start` command and when to start it. The commands in the file name this script, the run folder and
the scripts by their absolute paths, since Mission Control runs them from its export of a commit; `python3` 3.11 or
later must be on its PATH. Exit `1` with the problems (a plan not approved, a file that fails its check, the output
exists, a criterion that does not hold); `2` when the folder is not a run folder or a file cannot be read.

### process_check.py

Checks the process templates, lists them with the planner's rule, drafts a run's plan from one and holds a plan to its
template ([ADR 0015](../adr/0015-the-planner-starts-from-templates.md),
[ADR 0020](../adr/0020-levels-by-boundary-and-the-planners-choice.md),
[ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md)).

```text
process_check.py check [TEMPLATE.toml ...]
process_check.py list [--input KIND] [--level LEVEL]
process_check.py plan NAME REPO --run RUN_ID --ask TEXT --level-rule TEXT --chosen-by name|rule|person --why TEXT
                      [--record RECORD.json] [--version V] [-o PLAN.json]
process_check.py check-plan PLAN.json
```

| Command or flag | What it does |
|---|---|
| `check` | each template (default: every one) against `process-schema.json` and the catalogue of skills: the six phases, known skills, reads of earlier steps only, parallel groups, conditions (of steps, approvals and sections), gates and the merge where code changes, the plan approval, the report's base and sections |
| `list` | every template with its family, level, status, inputs and steps; `start_by_name` while fewer than three are in the catalogue; with `--input` and `--level`, `matched`, `rule` (`one`, `none` or `several`) and the planner's `choice`: `rule` (one match, in the catalogue, which holds three: take it), `name` (one match that is a draft: propose it, the person's yes starts it by name) or `person` (none or several: two proposals from `candidates`) |
| `plan` | the plan record drafted from template `NAME` for repository `REPO`: its conditions checked on the repository's files (one marked `absent` holds when no file matches), a conditional step that does not apply dropped as a deviation and an approval on the same condition with it, steps numbered with the records they read, parallel groups, gates, approvals (pending) and the estimate; checked with `record_check.py` |
| `check-plan` | a plan with `record_check.py`, then against its template: family, level, steps and phases, deviations, gates, approval points |
| `--input` | `repository`, `diff`, `stack-trace`, `alert`, `brief` (a client brief across areas), `request` (new work for a repository in the person's words, to specify and plan), `work-item`, `table` (a data file or table with a yes/no question or a target: research, ADR 0011), `run-records` (the run records of a failed data load) or `period` (a period that closes on a platform, such as its monthly review) |
| `--level` | `architecture`, `epic`, `feature` or `task` |
| `--chosen-by` | `name` (started by name), `rule` (a written rule) or `person` (the person chose between two proposals) |
| `--record RECORD.json` | the record of a planning step (ADR 0015; `solution-brief` for a brief), checked with `record_check.py`: each item of its `facts.areas` whose `area` is a condition of the template decides it by `needed`, in place of the files, and a step dropped for it carries the item's `why`; an area the template lacks, or a record that decides nothing, is a warning |
| `--version` | the `workflows` pack's version; by default from its `plugin.json` |
| `-o PLAN.json` | write the plan to this file, refused when it exists |
| `--processes DIR` | the templates; by default `references/processes/` beside a skill's copy, else `plugins/workflows/processes/` |
| `--catalogue DIR` | the packs whose skills are steps; by default the nearest folder above the script that holds other packs' skills |

Exit `1` with the problems; `2` when a template, a folder or the catalogue named cannot be read.

### profile.py

Merges a repository's profile from the built-in default, the named profile its git remote picks and its own
`.claude/process.toml`, and prints it with the layer that set each field
([guides/setup.md](../guides/setup.md#the-repository-profile)).

```text
profile.py [REPO] [--profile NAME]
profile.py --check FILE
```

| Flag | Default | What it does |
|---|---|---|
| `REPO` | the current folder | the repository |
| `--profile NAME` | the profile `extends` or the remote picks | the named profile to use instead |
| `--check FILE` | | check one profile file against `profile-schema.json` and stop |

Exit `1` when a profile is invalid (not TOML, an unknown key, a value outside its enum, a missing named profile, an
`extends` cycle); `3` when `remotes.toml` exists and the remote matches none of its patterns, with the remote and the
known profiles in the JSON.

### worktree.py

Makes, inspects and removes the git worktree of a run, `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>/` on the branch
`run/<run-id>`. It writes only that worktree and its branch; it never commits, pushes, fetches or prunes.

```text
worktree.py create REPO RUN_ID [--base BRANCH]
worktree.py status REPO RUN_ID [--base BRANCH]
worktree.py remove REPO RUN_ID [--force] [--keep-branch | --delete-branch] [--base BRANCH]
worktree.py list REPO
```

| Command or flag | What it does |
|---|---|
| `create` | make the worktree on a new branch `run/<run-id>`; `--base` defaults to the profile's `git.target`, else `main`; a base found only as `origin/<base>`, or whose local branch is behind `origin/<base>`, is taken from `origin/<base>` (as fresh as the last fetch: the runner fetches the target first) |
| `status` | whether the worktree and the branch exist, commits ahead and behind, merged or not, files not committed |
| `remove` | remove the worktree (and the repository's folder under the root when no other run is in it), and the branch when it is merged into the base |
| `list` | the run worktrees of a repository and the run branches left without one |
| `REPO` | the repository, or any folder inside it |
| `RUN_ID` | `<YYYY-MM-DD-HHMM>-<process>` |
| `--base BRANCH` | the base branch; for `status` and `remove` the one recorded at `create` |
| `--force` | remove even with uncommitted changes |
| `--keep-branch` | never delete the branch |
| `--delete-branch` | delete the branch even when it is not merged |

Exit `1` when refused, with a status (`exists`, `refused`, `dirty`, `not-found` or `error`) and a message.

### run_folder.py

Makes a run folder, `$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/` with `run.json` and `records/NN-<skill>.json`, adds each
step's record to it and says where the run stands ([ADR 0012](../adr/0012-step-records-in-a-run-folder.md),
[ADR 0019](../adr/0019-run-folder-and-worktree-layout.md)).

```text
run_folder.py new REPO PROCESS [--level L] [--profile-json FILE] [--git PATH] [--id RUN_ID]
run_folder.py add FOLDER RECORD.json
run_folder.py cost FOLDER STEP --tokens N [--money X] [--minutes M]
run_folder.py published FOLDER STEP --url URL
run_folder.py approve FOLDER --by WHO [--point plan|level|scope|merge] [--note TEXT]
run_folder.py status FOLDER
run_folder.py reply FOLDER
run_folder.py close FOLDER --status done|blocked|cancelled
run_folder.py list REPO
```

| Command or flag | What it does |
|---|---|
| `new` | make the folder and `records/`, write `run.json` with status `planned` and the schema version `record_check.py` writes to (`record/1`, [ADR 0026](../adr/0026-record-schema-version-and-rollback.md)), print the run id; a second run of the same process in the same minute gets `-2` |
| `add` | check the record or the plan with `record_check.py` and add it; refused when the check fails, it belongs to another run, its step is already there (a plan may replace one still waiting for approval before any step ran), it is a step record while the plan waits for approval or while an approval after an earlier step (the note "After step NN") is pending, the run is closed, its currency differs, or its `started` or `ended` is later than the clock (a step reads both with `date -Iseconds`; a time worked out is refused, not corrected) |
| `cost` | what step `STEP` (two digits) spent, as the runner measured it, written into its record: `--tokens` replaces the tokens (a subagent cannot see its own usage, so its record says 0, while the Agent tool gives the runner each subagent's usage), `--money` and `--minutes` replace theirs only when given; the record is checked again and `run.json`'s totals summed again; refused for a closed run, the plan (`00`) or a step with no record |
| `published` | the address of the pull request the runner opened from step `STEP`'s `work.publish`, after the merge approval, written into that record's `work.pull_request`, so the report shows the address instead of the commands; the record is checked again; refused for a closed run, the plan, a step with no record, a record without `work.publish`, one that holds another address, or an address that is not `http(s)://` |
| `approve` | the person's yes at an approval point of the plan (`--point`, default `plan`): the first pending approval there becomes `approved` with the time and `--by` in its note; the plan point also sets the plan `done` and the run `approved`, another point the run `running` |
| `status` | the last record, next and remaining steps, blocks, open items, cost and pending approvals (point, note, step followed and whether due). On a block, the Markdown `reply` opens with the reason, planner command and decision. Every reply gives publication outcomes and repository changes, then any due approval notes. The step table lists the checked records in order with each full verdict and record path, followed by high findings with evidence and locations, then open items. The same data is available in `digest` and `handoff`. |
| `reply` | print the `reply` field of `status` as plain Markdown. Its final line gives the path for the run's `summary.md` |
| `close` | set the final status and end time. With a plan, `done` requires a valid record for each planned step number and skill, a `done` latest attempt and no pending plan approval. A run closed `done` or `cancelled` takes no more records. Prints the `handoff` and `reply` of the closed run, written or not |
| `list` | the runs of a repository, newest first |
| `REPO` | the repository's name, the folder under `$CLAUDE_PAGES_DIR` |
| `PROCESS` | the process template, or the skill for a run of one skill |
| `--level` | `architecture`, `epic`, `feature` or `task` |
| `--profile-json FILE` | the profile as `profile.py` printed it; without it the run records the profile `default` |
| `--git PATH` | the repository's working copy: `run.json` records the commit it is at (`git rev-parse HEAD`, 10-second timeout) and `new` prints it as `commit`, so the report's header names it; when git cannot say, no commit and a warning in `warnings`. The path is never written |

`add`, `cost`, `published`, `approve` and `close` print `written: true`. When the file system refuses a write (a shell that may not write files, as in an eval sandbox), the check has already passed: they exit 1 with `ok: false`, `written: false` and `writes`, each file's `path` and the `content` it should hold, which the runner writes with its file tool. The files on disk stay as they were until then.

Exit `1` when a change is refused, the file system refuses a write, or either `status` or `reply` finds a file that fails its check.
Exit `2` when the folder is not a run folder or a file cannot be read.

### gates.py

Runs the repository profile's gate commands (by default `make lint`, `make typecheck`, `make test`) and says which
passed ([ADR 0017](../adr/0017-gates-approvals-and-evals.md)).

```text
gates.py run REPO [--profile NAME | --profile-json FILE] [--only NAMES] [--timeout SECONDS] [--run FOLDER]
gates.py check REPO [--profile NAME | --profile-json FILE] [--only NAMES]
```

| Command or flag | Default | What it does |
|---|---|---|
| `check` | | whether every gate can run: a make target is tried with `make -n`, any other program must be found |
| `run` | | `check`, then each command in `REPO`, without a shell and with stdin closed; prints each gate's exit code, duration, last 40 lines and `tests` in the shape of a record's `work.tests` |
| `--profile NAME` | the profile the remote picks | the named profile to merge |
| `--profile-json FILE` | | a merged profile saved before, or a `run.json` |
| `--only NAMES` | every gate | comma-separated gate names, such as `lint,test` |
| `--timeout SECONDS` | 900 | per command; on a timeout the command and what it started are killed |
| `--run FOLDER` | | a run folder outside `REPO`; its `gates.json` counts each gate's consecutive failures, and three in a row is `blocked` |

Exit `1` when a gate failed, timed out or could not start; `2` on a usage error or an unreadable `gates.json`; `3` when
the profile gives no usable gate commands; `4` when a gate cannot run (a missing target, no Makefile, a program not
found), with the list of what is missing, and nothing runs.

### tracker.py

Writes an approved plan of work items (epics, features, tasks) to the tracker the profile names and writes their links
back into the item file ([ADR 0021](../adr/0021-the-tracker-writer.md),
[ADR 0025](../adr/0025-tracker-item-types-in-the-profile.md)). The model writes the plan, a JSON file that follows
`shared/work-items-schema.json` ([data-model.md](data-model.md)); the script writes exactly that plan.

```text
tracker.py plan PLAN.json [--repo DIR] [--profile NAME | --profile-json FILE] [--org URL] [--links-later]
tracker.py apply PLAN.json --approved-by NAME [--repo DIR] [--profile NAME | --profile-json FILE] [--org URL]
                           [--timeout SECONDS] [--links-later]
tracker.py links PLAN.json --repo DIR
tracker.py status PLAN.json
```

| Command or flag | Default | What it does |
|---|---|---|
| `plan` | | checks the plan and prints, parents first, what `apply` would create and link, with the exact calls; an id not known yet shows as `<number of KEY>` or `<id of KEY>`; calls nothing and writes nothing |
| `apply` | | refused (exit 4) unless the profile's `tracker.write` is `approved`; then creates each item without an id, links it to its parent, records it in `<plan>.state.json` after every call, and writes the links into the item file |
| `links` | | writes the links of the items the state file records into the item file in `--repo` (the run's worktree, where `write-docs` wrote the file); needs no profile and calls nothing; with nothing recorded it changes nothing |
| `status` | | what exists (id, URL) and what is left (`create`, `link`) for each item, from the plan and its state file; calls nothing |
| `--approved-by NAME` | required | the person who approved the plan; recorded in the state file with the time |
| `--repo DIR` | the current folder | the repository: its profile, the folder `gh` and `az` run in, and the root `item_file` is relative to |
| `--profile NAME` | the profile the remote picks | the named profile to merge |
| `--profile-json FILE` | | a merged profile saved before, or a `run.json` |
| `--org URL` | `az`'s configured or detected organisation | Azure DevOps: passed to every `az` call as `--org` |
| `--timeout SECONDS` | 60 | per tracker call |
| `--links-later` | off | `plan` and `apply` neither check nor fill the item file, which is not in `--repo` yet: in a process `write-docs` writes it on the run's branch after the level approval, then runs `links` ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)) |

On GitHub each call is `gh api` with a JSON body on stdin: the repository's labels listed once
(`repos/{owner}/{repo}/labels --paginate`) and the missing ones created, each issue created with the label of its level
(`tracker.types`) and its own labels, and each child linked with `POST repos/{owner}/{repo}/issues/<parent>/sub_issues`
(`sub_issue_id` is the child's id, not its number). `gh` fills in `{owner}` and `{repo}` from the remote of `--repo`, or
from `GH_REPO`. In Azure DevOps each item is `az boards work-item create --type <tracker.types> --project
<tracker.project>`, with the body converted to HTML and the labels as `System.Tags`, then
`az boards work-item relation add --relation-type parent`. A task body must pass `doc_check.py --template task-ticket`
and start with its title as the H1, which leaves the body when it is sent. An item with an `id` in the plan exists
already: it is neither created nor linked, and its children are linked to it. Every call is a list run without a shell,
with a timeout.

Exit `1` when the plan is invalid (the schema, a key used twice, a parent of the same or a lower level, a task body,
an item file outside the repository or without its `Tracker:` line or Plan table), with nothing called; `3` when the
profile gives no usable tracker (`kind = "none"`, Azure DevOps without a project or `tracker.types`, a state file of
another tracker); `4` when the write is refused because `tracker.write` is `locked`; `5` when a tracker call failed:
what was written before it is in the state file and the item file, and a rerun continues from there.

### report.py

Renders the report of a run from its records into the run folder
([ADR 0014](../adr/0014-reports-are-rendered-from-records.md), [ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md);
[shared/record-format.md](../../shared/record-format.md#the-report)).

The runner calls this at the end of a process. A standalone skill saves `RUN_FOLDER/summary.md` with Write and
closes the run. To render a report on request, pass `--summary RUN_FOLDER/summary.md` to include that saved text.

```text
report.py RUN_FOLDER [--html auto|yes|no] [--summary FILE|-] [--lang en|sr]
```

| Flag | Default | What it does |
|---|---|---|
| `--html` | `auto` | `auto`: write `report.html` when the run's level is `architecture` or `epic`; `yes`: always; `no`: never. `report.md` is always written |
| `--summary FILE` | | the summary drawn at the top (for the runner, its two to four sentences followed by the Markdown from `run_folder.py reply`), and kept as `summary.md` in the run folder; `-` reads it from standard input (`--summary - <<'END_OF_SUMMARY'`), which a subagent uses because Claude Code refuses it the Write tool for a report file; without it the report says it is not written yet |
| `--lang` | the profile's `language.reports` in `run.json` (`docs` follows `language.docs`), else `en` | the language of every word the report writes itself, English or Serbian (Latin script); the records' content stays as written |

Prints `{"md": path, "html": path or null, "summary": path or null, "lang": "en" or "sr", "note": "<one line with the link, for the person's notes>"}`. Exit `1` when
`run.json`, the plan or a record fails its check (`record_check.py`, block cross-references included), with
`{"ok": false, "problems": [...]}`; `2` when the folder is not a run folder or a file cannot be read.

## Workflow hooks

| Command | Event | Output |
|---|---|---|
| `hooks/prompt_nudge.py` | UserPromptSubmit | Suggests the planner for requests that read as process work. |
| `hooks/handback_check.py` | Stop | Reads the event JSON on stdin. For an incomplete run hand-back, prints a JSON block decision with the missing lines. A complete reply, a correction turn or an error exits 0 silently. |

## The guard

### guard.py

The hook behind every skill's Never rules ([architecture/crosscutting.md](../architecture/crosscutting.md)). Claude
Code runs it from the `hooks:` block of a `SKILL.md`; it is not run by hand.

```text
guard.py pre SKILL [personal]      # on PreToolUse
guard.py post SKILL personal       # on PostToolUse, the data skills only
```

It reads the hook's JSON on stdin and prints a decision as JSON (`ask` or `deny`), or the cleaned tool output for
`post`, or nothing. Exit `1` on a usage error or an error of its own: Claude Code shows it and blocks nothing.

## Reading a repository

| Script | Usage | Flags and defaults |
|---|---|---|
| `ai_inventory.py` | `ai_inventory.py [REPO]` | `REPO` defaults to the current folder. What calls a model (an SDK, or plain HTTP to a model API's host, path or Ollama's port), with which settings, what the model can reach, and the agents started as programs (`claude -p`, `codex exec`, ...) with their permission flags and limits; never opens `.env` files |
| `audit_scan.py` | `audit_scan.py [REPO] [--path PATH] [--max-per-rule N]` | `--path`: a folder or file inside `REPO`, the top-level docs read as well; `--max-per-rule` (default 50): hits kept per rule, the counts keep the total |
| `boundary.py` | `boundary.py REPO [PATH ...]`, or `boundary.py --rules` | `PATH`: relative to `REPO`; for each, its deployable, contract surfaces and the tests that name it, and a `summary` with the deployables reached and the level the files alone show (`epic` across deployables); `--rules`: the four level rules of ADR 0020 |
| `code_graph.py` | `code_graph.py [REPO] [--depth N] [--layers L] [--tests] [--git] [--months N] [--max-files N]` | `--depth` (default 0, the whole name): keep the first N parts of a module name; `--layers` (default `domain,application,infrastructure,api`): from the innermost out; `--tests`: include test files; `--git`: add change coupling, hot spots and owners; `--months` (default 12); `--max-files` (default 40): ignore commits touching more files. JavaScript and TypeScript path aliases are followed through `js_aliases.py` |
| `js_aliases.py` | `js_aliases.py [REPO]` | the path aliases a JavaScript or TypeScript repository declares (tsconfig or jsconfig `paths` and `baseUrl`, the package.json `imports` field, Vite's `resolve.alias`, SvelteKit's `$lib` and `kit.alias`), each with its folder and source; `code_graph.py` and `codebase-map`'s `imports.py` import it |
| `containers.py` | `containers.py [REPO]` | what runs (the compose services; without a compose file, each .NET web, worker or console project that is not a test project, with its Dockerfile), what it talks to, what deployables share; a .NET project's framework from the nearest `Directory.Build.props` when the project does not set it; outside hosts leave out test files and the reserved names (`.test`, `.invalid`, `.example`, `.localhost`); setting names only, never values |
| `entry_points.py` | `entry_points.py [REPO]` | routes with the authentication each declares, app-wide authentication setup, listeners, queue consumers and publishers, pollers (a job table, a watched or drop folder, a scheduled job), published ports and command lines; test files skipped, `.env` files never opened |
| `sql_inventory.py` | `sql_inventory.py REPO [--checks]` | `--checks`: add review hits per family |
| `cloud_inventory.py` | `cloud_inventory.py [REPO] [--compare EXPORT] [--checks]`, or `cloud_inventory.py --from-export EXPORT` | `--compare`: drift against a saved export; `--from-export`: read an export instead of code; `--checks`: add review hits per family. Never opens `*.tfvars`, `*.tfstate` or parameter files |
| `incident_timeline.py` | `incident_timeline.py LOG [LOG ...] [--repo REPO] [--window H] [--since ISO] [--until ISO] [--detected ISO] [--mitigated ISO] [--resolved ISO] [--max-signatures N]` | `--repo`: list its commits before the first error; `--window` (default 72): hours before the first error that count as before; `--since`, `--until`: cut the window; `--detected`, `--mitigated`, `--resolved`: the minutes to each phase; `--max-signatures` (default 20) |

Each exits `2` when the repository or an input is not there.

## Data

| Script | Usage | Flags and defaults |
|---|---|---|
| `data_profile.py` | `data_profile.py PATH [PATH ...] [--max-rows N] [--grain TABLE K1,K2]` | `PATH`: `.csv`, `.tsv`, `.jsonl` or `.ndjson` files or folders; `--max-rows` (default 200000): rows profiled per file, all are counted; `--grain`: check that the columns are a key of the table. Prints counts, never a personal value |
| `measure.py` | `measure.py DATA SPEC.json` | `DATA`: a data file or a folder of them; `SPEC.json`: the measures (filters, window, dedupe, value, by) |
| `model_stats.py` | none | the statistics the data-scientist and ai-engineering scripts import; nothing to run |

## Prices

### cloud_prices.py

Prices a bill of materials against a provider's list prices, from saved tables or online.

```text
cloud_prices.py BOM.json --prices TABLE.json [--prices OTHER.json]
cloud_prices.py BOM.json --online [--timeout 20] [--max-file-mb 64] [--max-download-seconds 120]
```

| Flag | Default | What it does |
|---|---|---|
| `BOM` | | a bill of materials JSON file, or `-` for stdin |
| `--prices PRICES` | | a saved, dated price table; repeat it for several |
| `--online` | off | ask the provider's price list (endpoints in `shared/cloud/PROVIDER.json`); the guard asks first. Google Cloud's needs a key in `GOOGLE_CLOUD_PRICING_API_KEY`: without it its items come back `no_key`, with no price and no call |
| `--timeout TIMEOUT` | 20 | seconds per request or read |
| `--max-file-mb MAX_FILE_MB` | 64 | the largest price file to fetch |
| `--max-download-seconds MAX_DOWNLOAD_SECONDS` | 120 | the longest one price file, or one service's price pages, may take |

Exactly one of `--prices` and `--online`. Exit `1` when the bill of materials is invalid. Online, `tables` in the
output holds the rows behind the priced items as dated tables, in the shape `--prices` reads. An item that is not
priced says why in `status`: `not_found`, `ambiguous`, `unit_mismatch`, `too_large`, `too_slow`, `no_key`,
`key_refused` or `error`.

## Repository tools

| Tool | Usage | Flags and defaults |
|---|---|---|
| `tools/sync_shared.py` | `python3 tools/sync_shared.py [--check]` | copies each shared file into every skill whose `SKILL.md` names it; `--check` writes nothing and exits `1` when a copy is missing or differs |
| `tools/bump_version.py` | `python3 tools/bump_version.py patch\|minor\|X.Y.Z` or `--check` [`--root ROOT`] | moves the version every pack shares (ADR 0027) in every `plugin.json`, every marketplace entry and the top-level `version` of every `references/example-record.json`, changing nothing else; a whole version must be higher than the current one; when the packs disagree only a whole version above the highest is taken; `--check` prints the version and exits `1` when the packs disagree. JSON on stdout |
| `tools/skills_reference.py` | `python3 tools/skills_reference.py [--check]` | writes [skills.md](skills.md) from the marketplace, the pack manifests and the `SKILL.md` frontmatter; `--check` writes nothing and exits `1` when the file differs from what it would write (`make lint` runs it) |
| `tools/selection_check.py` | `uv run python tools/selection_check.py [--out DIR] [--budget USD] [-j N] [--model MODEL] [--only TEXT] [--runs N] [--all-tools]` | loads every pack and makes one model call per case in `tools/selection_cases.json`: real money. `--out` (default `$CLAUDE_PAGES_DIR/claude-role-skills/selection/<YYYY-MM-DD-HHMM>/`, `~/claude-pages` when the variable is unset): where `selection.json` goes; `--budget` (default 25): stop at this many dollars; `-j`, `--concurrency` (default 4); `--model` (default: the `claude` CLI's); `--only`: the cases whose id contains the text; `--runs` (default 1): runs per case; `--all-tools`: offer Claude's ordinary tools as well as Skill. After each case it removes the empty folder Claude Code made for the case's temporary folder under `projects/` in `$CLAUDE_CONFIG_DIR` (`~/.claude` when unset). Prints the summary |
| `tools/eval_table.py` | `python3 tools/eval_table.py [--root ROOT] [-o OUTPUT]` | sums the results under `plugins/PACK/evals/results/` into one Markdown page; `--root` (default `.`): the repository root; `-o`: write there instead of stdout |
| `tools/claude_eval.py` | `python3 tools/claude_eval.py --cases CASE [CASE ...] --out DIR [--repeats N] [--model MODEL] [--judge-model MODEL] [--judge-effort EFFORT] [--max-cost-usd USD] [--keep-going]` | Runs workflow cases serially with Claude (default `sonnet`, three repetitions, US$10 native ceiling per repetition). GPT grades each reply (default `gpt-6.2-sol`, medium effort). A failure or incomplete repetition stops its case unless `--keep-going` is set. Results go in a new or empty directory outside the checkout. See [The final measurement](../guides/testing.md#the-final-measurement). |
| `fixtures/build_fixture.py` | `python3 fixtures/build_fixture.py NAME TARGET` | builds the fixture `fixtures/NAME/` with its git history into `TARGET`, an empty or missing folder; stops with a message when the target is not empty or the history does not match `files/` |
