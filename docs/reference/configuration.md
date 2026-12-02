# Configuration

Every setting the skills, the shared scripts and the tools read, and the place in the code that reads it. Nothing
here has a `.env` file: the scripts read a few environment variables, Claude Code sets the rest, and the repository
profile is a set of TOML files. What differs per machine is a variable, never a value in the repository.

## Variables you set

| Variable | Default | What it does | Read by |
|---|---|---|---|
| `CLAUDE_PAGES_DIR` | `~/claude-pages` | the folder the skills write their run folders (records, summaries and reports) to, and the chains their pages, one subfolder per repository or project (`<repo>/`); the guard lets writes there through during a skill's turn. Run folders sit inside it, `<repo>/runs/<run-id>/` ([ADR 0019](../adr/0019-run-folder-and-worktree-layout.md)), and so do the selection check's results, `claude-role-skills/selection/<YYYY-MM-DD-HHMM>/`. Set it per side, one folder for work and one for personal projects, when the two must stay apart | every `SKILL.md`, as `${CLAUDE_PAGES_DIR:-$HOME/claude-pages}` in the commands Claude runs; `pages_dir()` in `shared/guard.py`, which also expands `$NAME`, `${NAME:-default}` and `~` in it and resolves a relative value against the session's folder; `pages_dir()` in `shared/run_folder.py`; `default_out()` in `tools/selection_check.py` |
| `CLAUDE_PROCESS_DIR` | `~/.claude/process` | the folder with your named repository profiles (`profiles/<name>.toml`) and the map from git remotes to them (`remotes.toml`) | `config_dir()` in `shared/profile.py` |
| `CLAUDE_WORKTREES_DIR` | `~/.local/share/claude-worktrees` | the folder that holds the git worktree of each run that changes code, `<repo>/<run-id>/` on the branch `run/<run-id>`; refused inside a repository, inside any other git working tree and inside the folder that holds the repository. Set it per side, as the pages folder | `worktrees_root()` in `shared/worktree.py`, the one place that reads it |
| `GOOGLE_CLOUD_PRICING_API_KEY` | unset | the API key `cloud_prices.py --online` sends to Google Cloud's price list, the Cloud Billing Catalog API, which is not open like the Azure and AWS lists. Make it in any Google Cloud project with the Cloud Billing API enabled and restrict it to that API; it reads public prices only. It travels in the `X-Goog-Api-Key` header, never in a URL, and is replaced by a marker if it ever shows up in the output. Unset, every Google Cloud item comes back `no_key`, with no price and no call made, and the design is priced from a saved table instead. Keep it in your shell or secret store, never in a repository | `CatalogPrices` in `shared/cloud_prices.py`; the name comes from `prices.key_env` in `shared/cloud/gcp.json` |

The planner and the runner use the profile, the run folder script and the gate script; the worktree helper waits
for a template that changes code, and the tracker writer is used by no skill yet ([roadmap.md](../roadmap.md)). The docstring of `shared/run_folder.py`
says it is the only file in `shared/` that reads `CLAUDE_PAGES_DIR`; `shared/guard.py` reads it too, to let page
writes through.

## Variables Claude Code and the system set

You do not set these; the skills depend on them.

| Variable | What it is | Where it is used |
|---|---|---|
| `CLAUDE_SKILL_DIR` | the folder of the skill Claude is running | every `SKILL.md` runs its scripts as `python3 "${CLAUDE_SKILL_DIR}/scripts/NAME.py"`. It does not expand in hook commands, so the `hooks:` block cannot use it |
| `CLAUDE_PLUGIN_ROOT` | the folder of the installed plugin | the first place the `hooks:` command of every `SKILL.md` looks for `skills/SKILL/scripts/guard.py`; the plugin hooks find their scripts here |
| `CLAUDE_PROJECT_DIR` | the project Claude Code was started in | the second place the hook looks, `$CLAUDE_PROJECT_DIR/.claude/skills/SKILL/scripts/guard.py`, for skills copied into a project |
| `HOME` | the user's home folder | the third place the hook looks, `$HOME/.claude`; the default of `CLAUDE_PAGES_DIR` in `shared/guard.py`; the defaults of `CLAUDE_PROCESS_DIR` and `CLAUDE_WORKTREES_DIR` (`Path.home()`) |
| `TMPDIR` | the temp folder | `temp_roots()` in `shared/guard.py`: writes there, in the system temp folder, `/tmp` and `/var/tmp` pass the guard. The guard keeps its per-session state in `claude-role-skills-guard/` under the system temp folder and drops a session's file after two days |
| `LC_ALL` | the locale | `shared/gates.py` sets `LC_ALL=C` for `make -n`, whose notes it reads |
| `GH_REPO` | the `OWNER/REPO` `gh` works on, instead of the remote of the folder it runs in | `gh`, when `shared/tracker.py` runs `gh api repos/{owner}/{repo}/...` in `--repo`; the script itself does not read it |
| `PATH` | where programs are found | `shared/gates.py` looks up a gate's program on it; `shared/tracker.py` runs `gh` and `az` from it (the tests put fake ones first); `fixtures/build_fixture.py` passes it to `git`, together with `HOME` set to the target folder, `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL` set to the null device and `LC_ALL=C`, so a fixture builds the same on every machine |

