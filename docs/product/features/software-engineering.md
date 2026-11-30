# Software engineering

The daily work on code: map a repository you do not know, find what a change reaches, trace a failure to its cause, pick the tests to write first, audit dependencies and code, review a change, write documents from the code, and handle an incident from triage to the write-up. Install it as `software-engineering@claude-role-skills`; the skills are called as `/software-engineering:<skill>`.

| Skill | Use it when | It writes |
|---|---|---|
| [codebase-map](../../../plugins/software-engineering/skills/codebase-map/SKILL.md) | you open a repository you do not know | a step record, not a page: the map (purpose, entry points, module graph, flows traced hop by hop, boundaries, health) as its section, the surprises as findings with their file and line, the open questions, and the components the next steps join on; in a process it adds the record to the run, alone it makes a run of one step and renders its report, Markdown and HTML |
| [impact](../../../plugins/software-engineering/skills/impact/SKILL.md) | before you change, rename or remove something | everything the change reaches, including dynamic calls, stored data and outside consumers, and the safe order of steps |
| [bug-hunt](../../../plugins/software-engineering/skills/bug-hunt/SKILL.md) | an error, a failing test or a bug report needs its root cause | the cause with evidence, the commit that brought it, a failing regression test, the same weakness elsewhere, fix options |
| [test-gap](../../../plugins/software-engineering/skills/test-gap/SKILL.md) | you need to know which tests to write first | a step record, not a page: code ranked by risk, change rate and missing coverage, the missing cases with their expected results and the first tests as its section; weak and deleted tests as findings; the questions to settle as open items; the tests written into the repository after the yes |
| [dependency-audit](../../../plugins/software-engineering/skills/dependency-audit/SKILL.md) | you inherit a project, before a release, or after an alert | a step record, not a page: the inventory, outdated and abandoned packages, licences and the upgrade waves as its section; each vulnerability of a direct dependency, whether the code reaches it, and the unused packages and pinning problems as findings; what it could not settle as open items |
| [code-audit](../../../plugins/software-engineering/skills/code-audit/SKILL.md) | the code as it stands must be checked for bugs, before you build on it or release it | a step record, not a page, with bugs read in the code as findings, each with the scenario that triggers it and the test that would catch it; promises in the docs that no code keeps; what happens when a step fails halfway; cycles, layer breaks and hidden coupling; SQL, shell commands, paths and URLs built from input, secrets in code, unsafe loads, calls in loops, whole-table reads, resources never closed; the promises, failure paths, structure and the tests that would catch the bugs as its section, and what the code cannot answer as open items |
| [change-review](../../../plugins/software-engineering/skills/change-review/SKILL.md) | a branch, a range, a patch or a PR must be reviewed before it merges | every hunk read against security, performance, correctness and maintainability; what the change claims against what it does; tests removed or missing, written out; what looks good; a verdict of approve, request changes or needs discussion |
| [docs-draft](../../../plugins/software-engineering/skills/docs-draft/SKILL.md) | a README, runbook, API reference, onboarding guide, architecture document, ADR, epic or feature file, task ticket, diagram or a whole `docs/` set must be written or brought back in line with the code | the draft, placed in the same base set of documents every repository has, the kinds with a template started from its skeleton and checked by `doc_check.py`, with every command, flag, route, setting and scheduled job from the code and the rest tagged; where the existing documents drifted (a renamed job, a target, a setting, a time that disagrees with the schedule); what only a person can fill in; written into the repository after the yes |
| [incident-triage](../../../plugins/software-engineering/skills/incident-triage/SKILL.md) | an alert fires or production misbehaves and the team needs the picture now | one timeline from the logs and git, the first error and what changed before it, a severity with the facts that set it, mitigation options with evidence, a status update draft, the next call |
| [postmortem](../../../plugins/software-engineering/skills/postmortem/SKILL.md) | an incident is resolved and the team needs the write-up | the postmortem in the nine sections of the standard (incident, problem and approach, timeline with a source for every entry, impact, cause with factors and a why chain that stops at the first guess, how it was fixed, what changes so it does not recur, the same weakness elsewhere, records), checked by `doc_check.py` and written to `docs/operations/postmortems/` after the yes; roles, not names |

`code-audit` reviews code that exists and `change-review` a change to it; a design that is not built yet goes to
`arch-review`. `incident-triage` runs while it burns, `bug-hunt` finds the cause, `postmortem` writes it up after.
`change-review`, `incident-triage` and `postmortem` post nothing: the comments and the status update are on the page,
and the user sends them.

`codebase-map`, `code-audit`, `dependency-audit` and `test-gap`, the pack's steps in the architecture assessment, write
a step record ([ADR 0010](../../adr/0010-processes-compose-skills-skills-write-records.md)): in a process they add it
to the runner's run, and run alone they make a run of one step (with the repository's commit in `run.json`) and render
its report, Markdown and HTML, so they render no page of their own
([record-format.md](../../../shared/record-format.md#moving-a-skill-to-records)). The other skills still end in a page.

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#software-engineering).
- [roadmap/engineering-pack-v2.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/engineering-pack-v2.md): the second round of the pack: change-review, docs-draft, incident-triage, postmortem and the open phases.
- [roadmap/code-audit.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/code-audit.md): why code-audit exists and which review takes which request.
