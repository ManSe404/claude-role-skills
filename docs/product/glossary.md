# Glossary

The words this repository uses for its process system, in the sense it uses them. The model behind them is drawn in
[diagrams/process-model.md](../diagrams/process-model.md); the decisions are ADRs 0010 to 0017 in [adr/](../adr/).
Most of what is described here is planned; the [roadmap](../roadmap.md) says what exists.

| Term | Meaning |
|---|---|
| **Family** | A kind of activity: Assessment (research included), Decision and plan, Execution, Documentation. A field in each process template; the list of families is generated from the templates. ([ADR 0011](../adr/0011-two-axes-family-and-level.md)) |
| **Level** | A height of work: architecture, epic, feature, task. Every level has the same skeleton: assessment, decision, plan of the children, approval. Code changes only at the task level. |
| **Research** | A side track at any level (exploratory data analysis, a spike, a proof of concept) that brings the fact a decision lacks. Its result feeds the decision of the level that asked; a prototype never goes to the main branch. |
| **Process** | One family at one level, such as an architecture assessment, an epic plan or a bug fix. The same thing as a **workflow**. Defined by a template in the `workflows` pack. |
| **Template** | The definition of a process: its family and level, its phases, the skills in each phase, its gates, its report and its rule for done. A process enters the catalogue only after its eval passes. |
| **Planner** | The skill that reads a task, classifies its level by written rules, picks a template (rules first, the model only when the rules do not decide) and writes the plan as a record for approval. It never executes. ([ADR 0015](../adr/0015-the-planner-starts-from-templates.md)) |
| **Deviation** | A step the planner adds, removes or replaces against the template, recorded in the plan with its reason. |
| **Step** | One skill in a process. |
| **Role pack** | A plugin that holds the skills of one role (`software-engineering`, `data-engineer` and the rest). The role packs together are the catalogue of steps; one role can give steps to several families. |
| **Analysis skill** | A step that reads and writes only its record. It keeps the guard hook that asks before changes and network calls. |
| **Executor skill** | A step that changes code, tests or documents, without the guard, but only on the run's branch in a worktree outside the person's projects. ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)) |
| **Step record** | What a step writes when it ends: JSON against one schema, with the run and step, the skill and its version, what it was asked and which records it read, facts, findings (file and line, severity, evidence, fact or guess), decisions, open items, a verdict, the work done (branch, commit, files, tests), a status (done, blocked, needs approval), the next step it suggests, and its cost. The contract another session, Mission Control or a person reads to take over. ([ADR 0012](../adr/0012-step-records-in-a-run-folder.md)) |
| **Run** | One execution of a process, with an id. |
| **Run folder** | Where a run's records and report live: a folder per run under the pages folder, outside the repository. |
| **Gate** | A check that decides whether the work goes on, run by a script, not judged: the repository's `make lint typecheck test`, the verdict of `change-review`. A failed gate sends the work back at most three times; then the process stops and asks. ([ADR 0017](../adr/0017-gates-approvals-and-evals.md)) |
| **Approval** | Where the person decides: the plan before work starts, and the merge at the end. A change that widens the scope during a run needs a new approval. |
| **Report** | What a process ends in, rendered by a script from the run's records, with a short summary by the model: Markdown, HTML and one line in the person's notes. It always opens with the problem and the approach. ([ADR 0014](../adr/0014-reports-are-rendered-from-records.md)) |
| **Report base** | The sections every report of one family has, at any level. |
| **Level sections** | Sections a level adds to the base, such as services, development, security and data at the architecture level. |
| **Situational sections** | Sections the script adds only when the records show the event: changes, conflicts (between findings, or in git), decisions and security, a problem or short postmortem. |
| **Work item** | An epic, a feature or a task. It lives in the tracker (GitHub issues, or Azure DevOps for work repositories), written only after approval; its lasting description lives in the repository, one file per item from a template in `docs/product/features/`, and one line in `docs/roadmap.md`. ([ADR 0016](../adr/0016-where-processes-run-and-where-work-items-live.md)) |
| **Repository profile** | The settings a process reads for one repository: the git flow (for example a branch from `development`, squash merges and work-item ids in commits), the language of the report and the standards that apply. Built from a default in the packs, a named profile in the user's configuration chosen by the git remote, and the repository's `.claude/process.toml` when it departs ([ADR 0018](../adr/0018-the-repository-profile.md)). |
| **Page** | What a skill writes today: page JSON with an archetype, rendered to HTML ([ADR 0009](../adr/0009-pages-declare-an-archetype-checked-against-a-schema.md)). A skill moves from pages to step records when a process takes it in. |
