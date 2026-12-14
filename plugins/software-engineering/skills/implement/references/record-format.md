# Record format

A step of a process writes one record when it ends: JSON that the next steps, the runner and the report read. A record is not a page and is never drawn on its own; the report of the run is rendered from the
records. Skills move from pages to records one at a time, when a process takes them in; until then
they write pages as in `page-format.md`. How a skill moves is the section [Moving a skill to
records](#moving-a-skill-to-records); `codebase-map` and `arch-c4` moved first, then the other six steps of the
architecture assessment. A skill that changes code follows [Writing an executor skill](#writing-an-executor-skill),
the last section.

Before the step is done, check the record and fix every problem:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/record_check.py" RECORD.json
```

It prints JSON (`kind`, `ok`, `problems`, `warnings`), each problem with its JSON path, and exits 1 when there is
one. `record-schema.json` beside this file is the contract (JSON Schema, Draft 2020-12, unknown fields refused).

Every record, plan and `run.json` names the version of that contract it was written to, `"schema": "record/1"`, as
its first field. The schema lists the versions the checker reads; a file without the field, or with a
version the checker does not know (another pack wrote it), is refused. The number goes up when a file of the older
version would no longer pass; an optional field added keeps it.

## Where the record goes

Into the run folder, outside the repository:

```
$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/
  run.json                 the process, the profile it ran with, its status
  records/00-plan.json     the plan
  records/NN-<skill>.json  one record per step, numbered in the order the steps ran
  summary.md               the verdict and recommendation
  report.md                the rendered report (on request for a skill run alone)
  report.html              optional page, rendered only on request
  gates.json               consecutive failures per gate command, kept by gates.py --run (three in a row: blocked)
  work-items.json          the work-item plan ticket-split wrote, the input of tracker.py, its state file beside it
```

The run id is `<YYYY-MM-DD-HHMM>-<process>` in local time; a second run of the same process started in the same minute
gets `-2` after it, a third `-3`. A skill run on its own is a run of one step: its process is the skill.

## Adding the record to the run

`run_folder.py` beside `record_check.py` keeps the folder; nothing else writes `run.json`. Write the record anywhere
(the scratch folder, or straight into `records/` under its final name), then add it:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/run_folder.py" add RUN_FOLDER RECORD.json
```

It checks the record with `record_check.py` and refuses it, with the problems as JSON and exit 1, when the check
fails, when its `run` is another run's id, when its `step` is already in the folder (a plan may replace one that still
waits for approval, before any step ran), when it is a step record and the run's plan still waits for the person's
approval, when the run is closed (done or cancelled), or when its cost is in another currency than the records before
it. Otherwise it writes the record as
`records/NN-<skill>.json`, from its `step` and `skill`, and updates `run.json`: `records`, `cost` (the totals) and
`status` (a step that ends `done` leaves the run `running`; `blocked` and `needs-approval` carry over). It warns,
without refusing, when the record reads a file the folder lacks or when the plan gives its step to another skill. A
step run again takes the next free number, never the old one.

The other commands, for the runner and for any runner that continues a run:

```bash
python3 run_folder.py new REPO PROCESS [--level L] [--profile-json FILE] [--git PATH]   # the folder and run.json
python3 run_folder.py approve RUN_FOLDER --by WHO [--point P] [--note T]   # the person's yes at a point of the plan
python3 run_folder.py cost RUN_FOLDER NN --tokens N [--money X] [--minutes M]   # what step NN spent, by the runner
python3 run_folder.py status RUN_FOLDER                                    # last record, next step, open items, totals
python3 run_folder.py close RUN_FOLDER --status done|blocked|cancelled
python3 run_folder.py list REPO                                            # the runs of a repository, newest first
python3 run_folder.py tidy REPO|--all [--days N] [--dry-run]               # closed runs reduced to their output
```

`new` makes the folder under `$CLAUDE_PAGES_DIR` (`~/claude-pages` when it is unset), writes `run.json` with status
`planned` and prints the run id, the folder and `run.json`; `--profile-json` takes what `profile.py` printed, and
`--git` the repository's working copy, whose commit (`git rev-parse HEAD`, with a timeout) goes into `run.json` as
`commit`, so the report's header names it; when git cannot say, `new` warns and records none. `status` checks every record again and reports the
last one, the next step it proposes, the plan's steps not yet recorded, the records still blocked or waiting for
approval, the open items and the cost totals. With a plan, `close --status done` needs a valid record on disk for
each planned step number and skill, a `done` latest attempt and no pending approval. A run closed `blocked`
reopens when a record is added. `cost` writes
what a step spent into its record, as the runner measured it (the Agent tool gives each subagent's usage with its
answer, while the subagent cannot see it): `--tokens` replaces the record's tokens, `--money` and `--minutes` theirs
only when given; it checks the record again, sums `run.json`'s totals again and refuses a closed run or the plan.
`tidy` keeps of a run only what it delivered: a run closed `done` or `cancelled` more than `--days` ago (7 by default)
keeps `run.json`, `summary.md` and `report.md`, and loses `records/`, `gates.json`, `report.html`, `mission.toml`,
`mission-status.txt` and `work-items.json`; `report.md` goes too when the run opened a pull request, which is then its
output. `run.json` gains `tidied` and the pull requests' addresses in `pull_requests` first. Open and blocked runs are
left as they are; the runner tidies the repository's runs at the end of each run.

## The record

```json
{
  "schema": "record/1",
  "run": "2026-11-29-1015-architecture-assessment",
  "step": "02",
  "skill": "code-audit",
  "version": "0.4.9",
  "started": "2026-11-29T10:31:40+01:00",
  "ended": "2026-11-29T10:52:10+01:00",
  "input": {"ask": "Review the code of acme-index as it stands.", "reads": ["00-plan.json", "01-codebase-map.json"]},
  "facts": {"scope": "acme-index at acd5c88", "files_read": 17},
  "findings": [
    {
      "title": "Re-index deletes the document before it embeds the new version",
      "where": {"file": "src/acme_index/store.py", "line": 59},
      "severity": "high",
      "evidence": "The DELETE commits before the embedder runs.",
      "tag": "fact",
      "fix": "Embed first, then delete and insert in one transaction."
    }
  ],
  "decisions": [],
  "open": ["Whether the embedding service retries on its side."],
  "verdict": {"text": "Not safe to build on yet.", "tone": "bad"},
  "section": {
    "title": "Code audit",
    "stats": [{"label": "Files read", "value": 17, "tone": "info"}],
    "blocks": [{"type": "list", "title": "Not covered", "items": ["A security review of the code."]}]
  },
  "status": "done",
  "next": {"skill": "test-gap", "why": "Four findings have no test that would catch them."},
  "cost": {"tokens": 212000, "money": 2.9, "currency": "USD", "minutes": 20.5}
}
```

A whole run folder with a plan, a record and `run.json` is under `tests/data/runs/` in claude-role-skills.

| Field | What it holds |
|---|---|
| `schema` | the contract and its version, `record/1` |
| `run`, `step`, `skill`, `version` | the run id, the step's two digits (`01` on; `00` is the plan), the skill, its pack's version |
| `started`, `ended` | ISO 8601 with a UTC offset, each read from the clock (`date -Iseconds`) when the step starts and when it writes the record, never worked out; `ended` is not before `started`, and `run_folder.py add` refuses a time later than its own clock |
| `input` | `ask`: what the step was asked, in the words it got; `reads`: the file names of the earlier records it read, an empty list when none |
| `facts` | what the scripts counted, under keys the skill names; the joining keys of the page facts (`scope`, `regions`, `data`, `components`, `costs`, `assumptions`, `specialists`, `budget`) keep their page shape |
| `findings` | each: `title`, `where`, `severity` (high, medium, low, info), `evidence`, `tag` (`fact`: read or counted and shown; `guess`: not checked); optional `fix`, `status` (open, accepted, declined, fixed) and `reason` |
| `decisions` | each: `title`, `chosen`, optional `because` and `adr` (where the ADR draft is) |
| `open` | what is still open, one line each; an empty list when nothing is |
| `verdict` | `text` and `tone` (ok, warn, bad, info), as on a page |
| `section` | the data of this skill's part of the report, below |
| `work` | what an executor changed: `branch` (always `run/<run-id>`), `commit`, `files`, `tests` [{`command`, `result`: pass, fail, error; `summary`}], `pull_request` (its address, once opened), `publish` (the pull request it wrote and left for the runner, below) and `rolled_back` when the change was taken back (below); analysis skills leave it out |
| `status` | `done`, `blocked` (say why in `verdict` and `open`) or `needs-approval`. An executor whose change is committed with its gates passing is `done`: the push and the pull request wait for the plan's merge approval, not for the step, and a step left at `needs-approval` keeps the run from closing |
| `next` | the step this one proposes: `skill` and `why`; the planner decides whether it runs |
| `cost` | `tokens`, `money`, `minutes`; `currency` is USD when left out |

`facts`, `findings`, `decisions` and `open` are always there, empty when there is nothing, so a reader never has to
guess whether a step looked. Decisions and open items are the record's own fields, never `facts.decisions` or
`facts.open`.

**A change taken back**: `work.rolled_back` holds `at` (when), `why` (a sentence or two) and `commit`
(the commit that took it back); `work.commit` stays the commit of the change. The step whose change it was writes it
before its record, so `at` lies between the record's `started` and `ended`, and the two commits differ. Taking a change
back after its run ended is new work, in a run of its own. The report opens its Problem section on it.

**A pull request left for the runner**: an executor never pushes or opens its pull request.
`work.publish` holds `title`, `body` (the description, in Markdown) and `commands`, which the runner runs in order, in
the repository or the run's worktree, after the person's merge approval: the push of `run/<run-id>`, then the command
that opens the pull request against the profile's `git.target`; a command that ends in `--body-file -` takes `body` on
its standard input. Every command names the run's branch, one of them pushes it, and none merges or forces (`gh pr
merge`, `git merge`, `--force`, `-f`, a `+` refspec): the check refuses the rest. Once the commands ran, the runner
writes the address `gh pr create` printed into the record, `run_folder.py published FOLDER NN --url ADDRESS`, which
sets `work.pull_request` and checks the record again; the report says the pull request waits for the merge approval
until `pull_request` holds its address, and then shows the address. Both fields are optional, so the version stays
`record/1`.

**A finding's place** is a file in the repository, `{"file": "src/x.py", "line": 12}`, or a document,
`{"document": "docs/design.md", "line": 40}`, each relative to its root; `line` is left out when the finding is
about the whole file. A finding without a place is refused.

**Paths** follow the page rule: nothing that exists only on the machine that ran the step (no `/home/<user>/…`,
`/tmp/…` or scratch folder, no one's folder layout); a place in the repository is relative to its root.

## The section

Each skill has a section template: what its part of a report shows, alone for a run of that one skill,
as a chapter in a process report. `section` is that part's data:

- `title`, and an optional `intro`;
- `stats`: the page's key numbers, 3 to 6 of them, [{`label`, `value`, `note`, `tone`}];
- `blocks`: page blocks, exactly as `page-format.md` defines them (`table`, `graph`, `steps`, `chart` and the rest).

The report draws `verdict`, `findings`, `decisions` and `open` from their own fields, so the section does not repeat
them: it holds what only this skill shows, such as the promises table and the call graph of `code-audit`. A finding
therefore lives in `findings` alone, never in a `findings` block of the section: the report lists it in the step's
chapter, counts it, lifts it to the top when it is high and compares its place with the other steps' findings.
`record_check.py` checks the blocks against the page schema and, when `render_page.py` sits beside it, their
cross-references too (edge ends, ids, totals). A skill that writes records draws no page of its own: the report
draws every page, so the cross-references are checked at report time in any case. `report.py` checks every
record with `record_check.py` and `render_page.py` beside it, and a record whose blocks break a cross-reference stops
the report with exit 1, even when the step's own check skipped them because its skill carries no renderer.

## The report

The runner renders a process report from the run folder. A skill run alone renders one only
when the person asks for a report, passing its saved summary with `--summary RUN_FOLDER/summary.md`.

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/report.py" RUN_FOLDER [--html auto|yes|no] [--summary FILE|-] [--lang en|sr]
```

It checks `run.json`, the plan and every record (exit 1 with the problems when one fails), then writes `report.md`
at every level. Offer the HTML page and use `report.py RUN_FOLDER --html yes` only when the person asks for it.
Both `--html auto` (the default) and `--html no` write Markdown alone. The JSON output gives the `md`,
`html` and `summary` paths, the report language (`lang`) and a `note` with the report link. The `html` path is null
unless a page was rendered. The `summary` path is null when the report has no summary. `--summary FILE` is the summary and the recommendation the model wrote, in plain paragraphs with the inline
marks of `page-format.md`; `--summary -` reads it from standard input (`<<'END_OF_SUMMARY'`), which a subagent uses,
because Claude Code refuses it the Write tool for a report file. Either way the script keeps the text as
`RUN_FOLDER/summary.md`. A later render uses that saved summary by default. If none exists, the report says so.
The same records and summary give the same report, byte for byte.

The report is in the language of the profile in `run.json`, `language.reports` (`docs` follows `language.docs`), or of
`--lang`; English when neither says. English and Serbian (Latin script) exist. Every word the report writes itself is
in that language: headings, labels, sentences, counted words, and the words `render_page.py` writes around a page
(the verdict's label, the tone labels, a finding's fix). What the records hold stays as it was written, and so do the
words inside a drawing of a record's section (graph, flowchart, decision, architecture, nested, model, chart), which
`render_page.py` writes in English.

`report-templates.json` (beside the script, in `references/` in a skill) holds the templates, and the script
chooses the situational sections from the records:

- `bases`: the sections of each family, in order; Problem and approach is always first, the records always last;
- `levels`: the sections a level adds, each in the families where it fits (`families`), covered by the records of its
  skills or, with `covered_by` `data`, by any record that holds what it reads, and naming the record fields it reads
  (`reads`). The architecture level has services (`facts.components`), development, security, and data
  (`facts.data`), cloud (`facts.components`, `facts.regions`, `facts.costs`) and AI (`facts.components`,
  `facts.costs`) when a record of one of their skills is there. The epic level has the features planned (`facts.features`, in decision and plan and in
  documentation) and the dependencies between deployables (`facts.components`, `facts.dependencies`, in assessment and
  in decision and plan). The feature level has the acceptance criteria (`facts.criteria`, each with the last result of
  the test it names, from `work.tests`) and the contract changes (`facts.contracts`). The task level has the change
  (`work`: branch, commit, files, whether it was taken back), its tests (`work.tests`) and its pull request
  (`work.pull_request`, with the profile's target branch and the plan's merge approval), in execution and, but for the
  tests, in documentation. An area may name `expects`, skills of the catalogue it needs, each with a sentence the
  report adds under "What this run did not cover" while no record of that skill is in the run and the plan does not
  still wait for it (the security area expects `security-audit` and `threat-model`); `not_covered` is what no skill
  of the catalogue covers yet;
- `reads`: what each `facts.<key>` a level reads draws, a table whose columns are keys of the fact's items. The keys
  that join pages (`components`, `data`, `regions`, `costs`) keep their page shape; `features` [{`name`, `status`,
  `tracker`}], `dependencies` [{`from`, `to`, `how`}], `criteria` [{`criterion`, `test`}] and `contracts`
  [{`contract`, `change`, `where`}] are keys a skill names, which the schema does not check, so the report draws only
  the items that are objects;
- `chapters` and `skills`: the section template of every skill, from its archetype: the order in which the step's
  verdict, findings, section blocks, decisions, work, open items and proposed next step are drawn;
- the situational sections, drawn only when the records hold their data (or always, where a base says so): Changes (a record with `work`), Conflicts
  (two steps' findings at the same place with another severity or title, or a gate whose last result in `gates.json`
  differs from the last record that ran it), Decisions and security (decisions, and every high finding lifted to the
  top) and Problem (a step `blocked`, a gate at three failures in a row in `gates.json`, or a change taken back,
  `work.rolled_back`); Changes also lists the changes taken back;
- `labels`, `nouns` and `renderer`: every word the report writes itself, as en/sr pairs (a counted word has two forms
  in English, three in Serbian), and titles, intros and the legend are pairs too.

A run without a plan is a run of one skill: its report is the header, the problem and approach, the skill's section
and the records.

## The plan

The planner writes the plan as the run's first record, `records/00-plan.json`. It has the
header of a record (`schema`, `run`, `step` `00`, `skill`, `version`, `started`, `ended`, `input`, `open`, `status`, `cost`)
and:

| Field | What it holds |
|---|---|
| `template` | `name`, `chosen_by` (`name`: started by name; `rule`: a written rule picked it; `person`: the person chose between two proposals) and `why` (the rule, or the person's reason) |
| `family` | the template's family: assessment, decision-and-plan, execution or documentation today |
| `level` | `name` (architecture, epic, feature, task) and `rule`, the rule that set it |
| `steps` | each: `step`, `skill`, `reads` (record file names: the plan or an earlier step), optional `phase` and `parallel`: steps with the same `parallel` run at once and never read each other |
| `deviations` | each step added, dropped or swapped against the template: `action` (add, drop, swap), `skill`, `replaces` for a swap, `why` |
| `gates` | each: `name`, `after` (a step of the plan), `check` (the command, or the step whose verdict decides) |
| `approvals` | each: `point` (plan, level, scope, merge), `status` (pending, approved, declined), optional `at` and `note`; the plan point is always there |
| `estimate` | the cost line before the run, shaped like `cost` |

The plan's `status` is `needs-approval` until the person approves the plan, then `done`. `run_folder.py approve`
makes that change: it marks the plan point `approved` with the time and who gave it (in `note`), sets the plan `done`
and the run `approved`; at another point (`--point level`, `scope`, `merge`) it marks that approval and sets the run
`running`. The planner drafts the plan from its process template with `process_check.py plan`, and
`process_check.py check-plan` holds a plan to that template. A planning step's record (`solution-brief` for
a brief) given with `plan --record` decides the conditions it names in `facts.areas` (`area`, `needed`, `why`), in
place of the files, and a step dropped for it carries its `why`.

## run.json

The runner writes it at the top of the run folder through `run_folder.py`: `schema` (`new` writes
the version the checker writes to), `run`, `process` (the
run id ends in it, or in it and `-N`), `repo` (the repository's name, not its path), `profile` (`name`, and
`settings`, the merged profile as `profile.py` returned it, checked against `profile-schema.json`), `status`
(planned, needs-approval, approved, running, blocked, done, cancelled), `started`, and optional `ended`, `commit` (where the run
started, from `new --git`), `branch` (`run/<run-id>` when the run has a worktree), `level` (architecture, epic, feature or task; the
plan sets it), `records` (the record files in `records/`, in step order) and `cost` (the sum of the records' costs,
the plan's included). For a block outside a step record, `close --status blocked --reason TEXT` keeps the step and
reason in `blocked_reason` until the run reopens. `tidy` adds `tidied` (when it removed the trail) and `pull_requests`
(the addresses of the pull requests the run opened) to a closed run; `records` then lists files that are gone.

## What the check looks at

`record_check.py FILE --kind record|plan|run`; without `--kind`, a file named `run.json` or with a `profile` is a
run, one with a `template` a plan, anything else a record. Problems: every break of the schema (a missing or unknown
`schema` version among them, with a hint), then a step that ends before it starts, a record that reads one written
after it, a file named for another step or skill, work on a branch that is not the run's, a change taken back outside
the step's own time or by the commit of the change itself, a plan step that reads a later step or one of its own
parallel group, a gate after a step the plan lacks, a swap without `replaces`, a plan `done` before its approval, a
run id that does not end in its process (or in its process and `-N`). Warnings: a file not named as in a run folder,
and block cross-references skipped when `render_page.py` is not beside the script.

## Moving a skill to records

A skill moves when a process takes it in, and the ten steps of the architecture assessment
(claude-role-skills, roadmap phase 2, item 1; the two security steps were born on records) show the result:
`codebase-map` and `arch-c4` a map, `code-audit`, `dependency-audit`, `test-gap`, `data-review`, `cloud-review`,
`ai-review`, `security-audit` and `threat-model` a review. Every analysis step and every
script call stays as it is; only what the skill hands over changes. In one pull request per pack:

1. **Output becomes the section template.** The section opens with "One step record and no page of its own", links this file and `references/example-record.json`, and has the line
   `` Section template: `<archetype>` ``: the archetype the page declared, the skill's entry under `skills` in
   `report-templates.json`. Then what `section` holds (`title`, an `intro`, the `stats`, the titled `blocks` in their
   order) and what goes in the record's own fields: `findings` (each with its place and `fact` or `guess`), `open`,
   `verdict`, `facts` (with the joining keys the archetype asks for, such as `components` on a map), `next`, and
   the header as in step 3. The `Page archetype:` line, `render_page.py --check` and the render line go. What the
   page showed as a `findings` block, `facts.open` or `facts.decisions` moves to `findings`, `open` and
   `decisions`; the section never repeats them.
2. **Two ways to run.** `Input` ends with "In a process the runner also gives a run folder, a step number and the
   records to read." The last steps read, with the skill's name and its level (`architecture` for a skill that reads
   a whole system or service, otherwise the level of its work; for research, such as the `ds-` skills, the level of
   the decision it feeds):

   ```
   N. The run. In a process the runner gave a run folder and the step `NN`. Alone, make a run of one step:
      `python3 "${CLAUDE_SKILL_DIR}/scripts/run_folder.py" new <repo> <skill> --level architecture --git REPO`
      prints the run id and the folder and records the commit REPO is at; the step is `01`.
   N+1. Write the record (Output) as `RUN_FOLDER/records/NN-<skill>.json`, with that run id and the records you
      read in `input.reads`, check it with `python3 "${CLAUDE_SKILL_DIR}/scripts/record_check.py" RECORD.json`, fix
      every problem, and add it: `run_folder.py add RUN_FOLDER RECORD.json`.
   N+2. In a process, answer with the record's path. Alone, use Write to save `RUN_FOLDER/summary.md` (the verdict
      and what to do first, three to six sentences from the record). Close with `run_folder.py close RUN_FOLDER --status done`.
      In two to four sentences, give the verdict, what to do first, and the record and summary paths.
      Only if the person asks for a report, run
      `python3 "${CLAUDE_SKILL_DIR}/scripts/report.py" RUN_FOLDER --summary RUN_FOLDER/summary.md` and give its path.
   ```

   `<repo>` is the repository's name and `REPO` its folder; a skill that reads no repository (a brief) leaves
   `--git` out. Write saves the summary directly, so it is ready at hand-back or for a later report request.
   A requested report is Markdown at every level. Offer the HTML page and add `--html yes` only if requested.
   A skill that ended in a note (`page-format.md`) gives the Markdown path first when reporting.
   When a repository change needs approval (the diagrams of `arch-c4`, the first tests of `test-gap`, the ADR
   drafts of the deciding skills), a process step records the pending approval in `open`. A skill run alone
   asks at hand-back. `Reads` adds "in a run, the records the runner names". `Writes` becomes "the record in
   the run folder and, run alone, its `summary.md` and any requested report". The runner renders the process report.
3. **The header.** `schema` is the record contract's version, `record/1` today; `version` is the pack's
   version (`${CLAUDE_SKILL_DIR}/../../.claude-plugin/plugin.json`);
   `started` and `ended` carry a UTC offset and are read from the clock, `date -Iseconds` when the step starts and
   again when it writes the record, never worked out or rounded (`run_folder.py add` refuses a time later than its
   clock); `status` is `done`, or `blocked` with the reason in
   `verdict` and `open`; `cost` is what the step spent as far as the session shows it, tokens and money 0 when it
   does not, minutes from `started` to `ended`. In a process the runner then writes the subagent's tokens into it
   with `run_folder.py cost`.
4. **A document for the repository.** When the skill's work includes a document the repository keeps (the Mermaid
   diagrams of `arch-c4`, the ADR drafts of `ai-pattern`, `data-platform`, `arch-style`, `arch-evolve` and
   `cloud-design`, the DDL draft of `data-model`), the record carries it whole: one `code` block per file, `where` its place in the repository
   (`docs/diagrams/context.md`, `docs/adr/0001-<title>.md`), `code` the file as `doc_check.py --template` passed it
   when a template covers it, and a decision's `adr` names the ADR draft's place. Run alone, the
   skill asks at hand-back and writes the text unchanged on the person's own yes; in a process the yes comes
   after the report, so `open` says the document waits for it.
