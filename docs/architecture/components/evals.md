---
id: "evals"
name: "Evals"
description: "Cases for claude plugin eval: case.yaml, prompt.md, fixture.sh and graders."
kind: ops
zone: "Tools and checks"
status: ok
evidence: code
checked: "2026-12-26"
repo: "claude-role-skills"
links:
  - to: "fixtures"
    what: "builds the made-up project, fixture.sh and git"
  - to: "skill"
    what: "runs the skill on the case's prompt"
---
# Evals

## What it does

Cases for `claude plugin eval`: `case.yaml`, `prompt.md`, `fixture.sh` and `graders/`.

## Where it runs

Under `claude plugin eval`, in its sandbox, only when asked: evals cost money and their results stay out of the repository.

## Workflow

[runtime.md](../runtime.md) has the flows it takes part in.

## Code

`plugins/PACK/evals/CASE/`.

## Runbook

How to run them is in [guides/testing.md](../../guides/testing.md).
