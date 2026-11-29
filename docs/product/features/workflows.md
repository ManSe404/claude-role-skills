# Workflows

Process chains over the skills of the other packs. Each step is one of those skills, each step reads the previous step's page, and the chain ends in one page that says what was found and whether the chain is done. Install it as `workflows@claude-role-skills`; the skills are called as `/workflows:<skill>`.

| Workflow | Use it when | It runs, in order |
|---|---|---|
| [take-over](../../../plugins/workflows/skills/take-over/SKILL.md) | a repository arrives that the team must own | codebase-map, code-audit, dependency-audit, test-gap, docs-draft |
| [ship-change](../../../plugins/workflows/skills/ship-change/SKILL.md) | a branch is ready to be checked, fixed and documented | impact, change-review, bug-hunt when a test fails, docs-draft |
| [incident-run](../../../plugins/workflows/skills/incident-run/SKILL.md) | an alert fires and the team wants triage, cause, fix and write-up | incident-triage, bug-hunt, change-review, postmortem |
| [data-incident](../../../plugins/workflows/skills/data-incident/SKILL.md) | a scheduled load failed | pipeline-incident, source-contract when the source changed, data-quality after the rerun |
| [new-solution](../../../plugins/workflows/skills/new-solution/SKILL.md) | a brief spans several areas and must end in one reviewed solution | solution-brief, the specialists it names, solution-blueprint, the reviews |
| [platform-month](../../../plugins/workflows/skills/platform-month/SKILL.md) | a month closes on a data platform | data-quality, data-cost, data-product |
| [model-build](../../../plugins/workflows/skills/model-build/SKILL.md) | someone asks for a prediction | ds-frame, ds-explore, ds-dataset, ds-evaluate, ds-experiment |

A workflow is a recipe, not a new kind of skill: each step is one of the skills above, run with the Skill tool, and
the next step reads the previous step's page JSON, never its prose. `chain_status.py` says which steps already have
a page from today, so a chain resumes where it stopped (with `--run` it reads a run folder's step records instead,
for the processes to come), and the chain ends in one page and note: each step's
verdict, what was found, what is still open, and whether the chain is done by the rule written in the skill.
Installing the pack installs every other pack. The plan behind it, with two other ways to run the same chains, is the
[workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md) (kept at
commit `b1f3804`).

## Where this is going

The pack becomes the home of the process system, decided in ADRs
[0010](../../adr/0010-processes-compose-skills-skills-write-records.md) to
[0017](../../adr/0017-gates-approvals-and-evals.md):

- process templates, each one family of work (assessment, decision and plan, execution, documentation) on one level
  (architecture, epic, feature, task);
- a planner that composes each run from those templates;
- steps that write records instead of pages;
- one report per run, rendered from the records.

None of it is built yet. The first process on the new model is an architecture assessment that reworks
`take-over`. The seven workflows above keep running as they are until each is reworked. See the
[roadmap](../../roadmap.md#phases) and the [glossary](../glossary.md).

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#workflows).
- The [workflows plan](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/workflows.md), with
  the two other ways to run the same chains.
