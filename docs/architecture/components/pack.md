---
id: "pack"
name: "Pack"
description: "The manifest of one role pack: name, version, description, licence and dependencies."
kind: service
zone: "Marketplace and packs"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "skill"
    what: "contains its skills, folders"
---
# Pack

## What it does

Name, version, description, licence; `dependencies` makes installing `solutions-architect` or `workflows` install the packs they build on.

## Where it runs

In the Claude Code session of the person who installed the pack, on their machine. Nothing here runs as a service ([deployment](../deployment.md)). Each pack is installed on its own; every pack, its version and its skills are in [reference/skills.md](../../reference/skills.md), and what each pack is for is its page in [product/features/](../../product/features/README.md).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/PACK/.claude-plugin/plugin.json`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says.
