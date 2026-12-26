---
id: "document-check"
name: "Document check"
description: "Checks an ADR, an item file, a task ticket, a postmortem or a diagram against its template, and prints a template as a skeleton."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Document check

## What it does

Checks an ADR, an item file, a task ticket, a postmortem or a diagram against its template, and prints a template as a skeleton.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/doc_check.py`, `shared/templates/`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
