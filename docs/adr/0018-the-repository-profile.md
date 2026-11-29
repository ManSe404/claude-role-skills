# 0018. The repository profile: a built-in default, profiles in the user's configuration, differences in the repository

Date: 2026-11-29, when Stefan decided the place and format of the repository profile that
[0016](0016-where-processes-run-and-where-work-items-live.md) left open.

## Status

Accepted

## Context

[0016](0016-where-processes-run-and-where-work-items-live.md) gives every repository a profile (git flow, report
language, coding standard, work tracker) and leaves open where it lives and in what format. Four constraints shape the
answer:

- this repository is public and personal, so it carries nothing of any employer or client: no names, internal
  standards or tracker organisations;
- a work repository should run a process without a change of its own first, because every change there is a pull
  request in someone else's flow;
- the scripts of the packs use the Python standard library only;
- a setting that differs per machine never goes into a repository.

## Decision

- A profile is built from three layers, each overriding the one before:
  1. **The built-in default**, in `shared/`: the GitHub flow. Target branch `main`, squash merges, Conventional
     Commits, `Closes #{n}` for the work item, documents and reports in English, GitHub issues as the tracker (locked),
     and the gate `make lint`, `make typecheck`, `make test`.
  2. **Named profiles in the user's configuration** (`~/.claude/process/profiles/<name>.toml`), with a map from git
     remote patterns to profile names (`~/.claude/process/remotes.toml`). Whatever belongs to an employer or a client
     lives there and never enters this repository. The repository ships one example profile without names.
  3. **The repository's own file**, `.claude/process.toml`, only when the repository departs from its profile:
     `extends = "<name>"` and the fields that differ.
- The profile is chosen by the repository's git remote. A remote that matches no entry stops the process with a
  question, and the person names the profile.
- The format is TOML: people write it, it allows comments, and `tomllib` reads it from the standard library. A script
  checks the merged profile against a schema and refuses unknown keys, as records are checked
  ([0012](0012-step-records-in-a-run-folder.md)).
- The fields:
  - `extends`;
  - `[git]`: `target`, `merge`, `commit` (the message convention), `work_item_ref` (for example `Closes #{n}`);
  - `[language]`: `docs`, `reports`; reports follow the language of the documents unless the profile says otherwise;
  - `[code]`: `standard`, the coding standard that applies;
  - `[tracker]`: `kind`, `project`, `write` (`locked` by default: written only after approval);
  - `[gates]`: `commands`.
- Never in a profile: what differs per machine. The run folder root (`CLAUDE_PAGES_DIR`), the notes folder, the
  worktree root and tokens are environment variables.

## Consequences

- A work repository runs a process with no file of its own; the profile in the user's configuration carries its rules.
- This repository holds no employer name, internal standard or tracker organisation.
- A second machine needs the named profiles as well: they travel with the person's configuration, like the rules.
- A postmortem written into a repository ([0014](0014-reports-are-rendered-from-records.md)) is in the language of that
  repository's documents.
- The loader, the schema, the default and the example are planned in [roadmap.md](../roadmap.md), phase 1 item 12.
