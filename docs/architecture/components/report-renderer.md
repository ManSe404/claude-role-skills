---
id: "report-renderer"
name: "Report renderer"
description: "Renders the report of a run from its records."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "record-check"
    what: "checks each record, import"
  - to: "renderer"
    what: "draws the report, import"
---
# Report renderer

## What it does

Renders the report of a run from its records: checks each with `record_check.py`, fills the family's base, the level's sections, each skill's section template and the situational sections, and draws it with `render_page.py` as `report.md` at every level and `report.html` only with `--html yes`, in the profile's report language (English or Serbian); the runner calls it at the end of a run.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/report.py`, `shared/report-templates.json`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
