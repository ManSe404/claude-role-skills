---
id: "guard"
name: "Guard"
description: "The hook behind every skill's Never rules."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Guard

## What it does

The hook behind every skill's Never rules, see [crosscutting.md](../crosscutting.md).

## Where it runs

As a `python3` hook process that Claude Code starts before and after a tool call, on the person's machine.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/guard.py`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
