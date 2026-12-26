---
id: "renderer"
name: "Renderer"
description: "Validates a page JSON and draws it as HTML (-o), as a Markdown note (--md), as a set of pages with one header (--site), or as an index of a folder's pages and runs (--index)."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
---
# Renderer

## What it does

Validates a page JSON and draws it as HTML (`-o`), as a Markdown note (`--md`), as a set of pages with one header (`--site`), or as an index of a folder's pages and runs (`--index`); `--check` validates only, against the schema and the page's archetype.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)).

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/render_page.py`.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs.
