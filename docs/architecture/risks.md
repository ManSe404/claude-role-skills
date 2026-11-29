# Risks and technical debt

What could make the skills or the process system fail or hard to change, what holds each risk today, and where the
fix is tracked. Each row is checked against the code or a document; a guess says so.

## Risks

| Risk | What holds it today | Still open |
|---|---|---|
| **Claude picks the wrong skill, or none.** Claude sees only `description` and `when_to_use`; with many plugins installed Claude Code cuts the listing, and neighbouring skills (`code-audit`, `arch-review`, `bug-hunt`) sound alike | the 400-character budget and the "Use when" form, checked by `tests/test_skill_files.py`; descriptions name their subject ([ADR 0008](../adr/0008-descriptions-name-their-subject.md)); `tools/selection_check.py` loads every pack and measures the picks | the selection check costs money and runs by hand, so a description that drifts is caught only when someone runs it |
| **A skill gets worse and nobody notices.** A change to a `SKILL.md` alters what Claude does; the unit tests check the files' form, not the behaviour | each skill has an eval case on a fixture with planted problems | the evals cost money and stay out of CI; the `workflows` evals have no documented command and may not load their pack ([roadmap.md](../roadmap.md#phase-2-pilot-architecture-assessment), item 4) |
| **The guard lets something through.** It parses shell commands, not code: a Python heredoc that writes or opens a socket passes; `gh` is not on its network list; names are not recognised as personal data; skills copied into a project run without it where hooks are locked to plugins | refusal of raw reads of personal files; the scripts print counts; `tests/test_guard.py` | the limits are listed in [crosscutting.md](crosscutting.md#the-guard-hook); `gh` is [roadmap.md](../roadmap.md#phase-1-foundations), item 7 |
| **The guard blocks work instead.** In `claude -p` nobody can answer a prompt, so "asks first" means no; that rules the skills out of unattended changes | analysis skills only read; executors will work without the guard, on a run branch in a worktree ([ADR 0013](../adr/0013-executor-skills-change-code-only-on-a-run-branch.md)) | no executor skill exists yet (phase 5) |
| **A shared file drifts between its copies.** Fifty skills each carry their own `render_page.py` and `guard.py` | `tools/sync_shared.py --check` in `make lint` and in `tests/test_skill_files.py` fails on any difference ([ADR 0002](../adr/0002-shared-files-are-copied-into-each-skill.md)) | none while the check runs |
| **A change does not reach people.** Claude Code installs a new copy only when the version changes ([guides/release.md](../guides/release.md)) | [guides/release.md](../guides/release.md) asks for a bump with every change to a pack; a test keeps `plugin.json` and `marketplace.json` equal | nothing checks that a changed pack's version moved; `reference/skills.md` can lag behind the manifests ([roadmap.md](../roadmap.md#phase-1-foundations), item 8) |
| **Claude Code changes under the skills.** The skills depend on its frontmatter, hook events and JSON, `${CLAUDE_SKILL_DIR}` (which does not expand in hook commands), `$CLAUDE_PLUGIN_ROOT` and plugin dependencies | `tests/test_skill_files.py` pins the hook's exact form; `claude plugin validate .` before a push; the hook exits 0 when it finds no guard, so a missing guard does not block the person | a change in Claude Code shows up only when someone runs the skills or the evals |
| **A page or record leaks the machine or the person.** A path, a user name or a personal value written into a page that is sent on | the path rule in [shared/page-format.md](../../shared/page-format.md); the personal guard refuses a Write that would put an e-mail address, IBAN or JMBG on a page; `tests/test_skill_files.py` allows only `example.*` addresses in examples and fixtures | names and other values no pattern recognises |
| **Dated prices and facts go stale.** The cloud price tables and some provider rows carry a date | every price carries its date and source; `--online` asks the live list | a saved table is as old as its date (guess: the cost pages are right only near that date) |
| **The process system is designed, not built.** Twenty-four ADRs describe it; the record schema, the profile and the worktree helper exist, the planner, runner, gates and report renderer do not | the roadmap orders the work and the pilot (phase 2) must pass its eval three runs out of three before the process enters the catalogue ([ADR 0017](../adr/0017-gates-approvals-and-evals.md)) | the record format may still change when the first skill writes one |

## Technical debt

- `pyproject.toml` leaves `plugins/workflows/skills` out of mypy; nothing goes unchecked while those skills hold only
  shared copies ([roadmap.md](../roadmap.md#phase-1-foundations), item 10).
- Seven skills write no `facts` yet, so `chain_status.py` shows none of their open questions when a workflow runs them
  ([roadmap.md](../roadmap.md#phase-2-pilot-architecture-assessment), item 2); several decision and review pages hold less than their archetype recommends, which moves to those skills'
  records in phase 2, item 1.
- `tools/selection_check.py` writes its results into the current folder by default ([roadmap.md](../roadmap.md#phase-1-foundations), item 9).
- The version of a pack is set in both `plugin.json` and `marketplace.json`; Claude Code reads `plugin.json` when both
  are set and recommends one place ([guides/release.md](../guides/release.md#open)).
