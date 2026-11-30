# Preparing a release

A release names a version of the code and says what changed for the people who use it. Preparing it means knowing
exactly what is in the range, what version that makes, and how to take it back. Cutting it (the commit, the tag, the
push, the deploy) stays with the person.

## The bump

Semantic versioning from Conventional Commits:

| In the range | Bump |
|---|---|
| a breaking change (`type!:`, or `BREAKING CHANGE:` in the body) | major; minor before 1.0.0 |
| `feat` | minor |
| `fix`, `perf` | patch |
| only `docs`, `test`, `build`, `ci`, `chore`, `style`, `refactor` | none: no release is needed for users |

The highest wins. `release_facts.py` applies the table to the commits that follow the convention and lists the rest as
`unclassified`; while any is unclassified the bump is not `certain`.

## A commit in another form

Many repositories write `area: what changed` or plain sentences. Read the diff and classify by what the commit does,
with the evidence in the record:

- a new option, route, command, field, file format or capability: `feat`;
- a behaviour corrected to what was intended or documented: `fix`;
- an input that was accepted and is now refused, an option or route removed, a meaning changed: breaking;
- the rest by what it touches (`docs`, `test`, `build`, `ci`, `refactor`).

When the diff alone cannot say what was intended (a removed branch that may be a bug or a decision), tag it `guess`
and say so in the version decision.

## What blocks a release

- a test removed in the range that nobody has explained: the release would ship what the test guarded;
- a commit that undoes an earlier fix, or a known failure the range introduced (a log, an issue, a record of
  `bug-hunt` or `incident-triage` in the run);
- version files that disagree with each other or with the last tag;
- checks that fail.

A blocker is a finding with its place, and the verdict says the release waits for it.

## The changelog

Write the entry in the repository's own format, read from its changelog file:

- **Keep a Changelog**: `## [x.y.z] - YYYY-MM-DD`, then `### Added`, `### Changed`, `### Deprecated`, `### Removed`,
  `### Fixed`, `### Security`; breaking changes first and said as such;
- **version headings**: the last entry's heading with the new version and date, and its sections as it uses them;
- **none**: start `CHANGELOG.md` in Keep a Changelog.

One line per change, in the words of the person who uses the software (what they can do now, what no longer happens),
ending with the commit or pull request. Docs, tests, build and CI changes stay out unless a user notices them.

## Checks before

The repository's own first: the CI commands, `make check` or its targets, the package scripts. Then one check per
risk the range shows: a removed test restored or its removal explained; the input that failed run again; every version
file at the new version.

## Rollback

Numbered steps a person on call can follow:

1. Redeploy the previous release (its tag and commit), the way the repository deploys; when the repository does not
   show how, say so.
2. What a redeploy does not undo: a schema change or migration (a down migration or a restore), a setting the new
   code reads (left in place, harmless or not), a dependency change (rebuild from the previous lockfile).
3. How to see that the rollback worked: the health check, the job that failed, the number that was wrong.
4. Revert the range on the main branch by a pull request, so the branch matches what runs.
