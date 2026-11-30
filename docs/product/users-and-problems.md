# Users and their problems

Who uses the skills and the process system, and the problems that bring them here. Why the process system answers
them is in [vision.md](vision.md); what each pack does is in the [feature catalogue](features/README.md). The users and
problems below are taken from the skills' `when_to_use` lines and the role starters in `roles/`; the repository holds
no interviews or usage numbers, so how often each problem comes up is open.

## People, by role

Each role has a pack and a CLAUDE.md starter in `roles/` (none for `workflows`, which serves every role).

| User | Problems that keep coming back | Where they go |
|---|---|---|
| Software engineer | a repository nobody explained; a change whose reach is unknown; a failure without a root cause; which tests to write first; old or vulnerable dependencies; a pull request to review; documents that drifted from the code; an incident now and its write-up later | [software-engineering](features/software-engineering.md) |
| AI solutions architect | a brief where the approach is still open; picking and pricing models, store and hosting; showing the solution to a client; reviewing one before a release or a handover | [ai-architect](features/ai-architect.md) |
| Data architect | a platform to decide or rebuild; a subject area to model; an inherited platform to map; a review before a release | [data-architect](features/data-architect.md) |
| Data engineer who runs a platform | a new source to understand and contract; a failed load; which tables are safe today; a growing bill; a legacy estate to move; a served table getting new consumers | [data-engineer](features/data-engineer.md) |
| Software architect | a system's shape to decide; a system to draw; a design to review before it is built; a way from today's structure to a target | [software-architect](features/software-architect.md) |
| Cloud architect | inherited infrastructure to draw from its code; a design to cost across options or clouds; a review before a release or an audit | [cloud-architect](features/cloud-architect.md) |
| Solutions architect | a brief that spans AI, data, software and cloud; the specialists' records that must become one solution | [solutions-architect](features/solutions-architect.md) |
| Data analyst | two numbers for one metric; a number that moved; two systems that disagree; a report about to go out | [data-analyst](features/data-analyst.md) |
| AI engineer who runs an LLM feature | a new prompt or model that may or may not be better; a judge nobody checked; failed answers nobody has read; retrieval that misses; an agent whose traces nobody has looked at | [ai-engineering](features/ai-engineering.md) |
| Data scientist | a request for a model when a rule might do; data nobody has looked at; a training set that may leak; which model is really better; an A/B test to size or read | [data-scientist](features/data-scientist.md) |
| A team running a whole piece of work | taking over a repository, shipping a change, fixing a bug, an incident, a failed data load, a new solution, a month-end on a platform, a model request, planning a feature or an epic, building its tasks, upgrading dependencies, documenting a repository, fixing cloud findings: each as one process run that ends in one report (or, until its template's eval passes, a chain that ends in one page) | [workflows](features/workflows.md) |

What they share: the work runs differently each time, the facts are left to the model's reading, and a run of several
skills ends in several pages instead of one report ([vision.md](vision.md#the-problem-or-opportunity)).

## Agents

| User | Problem | Where they go |
|---|---|---|
| Another Claude Code session, or Mission Control | continue a run someone else started, without its context | the run folder and its step records ([ADR 0012](../adr/0012-step-records-in-a-run-folder.md), [ADR 0016](../adr/0016-where-processes-run-and-where-work-items-live.md)) |
| A step's subagent | do one step with a clean context and hand over a record, not prose | the record schema, `shared/record-schema.json` ([ADR 0023](../adr/0023-each-step-runs-in-its-own-subagent.md)) |

## Maintainers

The owner and contributors who add skills, packs and providers: they need a shared file edited once, checks that run
the same on a laptop and in CI, and evidence that a skill finds what it should and that Claude picks it. See
[guides/development.md](../guides/development.md) and [guides/testing.md](../guides/testing.md).

## Open

- No user research: who in a team adopts the processes, and on what evidence, is not written down
  ([vision.md](vision.md#for-whom)).
- Which problems come up most often is not measured; the selection check measures only whether the right skill is
  picked for a prompt.
