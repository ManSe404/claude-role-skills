# Setup: install and use the skills

You need Claude Code, `git` and Python 3.11 or newer. The scripts use the standard library only, so nothing else is
installed. To work on the repository itself, see [development.md](development.md).

## As plugins

Inside Claude Code:

```text
/plugin marketplace add ManSe404/claude-role-skills
/plugin install software-engineering@claude-role-skills
/plugin install ai-architect@claude-role-skills
/plugin install ai-engineering@claude-role-skills
/plugin install data-architect@claude-role-skills
/plugin install data-engineer@claude-role-skills
/plugin install data-analyst@claude-role-skills
/plugin install data-scientist@claude-role-skills
/plugin install software-architect@claude-role-skills
/plugin install cloud-architect@claude-role-skills
/plugin install solutions-architect@claude-role-skills
/plugin install workflows@claude-role-skills
```

`solutions-architect` also installs `ai-architect`, `data-architect`, `software-architect` and `cloud-architect`, so on
its own it brings the four specialists. It only loads with them present: with `--plugin-dir` you must pass all five
folders, or Claude Code reports the dependency as unsatisfied and drops the pack. `workflows` installs every other
pack in the same way.

Then `/software-engineering:codebase-map`, `/software-engineering:impact order_total`,
`/ai-architect:ai-pattern brief.md`, and so on. Claude also picks a skill by itself when your request matches its
description. Each `SKILL.md` says its job, its input, its steps, its output, what it reads, what it writes and what it
never does: read a skill before you use it.

## Copied into one project

```bash
git clone https://github.com/ManSe404/claude-role-skills
cd claude-role-skills
mkdir -p /path/to/your-project/.claude/skills
cp -r plugins/*/skills/* /path/to/your-project/.claude/skills/
```

This copies every skill of every pack, the workflow skills included. A workflow runs its steps by their bare names
with the Skill tool, so a copied workflow finds the copied skills beside it; copy a workflow only together with the
skills it chains (each `SKILL.md` names them): a step it cannot find shows on its page as not run, and the chain is
not done.

A skill copied this way still finds its guard (the hook looks under `$CLAUDE_PROJECT_DIR/.claude`), unless your
organization locks hooks to plugins; see [architecture/crosscutting.md](../architecture/crosscutting.md). The process
templates travel inside the `plan` and `run` skills, but the prompt nudge of the `workflows` pack is a plugin hook
and comes only with the plugin.

## Taking work through the process system

