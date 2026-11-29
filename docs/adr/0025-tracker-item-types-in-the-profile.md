# 0025. The tracker's item types are mapped in the profile

Date: 2026-11-29, when Stefan decided where the tracker writer finds the tracker's names for the levels of work items.

## Status

Accepted. Amends the field list of [0018](0018-the-repository-profile.md): `[tracker]` gains the table `types`.

## Context

[0016](0016-where-processes-run-and-where-work-items-live.md) gives work items three levels, epic, feature and task.
On GitHub they are issues labelled `epic`, `feature` and `task`; in Azure DevOps they are Epic, Feature and User Story
or Task, as the project's process names them. [0021](0021-the-tracker-writer.md) says the tracker writer takes the
Azure DevOps type names from the profile, but [0018](0018-the-repository-profile.md) fixed the profile's fields and
gave none for them, and the profile refuses an unknown key. Three things shape the answer:

- Azure DevOps processes name the level below a feature differently: Agile has User Story, Scrum Product Backlog
  Item, CMMI Requirement, and a team may also plan its tasks as Task. The name belongs to the team's process;
- this repository is public and carries nothing of an employer, so a team's names live in its named profile, not in
  the code;
- the writer must not guess a type: a wrong guess makes items of the wrong type, or fails half-way through a plan.

## Decision

- `[tracker.types]` maps each level that has a work item to the tracker's name for it: the keys `epic`, `feature`
  and `task`, each a non-empty string. The architecture level has no key, because it has no work item of its own
  ([0016](0016-where-processes-run-and-where-work-items-live.md)).
- On GitHub the value is the label that marks the level. The built-in default is `epic = "epic"`,
  `feature = "feature"`, `task = "task"`, the labels of [0016](0016-where-processes-run-and-where-work-items-live.md).
- In Azure DevOps the value is the work item type of the project's process, for example `epic = "Epic"`,
  `feature = "Feature"` and `task = "User Story"` (Agile) or `task = "Product Backlog Item"` (Scrum). A named profile
  sets them; the example profile shows the Agile names.
- The table merges key by key, as the fields of a section do: a layer that sets only `task` keeps `epic` and
  `feature` from the layer below.
- Other labels, such as `arhitektura` on an epic an architecture decision made, are not types: they travel with the
  item in the plan, and in Azure DevOps they become tags.
- The rest of the field list of [0018](0018-the-repository-profile.md) stands.
- Options that lost: a table of process names in the code (it would guess the process and miss the next one), and a
  section for Azure DevOps alone (the GitHub labels would stay fixed, and one idea would live in two places).

## Consequences

- The tracker writer reads each level's label or type from the merged profile and hard-codes no process's names.
- A team on another process changes three lines of its named profile; nothing in this repository changes.
- The profile schema, the built-in default, the example profile and the setup guide carry the table, and the profile
  loader merges a table inside a section key by key and names the layer that set each key (`tracker.types.task`).
- A type name the project's process does not have fails at the first `az` call for that level, before that item is
  created; the items written before it stay recorded, so a rerun after the fix continues.
