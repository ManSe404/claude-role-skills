---
id: "project-notebook"
name: "Project notebook"
description: "Normalizes notebook headers, checks references and derives the component graph, Mermaid sources and offline page."
kind: service
zone: "Shared files"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "renderer"
    what: "reuses the nested layout, import"
---
# Project notebook

## What it does

Normalizes notebook headers, checks references and derives the component graph, Mermaid sources and [offline page](../../index.html). Reuses the renderer’s nested layout. The Stop hook refreshes a marked page; CI checks the headers and Markdown digest.

## Where it runs

As a `python3` process (standard library only) that Claude Code starts from the `scripts/` folder of a skill that carries a copy, on the person's machine. Nothing here runs as a service ([deployment](../deployment.md)). In this repository `make docs` and `make docs-check` run it, locally and in CI.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`shared/docs_page.py`, `shared/notebook-schema.json` and sibling notebook modules.

## Runbook

Its command line, flags and exit codes are in [reference/cli.md](../../reference/cli.md). Edit it only under `shared/`, then run `python3 tools/sync_shared.py`; `make lint` fails while a copy differs. The files and fields it reads are in [reference/notebook.md](../../reference/notebook.md).
