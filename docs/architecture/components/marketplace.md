---
id: "marketplace"
name: "Marketplace"
description: "One entry per pack: name, source folder, description, version."
kind: store
zone: "Marketplace and packs"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "pack"
    what: "lists each pack, its source folder and version"
---
# Marketplace

## What it does

One entry per pack: name, source folder, description, version.

## Where it runs

Nowhere by itself: these are files that Claude Code, a script or a person reads.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`.claude-plugin/marketplace.json`.

## Runbook

Not applicable: there is nothing to start or stop. A change follows [guides/development.md](../../guides/development.md) and reaches people as [guides/release.md](../../guides/release.md) says.
