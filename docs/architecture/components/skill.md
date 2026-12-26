---
id: "skill"
name: "Skill"
description: "One SKILL.md: frontmatter, then the job, input, Steps, Output, Reads, Writes, Never."
kind: service
zone: "Marketplace and packs"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "skill-scripts"
    what: "runs, python3"
  - to: "skill-references"
    what: "reads in its steps, files"
  - to: "guard"
    what: "registers as its hook, PreToolUse and PostToolUse"
  - to: "record-check"
    what: "has its step record checked, python3"
---
# Skill

## What it does

Frontmatter (`name`, `description`, `when_to_use`, `argument-hint`, `hooks`), then the job, input, Steps, Output, Reads, Writes, Never.

## Where it runs

In the Claude Code session of the person who installed the pack, on their machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/PACK/skills/SKILL/SKILL.md`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says.
