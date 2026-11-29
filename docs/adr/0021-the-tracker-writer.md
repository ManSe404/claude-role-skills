# 0021. The tracker writer: the model plans the work items, a script writes them

Date: 2026-11-29, when Stefan decided through what a process writes its work items to a tracker.

## Status

Accepted

## Context

[0016](0016-where-processes-run-and-where-work-items-live.md) settles the shape of the work items (levels, the task
ticket, sub-issues and labels on GitHub, Epic, Feature and Task in Azure DevOps) and leaves open how a process writes
them. Two ways were weighed:

- the model calls the tools of an MCP server (GitHub, Azure DevOps) one item at a time;
- the model writes a plan, and a script writes that plan through the command-line tools `gh` and `az`.

Both call the same tracker API. The difference is who executes the write. A model writing call by call leaves
half-made items when a session breaks: a feature with two of its four tasks and no links to the parent. The next run
does not know they exist and makes them again. It may also change a title or drop a label between the approved plan
and the write. Its lock is the permission of the session, not code, and the flow cannot be tested without the real
service. Tools in development must not touch a real tracker.

## Decision

- The model plans the work items as a record: the tree of items, each with its level, title, fields, labels and
  parent ([0012](0012-step-records-in-a-run-folder.md)). The person approves it.
- A script, `tracker.py`, writes exactly the approved plan:
  - `plan` prints what it would create or change and writes nothing;
  - `apply` writes, and only when the profile allows it (`[tracker] write`, locked by default,
    [0018](0018-the-repository-profile.md)) and the plan is approved.
- GitHub goes through `gh api`: issues, labels and sub-issues. Azure DevOps goes through `az`, with the type names of
  the project's process taken from the profile.
- The id of every item written goes back into the item file in the repository and into the run's record, so a rerun
  continues where the last one stopped instead of making duplicates.
- Tests use fake `gh` and `az` that replay recorded answers, with no network. A real tracker is never touched while
  the script is developed.
- MCP servers may later be used to read work items, never to write them.

## Consequences

- What lands in the tracker is what the person approved, and a broken run can be finished by running it again.
- The lock is in code and proven by a test.
- The script is code to maintain, and the type names of Azure DevOps processes differ; the profile maps them.
- The script runs the same in Claude Code, Codex, CI and Mission Control, whatever connectors a session has.
- The writer is planned in [roadmap.md](../roadmap.md), phase 4.
