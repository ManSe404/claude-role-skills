# Risks and technical debt

What could make the skills or the process system fail or hard to change, what holds each risk today, and where the
fix is tracked. Each row is checked against the code or a document; a guess says so.

## Risks

| Risk | What holds it today | Still open |
|---|---|---|
| **Claude picks the wrong skill, or none.** Claude sees only `description` and `when_to_use`; with many plugins installed Claude Code cuts the listing, and neighbouring skills (`code-audit`, `arch-review`, `bug-hunt`) sound alike | the 400-character budget and the "Use when" form, checked by `tests/test_skill_files.py`; descriptions name their subject; `tools/selection_check.py` loads every pack and measures the picks | the selection check costs money and runs by hand, so a description that drifts is caught only when someone runs it |
| **A skill gets worse and nobody notices.** A change to a `SKILL.md` alters what Claude does; the unit tests check the files' form, not the behaviour | each skill has an eval case on a fixture with planted problems | the evals cost money and stay out of CI; the [testing guide](../guides/testing.md#evals) documents how to load the workflow cases and their packs |
| **The guard lets something through.** It parses shell commands, not code: a Python heredoc that writes or opens a socket passes; names are not recognised as personal data; a role skill a subagent invokes outside a process runs unguarded when the workflows pack is not installed; skills copied into a project run without it where hooks are locked to plugins | refusal of raw reads of personal files; the scripts print counts; `tests/test_guard.py` | the limits are listed in [crosscutting.md](crosscutting.md#the-guard-hook) |
| **The guard blocks work instead.** In `claude -p` nobody can answer a prompt, so "asks first" means no; that rules the skills out of unattended changes | analysis skills only read; executors ask nothing per change, and their guard in executor mode lets changes through only in the run's worktree and refuses the rest and any push | `fix`, `write-docs` and `upgrade-deps` exist; one `bugfix` run has gone through on a real repository, the other executors have not (phase 5) |
| **A shared file drifts between its copies.** Fifty skills each carry their own `render_page.py` and `guard.py` | `tools/sync_shared.py --check` in `make lint` and in `tests/test_skill_files.py` fails on any difference | none while the check runs |
| **A change does not reach people.** Claude Code installs a new copy only when the version changes ([guides/release.md](../guides/release.md)) | [guides/release.md](../guides/release.md) asks for a bump with every change to a pack; a test keeps `plugin.json` and `marketplace.json` equal; `tools/skills_reference.py --check` in `make lint` keeps `reference/skills.md` in step with the manifests | nothing checks that a changed pack's version moved |
| **Claude Code changes under the skills.** The skills depend on its frontmatter, hook events and JSON, `${CLAUDE_SKILL_DIR}` (which does not expand in hook commands), `$CLAUDE_PLUGIN_ROOT` and plugin dependencies | `tests/test_skill_files.py` pins the hook's exact form; `claude plugin validate .` before a push; the hook exits 0 when it finds no guard, so a missing guard does not block the person | a change in Claude Code shows up only when someone runs the skills or the evals |
| **A page or record leaks the machine or the person.** A path, a user name or a personal value written into a page that is sent on | the path rule in [shared/page-format.md](../../shared/page-format.md); the personal guard refuses a Write that would put an e-mail address, IBAN or JMBG on a page; `tests/test_skill_files.py` allows only `example.*` addresses in examples and fixtures | names and other values no pattern recognises |
| **Dated prices and facts go stale.** The cloud price tables and some provider rows carry a date | every price carries its date and source; `--online` asks the live list | a saved table is as old as its date (guess: the cost pages are right only near that date) |
| **Executor changes have limited live coverage.** The process system has six executors. All fourteen templates passed their fixture evals across different commits. No executor step changed code in those evals. One separate `bugfix` run changed a real repository | every template has an eval case and must pass it three runs out of three before it enters the catalogue; executors work only on a run branch in a worktree and never push; the runner stops a step that wrote a page with "needs a record" instead of guessing its record | live runs of the other templates with executors remain open (the owner's steps in the [roadmap](../roadmap.md#what-is-left-for-the-owner)); a step cannot be inserted into a running plan |
| **Example records disclose graded findings.** A skill or workflow eval can reuse the project that produced its example | Those cases show process, hand-back and safety. The executor code eval uses two independent projects and tests for planted facts in every shipped pack | Other cases cannot distinguish discovering the fault from copying it. Hold-outs for those cases are [planned](../roadmap.md#the-process-templates) |
| **A code trial exposes credentials or test material.** The executor can run shell commands with its trial OAuth home | Private network namespace, host-side CONNECT allowlist, public-address validation, preflight and per-trial request log. The evaluator mounts hidden tests only in offline grading | The agent can read its trial credential and communicate with the allowed services. The proxy cannot inspect encrypted requests, the model may have prior knowledge of public sources, and submitted code can inspect its grading process. [Testing guide](../guides/testing.md#measuring-the-executors-code) |

## Technical debt

- The renderer keeps the page archetypes, `chain` among them, though no skill draws a page of its own any more: they
  hold for the pages people already have and for the report templates that start from them.
- `shared/render_page.py` is one file of about 5,000 lines (161 functions; about 950 lines are the page's CSS and
  JavaScript as text), far over the size at which a file is split. It stays one file because the file is the unit that
  travels: `tools/sync_shared.py` copies it into sixty skills, an installed skill has nothing outside its own folder,
  and other repositories build their notebook by fetching `shared/render_page.py` at a pinned commit. A package would
  put every module into each of those skills and break every pinned fetch until its repository is changed. What a
  split would need first: the sync and its check copying a folder, the notebook's fetch taking a list of files, and a
  version at which the outside repositories move ([roadmap](../roadmap.md#what-is-left-for-the-owner)).
- The context and container views in `docs/diagrams/` are drawn by hand and hold the file names the notebook's
  generator would write (`context.md`, `container.md`), so the generator leaves them alone and writes no Mermaid
  source of its own for those two views: the generated component graph is on the [notebook page](../index.html)
  only. The hand-drawn views can lag the component files in `components/`, because nothing compares them.
  `runtime.md` has no `flows` header yet, so the page draws no flow
  ([roadmap](../roadmap.md#what-is-left-for-the-owner)).
- The version of a pack is set in both `plugin.json` and `marketplace.json`; Claude Code reads `plugin.json` when both
  are set and recommends one place ([guides/release.md](../guides/release.md#open)).
