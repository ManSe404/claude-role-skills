---
id: "skill-references"
name: "Skill references"
description: "The filled example record, the record and page formats, and the rules or tables the skill reads in its steps."
kind: store
zone: "Marketplace and packs"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Skill references

## What it does

`example-record.json` (a filled step record from a run on a fixture), `record-format.md` and `page-format.md`, and the rules or tables the skill reads in its steps.

## Where it runs

Nowhere by itself: these are files that Claude Code, a script or a person reads.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/PACK/skills/SKILL/references/`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says.
