# 0027. Every pack shares one version

Date: 2026-12-01, when Stefan installed the packs one by one from claude.ai and found eleven different numbers for
one repository.

## Status

Accepted. Replaces the rule in [guides/release.md](../guides/release.md) that each pack's version moves on its own.

## Context

- The marketplace lists eleven packs. Until now each had its own version, moved only by a change to that pack:
  `software-engineering` was at 0.4.32, `workflows` at 0.1.42 and `ai-engineering` at 0.1.5 on the same commit.
- The packs are not independent. `workflows` runs the skills of the other ten as its steps and declares them as
  dependencies, and every skill on records carries its own copy of the shared scripts (`run_folder.py`,
  `record_check.py`, `report.py`). A fix to a shared script, such as
  [#79](https://github.com/ManSe404/claude-role-skills/pull/79), changes every pack at once.
- Claude Code installs a new copy of a pack only when its version changes, and the packs synced from claude.ai are
  updated there, pack by pack. With eleven numbers a person can hold a new `workflows` next to an older
  `software-engineering`, and nothing tells them the copies of the shared scripts differ.
- "Which version do you have" took eleven answers, and none of them named a state of the repository.

## Decision

- Every pack has the same version: one number in every `plugins/<pack>/.claude-plugin/plugin.json` and in every
  entry of `.claude-plugin/marketplace.json`. The first shared version is 0.5.0, above every version a pack had, so
  every installed copy updates.
- Every pull request that changes a pack moves the shared version with `python3 tools/bump_version.py patch` (a
  fix, a changed skill, a new copy of a shared file) or `minor` (a new skill or a new pack); a whole version such
  as `1.0.0` is given when it is chosen. The script writes the twelve manifests and the header of every example
  record (which names its pack's version) together, and changes nothing else.
- `tests/test_skill_files.py` fails when the packs disagree; `tests/test_bump_version.py` holds the script to it.
- The version of a record (`version` in a step record, a plan and `run.json`) stays the version of the pack that
  wrote it, which is now the version of the repository.
- Options that lost: a version per pack (the state before, above); a version per pack with a shared "release"
  number beside it (two numbers to keep in step, and Claude Code reads only the pack's); git tags per release (Claude
  Code does not read them; the roadmap keeps tags and channels as a proposal).

## Consequences

- One number names one state of the repository, and the same number on every pack means every copy of the shared
  scripts matches.
- A change to one pack makes every pack update, so a person downloads all eleven for a fix in one. The packs are
  small text and scripts, and a mixed set costs more to find than a download.
- `guides/release.md`, `guides/development.md`, "Moving a skill to records" in `shared/record-format.md` and
  `CLAUDE.md` say to run the script instead of raising one pack's version.
- A pull request that is open while another one moves the version conflicts on the twelve version lines; rebasing
  and running the script again resolves it.
