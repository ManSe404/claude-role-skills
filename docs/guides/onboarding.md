# Onboarding: your first hour

For a person or an agent who will work on this repository. Each step links the document that holds the detail; this
page only gives the order.

1. **What and why.** Read [product/vision.md](../product/vision.md) and the [glossary](../product/glossary.md):
   the role packs are the catalogue of steps, and the process system (partly built: the planner, the runner, thirteen templates and the executor skills `fix`, `implement`, `write-tests`, `write-docs`, `upgrade-deps` and `iac-change`) composes them.
2. **The rules.** Read [CLAUDE.md](../../CLAUDE.md): the layout, the rules for a skill, the checks.
3. **Set up and check.** `make install`, then `make check` ([development.md](development.md)). Everything is offline
   and needs no key.
4. **See a page.** Render an example and open it in a browser:
   `python3 shared/render_page.py plugins/ai-architect/skills/ai-architecture/references/example.json -o "$(mktemp -d)/page.html"`.
5. **Run a skill's scripts on a fixture.** Build one, then run the scripts a skill's Steps name:
   `python3 fixtures/build_fixture.py acme-orders "$(mktemp -d)/acme-orders"`; the commands are in
   [reference/cli.md](../reference/cli.md) and in the skill's `SKILL.md`.
6. **How it fits together.** [architecture/overview.md](../architecture/overview.md), then
   [building-blocks.md](../architecture/building-blocks.md) and [runtime.md](../architecture/runtime.md).
7. **What comes next.** [roadmap.md](../roadmap.md): pick an item; the decisions behind it are in [adr/](../adr/).

Before the first pull request: [release.md](release.md) for the version bump and the generated skills list, and
[testing.md](testing.md) for what costs money and runs only when asked.