5. **The example.** `references/example.json` gives way to `references/example-record.json`: run the skill's
   scripts on the fixture the example page came from, carry the checked content over, check every number against the
   scripts and every place against the fixture by hand, and pass `record_check.py`. It is a run alone: step `01`,
   `input.reads` empty, the pack's new version. The tests render it as a one-step run with the skill's own copies of
   `run_folder.py` and `report.py`.
6. **The evals.** Shell commands cannot write files in the eval sandbox, so `run_folder.py` and `report.py` cannot
   run there. The prompt asks for the run folder's files under `./pages/<repo>/runs/<run id>/` with the Write tool
   (`run.json` and `records/01-<skill>.json`), the record checked with `record_check.py`, and no report.
   `page-made` becomes `record-made` (`file_exists` on `pages/**/records/01-<skill>.json`), `record-checked` is
   added (`tool_used` on `Bash`, `record_check\.py`), and an `llm` grader that speaks of a page speaks of the record.
7. **The sync markers.** The SKILL.md names `record_check.py`, `scripts/run_folder.py` and `scripts/report.py`,
   written as in step 2, and `doc_check.py` when it writes a document from a template; then
   `python3 tools/sync_shared.py` copies the checker, the run folder script and the report renderer with their schemas,
   formats and templates. The renderer and the page format stay in the skill, because `report.py` draws with them.
