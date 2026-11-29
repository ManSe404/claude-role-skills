# Release: how a pack version moves

There are no tags, release branches or channels. A pack reaches people when a pull request that raises its version is
merged to `main`: Claude Code installs a new copy only when the version it computes for the plugin differs from the
one the person has, so a change merged without a version bump does not reach anyone who already installed the pack.

## Every pull request that changes a pack

1. **Raise the version in two places, together.** The pack's `plugins/PACK/.claude-plugin/plugin.json` and its entry in
   `.claude-plugin/marketplace.json`. `tests/test_skill_files.py` (`test_marketplace_and_plugin_manifests_agree`)
   fails when they differ. A patch bump (`0.4.8` to `0.4.9`) for a fix, a changed skill or a new copy of a shared file;
   a minor bump for a new skill. A change to a shared file that every skill carries (`render_page.py`, `guard.py`)
   reaches every pack, so every pack's version moves.
2. **Name every skill in the description.** A new skill goes into the pack's `plugin.json` description and the
   marketplace entry's; the same test checks that every skill of the pack is named.
3. **Write the copies.** `python3 tools/sync_shared.py` after a shared file changes; `make lint` checks them.
4. **Regenerate the skills list.** From the repository root,
   `` awk '/^```$/{f=0} f; /^```python$/{f=1}' docs/reference/skills.md | python3 - ``. It rewrites
   [reference/skills.md](../reference/skills.md) with every pack's version and skills. Nothing checks yet that it is
   current ([roadmap.md](../roadmap.md#phase-1-foundations), item 8).
5. **Update the documents the change makes wrong:** the pack's page in [product/features/](../product/features/), the
   [feature catalogue](../product/features/README.md) when a skill or a status changes, and the
   [roadmap](../roadmap.md) when an item is built.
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
  are set and recommends setting it in one place; here a test keeps the two equal instead.
