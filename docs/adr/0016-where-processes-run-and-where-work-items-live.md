# 0016. Where processes run and where work items live

Date: 2026-11-29, when Stefan decided where processes run, how one system serves personal and work repositories, and
where plans live when several people work on a project.

## Status

Accepted

## Context

Claude Code in the terminal and in the desktop app read the same user configuration, and Mission Control starts steps
with `claude -p`, so one installed plugin serves all three. A copy of the packs synced from a claude.ai account was
older than the repository and was shadowed by the local install. The same processes are to serve personal
repositories and work repositories, which differ in git flow, report language, coding standard and work tracker.
Plans written in one shared file, or kept only in one person's notes, collide or get lost as soon as several people
plan the same project.

## Decision

- Processes run in Claude Code (terminal and desktop) and in Mission Control. The plugin installed from this
  repository's marketplace is the only source; copies of the packs synced from a claude.ai account are removed.
- Each repository has a **profile**: its git flow (target branch, squash, commit message rules such as a work-item
  reference), report language, coding standard and work tracker. Processes read the profile; nothing about one
  context is hard-coded. The work tracker is written to only after approval, stays locked by default, and is never
  called in tests, where a fake stands in.
- Work items (epic, feature, task) live in the work tracker: GitHub issues for personal repositories, the employer's
  tracker for work repositories. Their lasting description lives in the repository, linked both ways:
  - `docs/roadmap.md` holds one line per epic and feature, with its status and a link;
  - each epic or feature plan is its own file, `docs/product/features/<item>.md`, written from one template: problem,
    approach, acceptance criteria, children with tracker links, decisions as ADR links, status, open questions.
- One file per item keeps several people from editing the same lines, and one template keeps everyone in the same
  shape.
- Dated output (reports, run records, snapshots) never enters the repository.
- Every repository keeps the same base documentation layout; what does not apply says so in one line. The per-pack
  plans of this repository were dated plans written before each pack was built, so they leave the repository: links
  to them point to the last commit that had them, and their open items move into `docs/roadmap.md`.

## Consequences

- Personal and work repositories use the same processes; only the profile differs.
- The format of the profile file, and where it lives in a repository, are open.
- The item template becomes part of the documentation rule that every repository follows.
- Mission Control is the second runner: a process runs first in a Claude Code session and moves to Mission Control
  when it needs long or unattended runs.
