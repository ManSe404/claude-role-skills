---
id: "shared-files"
name: "Shared files"
description: "The single source of every file that several skills carry a copy of."
kind: store
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Shared files

## What it does

The single source of `render_page.py`, `page-format.md`, `page-schema.json`, `page-archetypes.json`, `fonts/`, `guard.py`, `record_check.py` with `record-schema.json` and `record-format.md`, `doc_check.py` with `templates/`, `repo-layout.md`, `profile.py` with its default and schema, `run_folder.py`, `gates.py`, `worktree.py`, `tracker.py` with `work-items-schema.json`, `report.py` with `report-templates.json`, `process_check.py` with `process-schema.json`, `mission_from_plan.py`, `boundary.py`, the scripts several skills use, and `cloud/` (one `.md` and `.json` per cloud provider).

## Where it runs

Nowhere by itself: these are files that Claude Code, a script or a person reads.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/`.

## Runbook

Edit a shared file only here, then run `python3 tools/sync_shared.py`; never edit a copy under a skill.
