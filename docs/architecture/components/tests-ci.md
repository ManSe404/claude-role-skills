---
id: "tests-ci"
name: "Tests and CI"
description: "pytest for the scripts, the renderer, the guard, the fixtures and the skill files; CI runs the make targets."
kind: ops
zone: "Tools and checks"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "commands"
    what: "runs the make targets"
  - to: "fixtures"
    what: "builds and tests, pytest"
  - to: "shared-files"
    what: "tests the scripts, the renderer and the guard, pytest"
---
# Tests and CI

## What it does

Pytest for the scripts, the renderer, the guard, the fixtures and the skill files; CI runs the make targets (format, lint, the sync check, the skills reference and docs page checks, types, tests) on every push to `main` and every pull request.

## Where it runs

pytest on the maintainer's machine; the job `checks` on GitHub Actions for every push to `main` and every pull request.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`tests/`, `.github/workflows/ci.yml`.

## Runbook

What the tests cover and how to run one is in [guides/testing.md](../../guides/testing.md).
