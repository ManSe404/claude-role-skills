# Record format

A step of a process writes one record when it ends: JSON that the next steps, the runner and the report read
(ADRs 0010, 0012). A record is not a page and is never drawn on its own; the report of the run is rendered from the
records (ADRs 0014, 0022). Skills move from pages to records one at a time, when a process takes them in; until then
they write pages as in `page-format.md`.

Before the step is done, check the record and fix every problem:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/record_check.py" RECORD.json
```

It prints JSON (`kind`, `ok`, `problems`, `warnings`), each problem with its JSON path, and exits 1 when there is
one. `record-schema.json` beside this file is the contract (JSON Schema, Draft 2020-12, unknown fields refused).

## Where the record goes

Into the run folder, outside the repository (ADR 0019):

```
$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/
  run.json                 the process, the profile it ran with, its status
  records/00-plan.json     the plan
  records/NN-<skill>.json  one record per step, numbered in the order the steps ran
  report.md, report.html   the report rendered from the records
  gates.json               consecutive failures per gate command, kept by gates.py --run (three in a row: blocked)
```

The run id is `<YYYY-MM-DD-HHMM>-<process>`. A skill run on its own is a run of one step: its process is the skill.

## The record

```json
{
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
| `run`, `step`, `skill`, `version` | the run id, the step's two digits (`01` on; `00` is the plan), the skill, its pack's version |
| `started`, `ended` | ISO 8601 with a UTC offset; `ended` is not before `started` |
| `input` | `ask`: what the step was asked, in the words it got; `reads`: the file names of the earlier records it read, an empty list when none |
| `facts` | what the scripts counted, under keys the skill names (ADR 0001); the joining keys of the page facts (`scope`, `regions`, `data`, `components`, `costs`, `assumptions`, `specialists`, `budget`) keep their page shape |
| `findings` | each: `title`, `where`, `severity` (high, medium, low, info), `evidence`, `tag` (`fact`: read or counted and shown; `guess`: not checked); optional `fix`, `status` (open, accepted, declined, fixed) and `reason` |
| `decisions` | each: `title`, `chosen`, optional `because` and `adr` (where the ADR draft is) |
| `open` | what is still open, one line each; an empty list when nothing is |
| `verdict` | `text` and `tone` (ok, warn, bad, info), as on a page |
| `section` | the data of this skill's part of the report, below |
| `work` | what an executor changed: `branch` (always `run/<run-id>`), `commit`, `files`, `tests` [{`command`, `result`: pass, fail, error; `summary`}], `pull_request`; analysis skills leave it out |
| `status` | `done`, `blocked` (say why in `verdict` and `open`) or `needs-approval` |
| `next` | the step this one proposes: `skill` and `why`; the planner decides whether it runs |
| `cost` | `tokens`, `money`, `minutes`; `currency` is USD when left out |

`facts`, `findings`, `decisions` and `open` are always there, empty when there is nothing, so a reader never has to
guess whether a step looked. Decisions and open items are the record's own fields, never `facts.decisions` or
`facts.open`.

**A finding's place** is a file in the repository, `{"file": "src/x.py", "line": 12}`, or a document,
`{"document": "docs/design.md", "line": 40}`, each relative to its root; `line` is left out when the finding is
about the whole file. A finding without a place is refused.

**Paths** follow the page rule: nothing that exists only on the machine that ran the step (no `/home/<user>/…`,
`/tmp/…` or scratch folder, no one's folder layout); a place in the repository is relative to its root.

## The section

ADR 0022 gives each skill a section template: what its part of a report shows, alone for a run of that one skill,
as a chapter in a process report. `section` is that part's data:

- `title`, and an optional `intro`;
- `stats`: the page's key numbers, 3 to 6 of them, [{`label`, `value`, `note`, `tone`}];
- `blocks`: page blocks, exactly as `page-format.md` defines them (`table`, `graph`, `steps`, `chart` and the rest).

The report draws `verdict`, `findings`, `decisions` and `open` from their own fields, so the section does not repeat
them: it holds what only this skill shows, such as the promises table and the call graph of `code-audit`.
`record_check.py` checks the blocks against the page schema and, when `render_page.py` sits beside it, their
cross-references too (edge ends, ids, totals).

## The plan

The planner writes the plan as the run's first record, `records/00-plan.json` (ADRs 0012, 0015, 0020). It has the
header of a record (`run`, `step` `00`, `skill`, `version`, `started`, `ended`, `input`, `open`, `status`, `cost`)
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

The plan's `status` is `needs-approval` until the person approves the plan, then `done`.

## run.json

The runner writes it at the top of the run folder (ADRs 0019, 0022): `run`, `process` (the run id ends in it),
`repo` (the repository's name, not its path), `profile` (`name`, and `settings`, the merged profile as `profile.py`
returned it, checked against `profile-schema.json`), `status` (planned, running, needs-approval, blocked, done, cancelled), `started`, and optional
`ended`, `commit` (where the run started) and `branch` (`run/<run-id>` when the run has a worktree).

## What the check looks at

`record_check.py FILE --kind record|plan|run`; without `--kind`, a file named `run.json` or with a `profile` is a
run, one with a `template` a plan, anything else a record. Problems: every break of the schema, then a step that
ends before it starts, a record that reads one written after it, a file named for another step or skill, work on a
branch that is not the run's, a plan step that reads a later step or one of its own parallel group, a gate after a
step the plan lacks, a swap without `replaces`, a plan `done` before its approval, a run id that does not end in its
process. Warnings: a file not named as in a run folder, and block cross-references skipped when `render_page.py`
is not beside the script.