Type `/workflows:plan <task>` (for example `/workflows:plan architecture assessment of this repository`). The planner
sets the level, picks the process template, writes the plan into a run folder under the pages folder and shows it
with its cost; nothing runs until you say yes. On your yes it records the approval and starts `/workflows:run` with
the run folder, which carries the plan out step by step and ends in a summary and the report; a run that changes
code works on its own branch in a worktree and stops for your merge approval before it pushes and opens the pull
request. The fourteen templates, and where each stops for you, are in
[running-a-process.md](running-a-process.md#the-templates). With the `workflows` plugin installed, a plain request
that reads as such work (a bug, a review, documentation, an incident, a brief, a dependency upgrade) gets a nudge
toward the planner; small edits stay with Claude. The planner picks the process by the kind of input and the
level; every process is a draft until its eval passes, so it proposes the one its rules point to and your yes starts
it, or you name the process in the task.

## Where the records and reports go

Outside your repository, to `$CLAUDE_PAGES_DIR/<repo>/`, or `~/claude-pages/<repo>/` when the variable is not set.
Each run keeps its records and `summary.md` in `<repo>/runs/<run-id>/`. A standalone skill returns their paths and
renders a report only if you ask for one. A process produces its report at the end. A chain's page sits next to its
JSON, so a later run can compare. `render_page.py --index` lists the pages and runs and links reports where available.

`CLAUDE_PAGES_DIR` moves the pages folder; `CLAUDE_PROCESS_DIR` holds your named repository profiles
([below](#the-repository-profile)); `CLAUDE_WORKTREES_DIR` holds the git worktree of each run that changes code. Set
the pages and worktree folders per side when work and personal runs must stay apart. Every variable, its default and
the code that reads it: [reference/configuration.md](../reference/configuration.md).

## The repository profile

The process system reads one profile per repository: its git flow, the language of its documents and reports, the
coding standard, the work tracker and whether a process may write to it, and the gate commands
([ADR 0018](../adr/0018-the-repository-profile.md)). The run records it in `run.json`; the gate script
(`shared/gates.py`) takes `gates.commands` from it, the tracker writer (`shared/tracker.py`) `tracker`, the report
renderer `language.reports`, the worktree helper `git.target`, and the executor skills the commit convention and the
work-item reference. `shared/profile.py` builds it from three layers, each overriding the one before field by field (a
table such as `tracker.types` key by key, a list such as `gates.commands` whole):

1. **The built-in default**, [shared/profile-default.toml](../../shared/profile-default.toml): the GitHub flow.
2. **A named profile** in your configuration, `$CLAUDE_PROCESS_DIR/profiles/<name>.toml`. What belongs to an employer
   or a client lives here and never in a repository. It is chosen by `--profile NAME`, else by `extends` in the
   repository's own file, else by the repository's git remote through `$CLAUDE_PROCESS_DIR/remotes.toml`. A named
   profile may `extends` another; the name `default` means the built-in default alone.
3. **The repository's own file**, `.claude/process.toml`, only where the repository departs from its profile:
   `extends = "<name>"` and the fields that differ.

With no `remotes.toml`, and with no configuration at all, the built-in default applies. Once `remotes.toml` exists, a
repository whose remote matches none of its patterns, or that has no remote, stops with a question: exit 3 and JSON
with the remote and the known profiles. Answer it with `--profile NAME`, with `extends` in the repository's
`.claude/process.toml`, or by adding the remote to `remotes.toml`.

```bash
python3 shared/profile.py <repo>                  # the merged profile, the layers read and the layer that set each field
python3 shared/profile.py <repo> --profile <name> # the same with a named profile instead of the one the remote picks
python3 shared/profile.py --check <file>          # check one profile file
```

The output is JSON: `profile` (the merged fields), `sources` (for each `section.field`, and each key of a table such
as `tracker.types.task`, the layer that set it:
`default`, `profile:<name>` or `repository`), `layers` (the files read, base first), `name` and `chosen_by` (`option`,
`repository`, `remote` or `none`).

### Writing a profile

A profile file holds only the fields that differ from the layer below; [shared/profiles/example.toml](../../shared/profiles/example.toml)
is one for a team on Azure DevOps. Every file and the merged result are checked against
[shared/profile-schema.json](../../shared/profile-schema.json), and an unknown key is refused.

| Field | Values | Default |
|---|---|---|
| `extends` | the named profile to start from; `default` is the built-in | the built-in |
| `git.target` | the branch a run's pull request targets | `main` |
| `git.merge` | `squash`, `merge` or `rebase` | `squash` |
| `git.commit` | the commit message convention | `conventional` (Conventional Commits) |
| `git.work_item_ref` | how a commit or pull request names its work item: `{n}` is an issue number, `{id}` a work item id; empty for none | `Closes #{n}` |
| `language.docs` | `en` or `sr` | `en` |
| `language.reports` | `en`, `sr`, or `docs` to follow the documents; the merged profile holds the language it resolved to, and `report.py` writes a run's report in it (Serbian in Latin script) | `docs` |
| `code.standard` | the coding standard that applies | `repository` (the repository's own conventions) |
| `tracker.kind` | `github`, `azure-devops` or `none` | `github` |
| `tracker.project` | the project in the tracker; empty on GitHub | empty |
| `tracker.write` | `locked`: nothing is written to the tracker; `approved`: the tracker writer may write a plan the person approved | `locked` |
| `tracker.types.epic`, `.feature`, `.task` | the tracker's name for each level ([ADR 0025](../adr/0025-tracker-item-types-in-the-profile.md)): on GitHub the label that marks it, in Azure DevOps the work item type of the project's process, such as `User Story` (Agile) or `Product Backlog Item` (Scrum); a layer that sets one keeps the others | `epic`, `feature`, `task` (the GitHub labels) |
| `gates.commands` | the commands a gate runs, in order; at least one | `make lint`, `make typecheck`, `make test` |

What differs per machine never goes into a profile: the pages folder, the notes folder, the worktree root and tokens
are environment variables.

### Mapping remotes to profiles

`$CLAUDE_PROCESS_DIR/remotes.toml` holds one line per pattern, the pattern quoted, and the profile it picks:

```toml
"github.com/example-user/*" = "personal"
"dev.azure.com/example-org/*" = "team"
"ssh.dev.azure.com/v3/example-org/*" = "team"
```

A remote and a pattern are compared without the scheme, the user, the port and `.git`, so
`git@github.com:example-user/tool.git` and `https://github.com/example-user/tool` both match the first line, and a
pattern may be written in either form. A pattern is a shell glob (`*` also crosses `/`) and case does not matter. When
several patterns match, the longest wins. Where a host's ssh path differs from its https path, as Azure DevOps's does,
list both.

## A CLAUDE.md for your project

`roles/` has one CLAUDE.md starter per role. Copy the part below the line into your project's CLAUDE.md and adapt it;
the project's own facts (stack, commands, standards) go above it.
