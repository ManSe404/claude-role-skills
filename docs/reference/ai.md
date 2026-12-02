# The language model

Every skill is a prompt that Claude follows in the person's Claude Code session; the scripts call no model. This page
says which model runs, what it may do, how it is measured and what data reaches the provider.

## Models

| Where | Model | Set by |
|---|---|---|
| A skill or a workflow | whatever model the person's Claude Code session runs; the repository pins none | the person's Claude Code |
| `claude plugin eval` | the eval tool's model | the eval tool's flags, chosen when it is run |
| `tools/selection_check.py` | the `claude` CLI's default, or `--model MODEL` | the maintainer, per run |

## Prompts

The prompt of a skill is its `SKILL.md`, in git: `description` and `when_to_use` decide whether Claude picks it, the
body is what it follows. Their form is fixed by [CLAUDE.md](../../CLAUDE.md#rules-for-a-skill) and checked by
`tests/test_skill_files.py`; the list is [skills.md](skills.md). The role starters in `roles/` are text the person
copies into their own CLAUDE.md.

## Tools and permissions

- **During a skill's turn** the guard hook asks before a change outside the pages folder or a temp folder and before
  the network calls it recognises, and for the data skills refuses raw reads of personal columns
  ([architecture/crosscutting.md](../architecture/crosscutting.md#the-guard-hook)). After the person's next message
  their own permission settings apply.
- **The selection check** runs `claude -p` with `--tools Skill` (or `default` with `--all-tools`),
  `--allowedTools Skill`, `--max-turns 1`, `--max-budget-usd 1` per case, `--strict-mcp-config` and
  `--no-session-persistence`, with a timeout of 180 seconds per case.
- **Executor skills** (`fix`, `implement`, `write-tests`, `write-docs`, `upgrade-deps`, `iac-change`) ask nothing per
  change, but their guard lets a change through only in the run's worktree and refuses a push, `gh`, leaving the
  branch, a cloud account and its credentials; a lock tool's network asks
  ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)).

## Limits on agents

A skill run alone runs inside one turn of the person's session, and a chain calls its steps in order in the same
session. A process run starts each step in its own subagent with a clean context
([ADR 0023](../adr/0023-each-step-runs-in-its-own-subagent.md)); after a red gate at most three rounds of fixes, then
the step is `blocked` and the run goes back to the planner; a change of scope waits for the person's approval ([ADR 0017](../adr/0017-gates-approvals-and-evals.md),
[ADR 0015](../adr/0015-the-planner-starts-from-templates.md)).

## Evals and thresholds

| Check | What it measures | Threshold |
|---|---|---|
| `claude plugin eval`, one case per skill | the skill finds the planted problem on a fixture, and fired; with and without the plugin unless `--ablation none` | the case's graders; results stay outside the repository ([guides/testing.md](../guides/testing.md#evals)) |
| `tools/selection_check.py` | which skill Claude picks with every pack loaded | a case passes when the pick is in its `expect` list; the run stops at `--budget` (25 dollars by default) |
| A process before it enters the catalogue | the runner carries the template's approved plan out on a fixture and finds what the case grades (`plugins/workflows/evals/<template>-runs-the-plan`); ten have passed: the architecture assessment's on 2026-11-30; bug fix, ship change, incident run, platform month, dependency upgrade, document a repository, cloud fix, deliver a feature and new solution on 2026-12-02; the other four have not passed three of three yet | three runs out of three ([ADR 0017](../adr/0017-gates-approvals-and-evals.md)) |

## What data goes to the provider

- **Running a skill:** everything Claude reads (the `SKILL.md`, the scripts' JSON, the files it opens in the person's
  repository or data) goes into the model's context through the person's Claude Code session, to the provider that
  session uses. The scripts print counts and names rather than values; `ai_inventory.py`, `cloud_inventory.py` and
  `containers.py` never print a secret's value; for the data skills the guard removes e-mail addresses, IBANs and
  JMBGs from tool output before Claude sees it ([architecture/data.md](../architecture/data.md)).
- **Evals and the selection check:** the fixtures and the prompts in `tools/selection_cases.json`, all fictional.
- **Nothing else:** the scripts' only outbound calls are the opt-in price lists and package registries, which carry
  package names, versions and price queries, not the person's code.
