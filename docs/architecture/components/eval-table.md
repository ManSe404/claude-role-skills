---
id: "eval-table"
name: "Eval table"
description: "Sums up the eval results under plugins/PACK/evals/results/ into one Markdown page."
kind: ops
zone: "Tools and checks"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "evals"
    what: "sums up the results, files"
---
# Eval table

## What it does

Sums up the eval results under `plugins/PACK/evals/results/` into one Markdown page.

## Where it runs

On the maintainer's machine and in CI, from a checkout of this repository. It is not part of an installed pack.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`tools/eval_table.py`.

## Runbook

Its command line is in [reference/cli.md](../../reference/cli.md); the checks that call it are the `make` targets in [guides/development.md](../../guides/development.md).