8. **The rest of the change.** The skill joins the list of record skills in `tests/test_page_schema.py`, whose
   tests then hold it to no archetype and no example page, the section template, both ways to run and the example
   record. Move the shared version of every pack (`python3 tools/bump_version.py patch`), change the pack's
   description where it says every skill ends in a page, regenerate `docs/reference/skills.md`
   (`python3 tools/skills_reference.py`), and update the pack's page in `docs/product/features/` and roadmap phase 2,
   item 1.

## Writing an executor skill

An executor changes code, tests or documents on the run's branch: `fix` is the first,
`implement` (a task ticket), `write-tests` (a test-gap record's first tests; a test that fails today stays failing
and the step ends `needs-approval`), `write-docs` (the documents a step drafted) and `upgrade-deps` (one dependency
upgrade wave) follow it, and so does `iac-change` (infrastructure code, in cloud-architect; claude-role-skills, roadmap phase 5,
item 2). It is born on records, so the pattern above holds, steps 1 to 8: its section template, both ways to run
(at the task level for a change of one pull request), the header, the example and the eval. These hold besides, as
`fix` shows them:

1. **It says so.** A line after the job: `Executor skill: it changes code only in the run's worktree,
   $CLAUDE_WORKTREES_DIR/<repo>/<run-id>/, on run/<run-id>.` The tests find the executors by that
   line and hold them to this section.
