# Deployment: how the packs reach a machine

Nothing here is deployed to a server. The repository is a Claude Code plugin marketplace, and a pack runs on the
machine of the person who installed it, inside their Claude Code session.

## The two ways in

| Way | How | What the person gets |
|---|---|---|
| As plugins | `/plugin marketplace add ManSe404/claude-role-skills`, then `/plugin install PACK@claude-role-skills` | Claude Code fetches the marketplace from GitHub and installs the pack's folder, `plugins/PACK/`, as it is in git, into its own plugin folder. `dependencies` in `plugin.json` installs the packs it builds on (`solutions-architect` brings the four specialists, `workflows` every other pack) |
| Copied into one project | copy `plugins/PACK/skills/*` into the project's `.claude/skills/` | the skills alone, without the manifests; the hook still finds the guard under `$CLAUDE_PROJECT_DIR/.claude`, unless the organization locks hooks to plugins |

The steps are in [guides/setup.md](../guides/setup.md). Because an installed pack is only its own folder, every file a
skill needs is inside it, and the shared files are copied in and committed
([ADR 0002](../adr/0002-shared-files-are-copied-into-each-skill.md),
[building-blocks.md](building-blocks.md#how-a-shared-file-reaches-a-skill)).

## Where it runs

- **Claude Code**, in the terminal or the desktop app, on the person's machine. It picks a skill, registers its hook
  and runs its scripts with the `python3` it finds: Python 3.11 or newer and its standard library, nothing installed.
  `git` is needed by the scripts that read history and by `worktree.py`.
- **Mission Control**, which reads the same installed plugins, for long and unattended runs: a run's approved plan
  becomes a mission (`mission_from_plan.py write`) whose checks Mission Control runs once the run has ended, on the
  newest commit of the run's branch, in its own export of that commit, with the `python3` on its PATH ([ADR 0016](../adr/0016-where-processes-run-and-where-work-items-live.md),
  phase 3 of the [roadmap](../roadmap.md), [guides/running-a-process.md](../guides/running-a-process.md)). Mission
  Control runs on the person's machine; nothing in this repository starts it.
- **Claude Code's workflow runtime** runs `plugins/workflows/workflows/run-plan.js` as `/workflows:run-plan`, in the
  background of a session; the plugin ships the script in its `workflows/` folder, where Claude Code finds a plugin's
  workflows.

What the skills write lands outside every repository, in folders the person's environment names
([data.md](data.md), [reference/configuration.md](../reference/configuration.md)). The only network calls are opt-in
(`--online` in `deps.py` and `cloud_prices.py`), each with a timeout, and the guard asks before them. Google Cloud's
price list also needs an API key the person sets in `GOOGLE_CLOUD_PRICING_API_KEY`; it goes in a header and never
into the output.

## Versions

Each pack has its own version, in its `plugin.json` and in its entry in `.claude-plugin/marketplace.json`, which a test
keeps equal. A merge to `main` is what reaches people: there are no tags, release branches or channels yet. How a
version moves is in [guides/release.md](../guides/release.md).

## The repository's own pipeline

CI (`.github/workflows/ci.yml`, job `checks`) runs `make install`, `make lint`, `make typecheck` and `make test` on
Ubuntu for every push to `main` and every pull request, with a 20-minute limit. It builds nothing and publishes
nothing. `claude plugin validate .` and the evals run by hand, because they need the Claude CLI and cost money.
