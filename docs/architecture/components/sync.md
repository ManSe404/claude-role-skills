---
id: "sync"
name: "Sync"
description: "Copies each shared file into every skill whose SKILL.md names it."
kind: ops
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "shared-files"
    what: "reads the single source, files"
  - to: "skill-scripts"
    what: "writes the copies, files"
  - to: "skill-references"
    what: "writes the copies, files"
---
# Sync

## What it does

Copies each shared file into every skill whose `SKILL.md` names it; `--check` fails when a copy is missing or differs.

## Where it runs

On the maintainer's machine and in CI, from a checkout of this repository. It is not part of an installed pack.

## Workflow

`shared/` is the only place a shared file is edited.
`tools/sync_shared.py` holds a table of markers: when a skill's `SKILL.md` names a marker (for example
`render_page.py`, `data_profile.py` or `references/cloud/`), the skill gets the files behind it at fixed places
(`scripts/`, `references/`, `assets/fonts/`). Every skill names `guard.py`, and every skill that draws a page
`render_page.py`; the planner writes records and carries no renderer, and the runner carries it only because
`report.py` draws the report with it. The process templates are copied the
same way, from `plugins/workflows/processes/` into the `plan` and `run` skills. The copies are committed, because the installed plugin is the folder as it is in git. `tests/test_skill_files.py`
and CI run the sync with `--check`, so a shared file edited without a sync fails the build.

A cloud provider is one pair of files, `shared/cloud/PROVIDER.md` and `.json`. Nothing provider-specific goes in a
`SKILL.md` or in the core of a script; a test checks that the cloud skills and the core cloud scripts name no
provider.

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`tools/sync_shared.py`.

## Runbook

Its command line is in [reference/cli.md](../../reference/cli.md); the checks that call it are the `make` targets in [guides/development.md](../../guides/development.md).
