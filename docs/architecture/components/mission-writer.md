---
id: "mission-writer"
name: "Mission writer"
description: "Writes an approved plan as a Mission Control mission, and the check its criteria run."
kind: service
zone: "Process system"
status: partial
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "record-check"
    what: "reads the approved plan, import"
---
# Mission writer

## What it does

Way 3: an approved plan as a Mission Control mission, `mission.toml` in the run folder, with a criterion per step's record, approval during the run, gate command, verdict gate and the report, a run branch only for a plan with an executor step, and `check`, the command those criteria run; copied into the `run` skill.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in. It is partial: a mission cannot watch a run while it works, because Mission Control checks a commit once ([container view](../../diagrams/container.md#notes)).

## Code

`shared/mission_from_plan.py`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
