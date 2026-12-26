---
id: "claude-code"
name: "Claude Code"
description: "The CLI or desktop app that installs the packs, loads a skill and its hooks, and runs its scripts."
kind: system
zone: "Outside the repository"
status: ok
evidence: document
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "marketplace"
    what: "adds the marketplace and installs packs, git over HTTPS"
  - to: "skill"
    what: "loads SKILL.md and the hooks, runs the scripts, python3"
---
# Claude Code

## What it does

Adds the marketplace, installs packs, picks a skill by its `description` and `when_to_use`, loads its `SKILL.md`, registers its hooks and runs its scripts. It is not part of this repository; what this repository relies on in it is in [deployment.md](../deployment.md) and [reference/ai.md](../../reference/ai.md).

## Where it runs

On the person's machine, as the CLI or the desktop app.

## Workflow

[runtime.md](../runtime.md); the hand-drawn [context view](../../diagrams/context.md) shows the outside systems it reaches.

## Code

Not applicable: an outside program. The plugin format it reads is `.claude-plugin/marketplace.json` and `plugins/PACK/.claude-plugin/plugin.json`.

## Runbook

`claude plugin validate .` checks the manifests; installing is in [guides/setup.md](../../guides/setup.md).
