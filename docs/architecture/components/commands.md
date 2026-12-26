---
id: "commands"
name: "Commands"
description: "One command per verb (install, docs, lint, typecheck, test, check, format), the same for people, CI and the gate script's default commands."
kind: ops
zone: "Tools and checks"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "sync"
    what: "runs the sync check in make lint"
  - to: "skills-reference"
    what: "runs the staleness check in make lint"
  - to: "project-notebook"
    what: "runs make docs and make docs-check"
---
# Commands

## What it does

One command per verb (`install`, `docs`, `lint`, `typecheck`, `test`, `check`, `format`), the same for people, CI and the gate script's default commands.

## Where it runs

On the maintainer's machine and in CI, from a checkout of this repository. It is not part of an installed pack.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`Makefile`.

## Runbook

`make help` lists the targets; each is described in [reference/cli.md](../../reference/cli.md).
