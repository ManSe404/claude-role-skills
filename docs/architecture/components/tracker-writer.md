---
id: "tracker-writer"
name: "Tracker writer"
description: "Prints the calls an approved work-item plan needs and writes them to the tracker only when the profile allows it."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "record-check"
    what: "checks the work-item plan, import"
  - to: "document-check"
    what: "checks item files against the templates, import"
  - to: "repository-profile"
    what: "reads tracker.write, import"
---
# Tracker writer

## What it does

Prints the calls an approved work-item plan needs (`plan`), writes them through `gh api` or `az boards` only when the profile's `tracker.write` is `approved` and a person is named (`apply`), keeps each id in a state file beside the plan and in the item file so a rerun continues, and says what is left (`status`); `ticket-split` carries a copy for its checks and never runs `apply`.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/tracker.py`, `shared/work-items-schema.json`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