2. **The guard in executor mode.** The hook runs `guard.py pre <skill> executor` (the form `tests/test_skill_files.py`
   holds). During the skill's turn a change needs no click inside a run's worktree, the pages folder and a temp
   folder, and is refused anywhere else, the person's own working copy among them; a git push, every `gh` call that
   talks to GitHub, and the git commands that leave or rewrite the branch (merge, rebase, pull, switch, branch, tag,
   worktree, `checkout -b`) are refused everywhere, and so is a cloud account: the cloud command lines, `terraform`
   or `tofu` `plan`, `apply`, `import`, `state` and the like, and a read of state, variable or parameter files or of
   the credential folders in the home folder. The SKILL.md names `scripts/worktree.py`, whose copy beside the
   guard gives the worktree root and the form of a run id.
3. **The worktree.** An executor starts on an approved plan, or run alone on the person's own request. In
   a process the runner gives the worktree; when it is missing, `worktree.py status REPO RUN_ID`, then `create`. Every
   edit and command works in the `path` it printed, git as `git -C WORKTREE`, and never in the person's working copy
   or on another branch. Alone, the run is `run_folder.py new <repo> <skill> --level task --profile-json profile.json
   --git REPO`, so `run.json` holds the profile the gates and the commit read.
4. **The gates, before and after.** Before the change, `gates.py run WORKTREE --profile-json RUN_FOLDER/run.json`
   without `--run`, so the round is not counted: exit 3 or 4 (no usable gate, a target missing), or a gate that fails
   on the unchanged base, is `blocked` with nothing changed, and what is missing is proposed as a separate pull
   request. After each commit, the same with `--run RUN_FOLDER`, which counts failures in `gates.json`; a
   fail goes back into the change, within what the plan approved.
