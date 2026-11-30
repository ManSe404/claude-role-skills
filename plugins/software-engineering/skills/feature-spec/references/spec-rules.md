# Writing an epic or feature file

The file is the lasting description of one work item (ADR 0016): the tracker holds the item, the repository holds
why it exists, what it changes and how anyone knows it is done. It is written once, before the tasks, and moves from
planned to shipped with the code.

## The level

`boundary.py --rules` prints the four rules of ADR 0020, highest first. The highest rule that holds wins:

| Level | The rule | What shows it in the code |
|---|---|---|
| architecture | a rule of ADR 0011 holds (a boundary between services, where data lives, the security model, the platform, no clean revert, several teams or repositories, a choice between technologies) | a new deployable or outside system, a changed contract between services, a new store |
| epic | several features, or work across several deployables | `boundary.py` reaches two deployables (`summary.hint`), or the request holds two capabilities a user sees |
| feature | one capability a user sees, or a new contract (an API, a message, a schema) | a new route, command, message or table; a new screen or report |
| task | one pull request in one deployable, with no new contract | everything else: no file, a task lives in the tracker |

Write the line exactly as the template has it, with the rule in the script's words, so a reader and `spec_check.py`
can hold it to ADR 0020:

```
Level: feature, by the rule "one capability a user sees, or a new contract (an API, a message, a schema)". Tracker: not written yet.
```

`Tracker:` stays: `tracker.py apply` writes the item's own link there after the yes. An epic an architecture decision
made links that ADR under Decisions and carries the label `arhitektura` in the work-item plan.

## The sections

- **Problem**: what is wrong or missing today, for whom, and how we know, in two to five sentences. Every claim has a
  source: a file and line, a document, a log line, a number someone gave.
- **Approach**: the idea in a few sentences and what changes for the user. Name the contract exactly (the route with
  its method and response, the message with its fields, the table with its columns) and say what stays as it is.
  Options that lost go to Decisions.
- **Acceptance criteria**: checkable statements, each `criterion: the test that proves it`. The test is an existing
  test (`tests/test_x.py::test_y`), a new one marked `(new)` with the name it will have, or a command whose output
  proves it. Never "works correctly" or "is fast": say what is observed, with a number where there is one.
- **Plan**: the table's header and no rows. `ticket-split` adds a row per task, `tracker.py` the links.
- **Decisions**: one line per ADR the item made or depends on, with the link; an option that lost, with why; or
  "None yet".
- **Status**: `planned`, with today's date and what is left before the work can start.
- **Open**: what is not decided or not known, each with who can answer it. What the code cannot show (who calls a
  route, what sits in front of a port, what another team will do) is a question here, never a claim elsewhere.

## Before the yes

`spec_check.py` must pass. The record carries the file whole, and the person reads it in the report. Only after their
yes does the file go to `docs/product/features/<item>.md`, the name short and in lowercase with hyphens, with one line
in `docs/roadmap.md` that links it.
