---
id: "skill-scripts"
name: "Skill scripts"
description: "The skill's own counting scripts and its copies of the shared ones."
kind: ops
zone: "Marketplace and packs"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Skill scripts

## What it does

The skill's own counting scripts and its copies of the shared ones.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/PACK/skills/SKILL/scripts/`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says.