5. **Retries, `blocked` and `rolled_back`.** When `gates.py` says `blocked` (three failures in a row), the executor stops: it takes its change back (`git -C WORKTREE revert --no-commit BASE..HEAD`, then one
   commit), writes `work.rolled_back` (`at`, `why`, that commit) and status `blocked`, with the gate and its
   last lines in `open`; the runner goes back to the planner. It never runs a fourth round.
6. **The commit.** Only the files it means to change, in the profile's `git.commit` convention, with its
   `work_item_ref` for the item the ask or the plan names, in the profile's `language.docs`.
7. **`work`.** `branch` (`run/<run-id>`, which the check holds), `commit` (the last), `files` (`git diff --name-only
   BASE..HEAD`), `tests` (every test it ran: the one that shows the problem, on the base and on the change, then each
   gate round as `gates.py` printed it; `command` is copied as it was run, its environment variables included, so it
   runs again from the worktree, and where it ran and what it showed go into `summary`, never into `command`), `publish`, and `rolled_back` when step 5 took the change back.
8. **The section is the pull request's description**: section template `report`, the blocks a reviewer
   reads (for `fix`: Problem, Cause, Change with the diff, Tests, Work item). A requested report for a standalone
   task renders that description in Markdown.
9. **No push without the merge approval**. `work.publish` (above) holds the title, the body and the
   commands; the runner runs them after the person's merge approval and writes the address into the record with
   `run_folder.py published` before the run closes. Run alone, the skill asks at hand-back and runs them on the
   person's own yes in their next message, when its guard has stepped aside, and gives the address. The merge is
   always the person's; then `worktree.py remove` (the branch stays until it is merged).
10. **The rest.** `facts.worktree` is written `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>`, never the machine's path;
    `next` is the review of the change (`change-review`; `cloud-review` on the branch for `iac-change`, whose own
    checks beside the gates are the offline validators of `iac_validate.py`, a missing one recorded, never a pass); the eval's sandbox cannot write with shell, so it checks that
    the skill asked for the worktree, left the person's copy untouched and wrote a record; a template that uses the
    executor sets `changes_code = true`, a `gates` gate after it and the merge approval, which `process_check.py`
    holds. The runners (`run`, `run-plan.js`, `mission_from_plan.py`) treat a plan as changing code when it holds an
    executor step, and each keeps the list of executors, which a test holds to the skills with the line above.
