---
id: "skills-reference"
name: "Skills reference"
description: "Writes reference/skills.md from the marketplace, the manifests and the SKILL.md files."
kind: ops
zone: "Tools and checks"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "marketplace"
    what: "reads the entries and manifests, files"
  - to: "skill"
    what: "reads every SKILL.md, files"
---
# Skills reference

## What it does

Writes [reference/skills.md](../../reference/skills.md) from the marketplace, the manifests and the `SKILL.md` files; `--check` fails when the file is stale.

## Where it runs

On the maintainer's machine and in CI, from a checkout of this repository. It is not part of an installed pack.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`tools/skills_reference.py`.

## Runbook

Its command line is in [reference/cli.md](../../reference/cli.md); the checks that call it are the `make` targets in [guides/development.md](../../guides/development.md).
