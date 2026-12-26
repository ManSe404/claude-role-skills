---
id: "process-templates"
name: "Process templates"
description: "One TOML file per process, and the script that checks a template, lists them and drafts a run's plan."
kind: store
zone: "Process system"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "record-check"
    what: "holds a plan to the record schema, import"
---
# Process templates

## What it does

One TOML file per process (family, level, inputs, the six phases with their steps, gates, approvals, report sections); `process_check.py` checks a template, lists them with the planner's rule, drafts a run's plan and holds a plan to its template.

## Where it runs

The TOML files are data; `process_check.py` runs as a `python3` process from the `plan` and `run` skills, on the person's machine.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/workflows/processes/`, `shared/process_check.py`, `shared/process-schema.json`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs. The single source of the templates is `plugins/workflows/processes/`.