The exact form of the hook command is held by `tests/test_skill_files.py`; why it searches three places and exits 0
when it finds no guard is in [architecture/crosscutting.md](../architecture/crosscutting.md#how-it-is-wired).

## Configuration files

| File | Where | What it holds | Read by |
|---|---|---|---|
| `profile-default.toml` | `shared/`, and `references/` in a skill that takes the profile | the built-in default profile: the GitHub flow, with a comment on every field | `shared/profile.py` |
| `profiles/<name>.toml` | `$CLAUDE_PROCESS_DIR` | a named profile: only the fields that differ from the profile it `extends`; what belongs to an employer or a client lives here, never in a repository | `shared/profile.py` |
| `remotes.toml` | `$CLAUDE_PROCESS_DIR` | one line per git remote pattern and the profile it picks | `shared/profile.py` |
| `.claude/process.toml` | the target repository | `extends` and the fields where one repository departs from its profile | `shared/profile.py` |
| `processes/<name>.toml` | `plugins/workflows/`, and `references/processes/` in the `plan` and `run` skills | one process template each, checked against `shared/process-schema.json` | `shared/process_check.py` |
| `hooks/hooks.json` | `plugins/software-engineering/` | the Stop hook that refreshes a marked documentation overview using the installed write-docs generator | Claude Code |
| `hooks/hooks.json` | `plugins/workflows/` | the `UserPromptSubmit` nudge and the `Stop` hand-back check. Each shell command finds its script under `${CLAUDE_PLUGIN_ROOT}` and exits silently when it is missing | Claude Code |

Every field, its values and its default are in [guides/setup.md](../guides/setup.md#writing-a-profile); the fields are
fixed by [ADR 0018](../adr/0018-the-repository-profile.md) and checked against `shared/profile-schema.json`, which
refuses an unknown key; `tracker.types` was added by [ADR 0025](../adr/0025-tracker-item-types-in-the-profile.md).
`gates.commands` is what `shared/gates.py` runs; `tracker` (its `kind`, `project`, `write` and `types`) is what
`shared/tracker.py` writes to:

| Field | What the tracker writer does with it |
|---|---|
| `tracker.kind` | `github` writes through `gh api`, `azure-devops` through `az boards`; `none` stops it (exit 3) |
| `tracker.project` | Azure DevOps: the project every `az boards work-item create` names; it stops when the field is empty |
| `tracker.write` | `locked` refuses `apply` before any call (exit 4); `approved` lets it write a plan that `--approved-by` names a person for |
| `tracker.types` | the label (GitHub) or the work item type (Azure DevOps) of each level: `epic`, `feature`, `task`. Azure DevOps needs them; a saved profile without them stops it, so a type is never guessed |

The Azure DevOps organisation is not a profile field: `--org URL` passes it to `az`, and without it `az` uses its own
default (`az devops configure --defaults organization=...`) or detects it from the remote of `--repo`. The tracker
writer keeps what it wrote in a state file beside the plan, `<plan>.state.json` ([data-model.md](data-model.md)).

## Flags that act as settings

A few behaviours are switched per call rather than per machine, so they are flags: `--online` and `--timeout` on
`shared/cloud_prices.py` and on `dependency-audit`'s own `deps.py` (the only outbound calls the skills make; the guard
asks first, and Google Cloud's prices also need `GOOGLE_CLOUD_PRICING_API_KEY`), `--timeout` on `shared/gates.py` (900 seconds per command), `--timeout` and `--org` on
`shared/tracker.py` (60 seconds per tracker call), and `--out`, `--budget` and `--model` on
`tools/selection_check.py`. The shared scripts and the tools are in
[cli.md](cli.md); a skill's own scripts are run as its `SKILL.md` says.
