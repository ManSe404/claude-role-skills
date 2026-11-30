# Splitting a feature into tasks, or an epic into features

A feature is one capability a user sees, or a new contract. A task is one pull request in one deployable, with no new
contract (ADR 0020). The split turns the first into a list of the second that can be built, reviewed and merged one at
a time, each leaving the main branch working.

## How to cut

- **One pull request.** A reviewer reads it in one sitting and it merges on its own. When a task needs another to be
  merged first, say so under Notes and order them.
- **One deployable.** `boundary.py` names the deployable of every path. A task whose paths reach two is two tasks, or
  the work is a feature or an epic and goes back to `feature-spec`.
- **No new contract.** The feature file's Approach names the contract (a route, a message, a schema). The task that
  builds it implements that contract and nothing beyond it; a task that would need another route, field or table goes
  back to `feature-spec`. `split_check.py` lists the contract surfaces each task touches, so the reader can hold each
  one to the feature file.
- **Every criterion proved.** Each acceptance criterion of the feature is proved by the test of one task. A task may add
  its own criteria (an edge case, a harness), never drop one of the feature's.
- **Order.** Tests of existing code a task builds on come first; then the change that delivers the capability, with
  the documents it makes wrong in the same pull request; documents written for other readers come last. Two tasks
  that touch the same file are built one after the other.
- **Small, but whole.** A task that only renames or only moves code to make room for the next is fine when it leaves
  everything working. A task that names more than ten paths is a sign the cut is wrong.

## The ticket

From `doc_check.py --skeleton task-ticket`, every section filled:

- the title as the H1: a verb and what, the same text as the item's `title` in the plan;
- Problem: two sentences, what is wrong or missing and for whom;
- Acceptance criteria: each `criterion: the test that proves it`, the feature's criteria it proves among them;
- Parent: the feature, by its title and its file, with the tracker link once it exists;
- Level: `task: one pull request in one deployable, with no new contract`, with a clause when the task implements
  the feature's contract;
- What it touches: one path per line, in backticks, relative to the repository root; a new file marked `(new)`;
- Notes: the order, what it waits for, a risk the code shows. Leave the section out when there is nothing.

## The work-item plan

The JSON `tracker.py` reads (`references/work-items-schema.json`):

```json
{
  "item_file": "docs/product/features/<item>.md",
  "item_key": "<the feature's key>",
  "items": [
    {"key": "<feature>", "level": "feature", "title": "...", "body": "...", "labels": [], "level_rule": "...", "id": 12},
    {"key": "<task>", "level": "task", "title": "...", "body": "# ...", "parent": "<feature>", "labels": [], "level_rule": "..."}
  ]
}
```

- Parents come first; the feature carries `id` when it is in the tracker already, and is then neither created nor
  linked again.
- Each `level_rule` is the ADR 0020 rule of its level, as `boundary.py --rules` prints it.
- Each task's `body` is its ticket, starting with its title as the H1.
- `tracker.py apply` writes the ids into a state file beside the plan and the links into the feature file's Plan
  table, so the plan lives as `work-items.json` in the run folder, and the Plan table's rows carry the task titles
  exactly.

## The epic mode

An epic is several features, or work across several deployables (ADR 0020). Its split names the features, the
children of the epic, and stops there: each feature's tasks are cut in that feature's own plan (the process
`plan-feature`), once the person has approved this one (ADR 0011: every level plans its children, and the approval
comes before the next level). `split_check.py` reads the mode from the plan: the item its item file describes is an
epic.

- **One feature, one capability or one contract.** A feature is one capability a user sees, or a new contract (an
  API, a message, a schema). Two capabilities are two features, even when they share code.
- **One deployable.** A feature's paths lie in one deployable: work across several is an epic by the rule, so a
  capability that needs a change in two (an API and the page that calls it) is two features, the contract first.
- **Every epic criterion carried.** Each acceptance criterion of the epic is carried by a feature, named in that
  feature's Acceptance criteria with its test; a criterion no feature carries is a gap to fix before anything else.
- **Order.** What others build on first: a contract before its consumers, a shared part before its users. Write the
  order under Notes and as `after` in the record; `dependencies` say which deployable needs which, and through what.
- **No tasks.** A task in an epic's split plans two levels under one approval; `split_check.py` refuses it.

A feature's body in the tracker has the task ticket's sections, so every work item reads the same way:

- the title as the H1, a capability in the user's words;
- Problem: two sentences; Acceptance criteria: the epic's criteria it carries and its own, each with its test, an
  existing one or one marked `(new)`;
- Parent: the epic, by its title and its file;
- Level: `feature: one capability a user sees, or a new contract (an API, a message, a schema)`;
- What it touches: the feature's file first, `docs/product/features/<feature>.md` marked `(new)`, which
  `feature-spec` writes in the feature's plan, then the modules, routes or schemas it changes, in backticks;
- Notes: the order, and the contract it adds when it adds one.

The work-item plan: `item_file` the epic file, `item_key` the epic, and `items` the epic (with its `id` when it is in
the tracker already) and then its features, each with `parent` the epic. An epic an architecture decision made
carries the label `arhitektura`. The epic file's Plan table gets one row per feature (title, `feature`, "not written
yet", `planned`), and the record's `facts.features` the same rows (`name`, `status`, `tracker`, `item_file`, `after`).
