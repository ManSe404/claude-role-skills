---
id: "fixtures"
name: "Fixtures"
description: "Made-up projects with planted problems, built with their git history into an empty folder."
kind: store
zone: "Tools and checks"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Fixtures

## What it does

Made-up projects with planted problems, built with their git history into an empty folder.

## Where it runs

Built into an empty folder by `fixtures/build_fixture.py`, on the maintainer's machine, in CI and in an eval's sandbox.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`fixtures/acme-*/`, `fixtures/build_fixture.py`.

## Runbook

How to add a fixture is in [guides/development.md](../../guides/development.md).
