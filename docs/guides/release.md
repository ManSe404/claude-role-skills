# Release: how the version moves

There are no tags, release branches or channels. Every pack shares one version
([ADR 0027](../adr/0027-every-pack-shares-one-version.md)), and the packs reach people when a pull request that moves
it is merged to `main`: Claude Code installs a new copy only when the version it computes for a plugin differs from the
one the person has, so a change merged without a version bump does not reach anyone who already installed the packs.

## Every pull request that changes a pack

1. **Move the shared version with the script.** `python3 tools/bump_version.py patch` for a fix, a changed skill or a
   new copy of a shared file (`0.5.0` to `0.5.1`); `minor` for a new skill or a new pack (`0.5.1` to `0.6.0`); a whole
   version such as `1.0.0` when it is chosen. It writes every `plugins/PACK/.claude-plugin/plugin.json`, every entry
   of `.claude-plugin/marketplace.json` and the top-level `version` of every `references/example-record.json`
   (which names its pack's version) together, and nothing else; `--check` prints the version.
   `tests/test_skill_files.py` (`test_marketplace_and_plugin_manifests_agree`) fails when a pack's two manifests
   differ or the packs disagree.
2. **Name every skill in the description.** A new skill goes into the pack's `plugin.json` description and the
   marketplace entry's; the same test checks that every skill of the pack is named.
3. **Write the copies.** `python3 tools/sync_shared.py` after a shared file changes; `make lint` checks them.
4. **Regenerate the skills list.** `python3 tools/skills_reference.py` rewrites
   [reference/skills.md](../reference/skills.md) with every pack's version and skills; `make lint` fails while it is
   stale.
5. **Update the documents the change makes wrong:** the pack's page in [product/features/](../product/features/), the
   [feature catalogue](../product/features/README.md) when a skill or a status changes, and the
   [roadmap](../roadmap.md) when an item is built. Run `make docs` after the edits so the overview carries the new version.
6. **Check.** `make check` and `claude plugin validate .` locally; CI runs `make lint`, `make typecheck` and
   `make test` on the pull request (the job `checks`), and on the public repository it is a required check.
7. **Merge** with a squash once CI is green. `main` accepts no direct push.

## How people get it

- With auto-update on for this marketplace (off by default; the person turns it on under Marketplaces in `/plugin`),
  Claude Code updates the pack on its own after a session starts.
- Otherwise the person runs `/plugin marketplace update claude-role-skills` in a session, or
  `claude plugin update PACK@claude-role-skills` in the shell. The new version loads in the next session.
- A project that copied the skills into `.claude/skills/` copies them again.

## Evals before a release

The evals (`claude plugin eval`) and the selection check cost money, so they are not part of a release and run only
when asked ([testing.md](testing.md)). Their results stay outside the repository.

## Open

- Versions people can pin, a stable channel and a regression gate are a proposal, not agreed
  ([roadmap.md](../roadmap.md#versions-and-release-channels)).
- The version is set in both `plugin.json` and `marketplace.json`. Claude Code takes the `plugin.json` value when both
  are set and recommends setting it in one place; here `tools/bump_version.py` writes both and a test keeps them equal.
- Packs synced from claude.ai are updated on claude.ai, not with `claude plugin update`: there the person updates all
  of them together, so the copies of the shared scripts match.
