# Command line

Every shared script and every repository tool, with its commands and flags as its `--help` prints them. The shared
scripts are Python 3.11+, standard library only, and print JSON on stdout; all but `worktree.py` are read-only. In a
skill a shared script is its copy, run as `python3 "${CLAUDE_SKILL_DIR}/scripts/NAME.py"`; in the repository it is
`python3 shared/NAME.py`. A skill's own scripts are listed per skill in [skills.md](skills.md), and its `SKILL.md`
says how it runs them. The environment variables they read are in [configuration.md](configuration.md).

Exit codes, unless a script says otherwise below: `0` done, `1` a check found a problem or the script refused,
`2` a usage error or an input it cannot read (`argparse` also exits `2` on a bad flag).

## Make targets

One command per verb; CI calls the same targets ([guides/development.md](../guides/development.md)).

| Target | What it runs |
|---|---|
| `make help` | lists the targets |
| `make install` | `uv sync --frozen`: the dev tooling from the lockfile |
| `make lint` | `ruff format --check .`, `ruff check .`, `python3 tools/sync_shared.py --check` |
| `make format` | `ruff format .`, `ruff check --fix .` |
| `make typecheck` | `mypy`, strict, over the files listed in `pyproject.toml` |
| `make test` | `pytest -q`: the offline tests |
| `make check` | `lint`, `typecheck` and `test`: everything CI runs |

`claude plugin validate .` and `claude plugin eval` are Claude Code commands, outside the Makefile
([guides/testing.md](../guides/testing.md)).

## Pages, records and documents

### render_page.py

Validates a page JSON and draws it.

```text
render_page.py PAGE.json -o PAGE.html        # the page, one self-contained file
render_page.py PAGE.json --md -o PAGE.md     # the same page as a Markdown note; drawings become tables
render_page.py PAGE.json --check             # validate only, write nothing
render_page.py --site SITE.json              # every page of a set, with a header linking them
render_page.py --index FOLDER                # FOLDER/index.html, listing every page under it
```

| Flag | What it does |
|---|---|
| `-o`, `--output OUTPUT` | where to write the HTML, or the Markdown with `--md` |
| `--md` | write a Markdown note instead of HTML |
| `--site SITE` | write all the pages of a site JSON; nothing is written when one of them is invalid |
| `--index INDEX` | write `index.html` in that folder |
| `--check` | validate against `page-format.md`, `page-schema.json` and the page's archetype; write nothing |

Exit `1` when the page is invalid, with each problem and its JSON path.

### chain_status.py

Where a chain of skills stands in one pages folder: each step's newest page, its date, verdict, findings and open
items, each page checked with the `render_page.py` beside it.

```text
chain_status.py --folder FOLDER --steps STEPS [--since YYYY-MM-DD]
```

| Flag | What it does |
|---|---|
| `--folder FOLDER` | the pages folder of one repository or project (required) |
| `--steps STEPS` | the skills of the chain, in order, comma-separated (required) |
| `--since SINCE` | a page dated before this day is stale and counts as missing |

Exit `2` when the folder does not exist.

### record_check.py

Checks a step record, a run's plan or a `run.json` against `record-schema.json`, plus the cross-checks the schema
cannot express ([shared/record-format.md](../../shared/record-format.md)).

```text
record_check.py FILE [--kind record|plan|run]
```

| Flag | Default | What it does |
|---|---|---|
| `--kind` | detected: `run.json` or a file with `profile` is a run, one with `template` a plan, anything else a record | what the file is |

Exit `1` on a problem, `2` when the file or the schema cannot be read.

### doc_check.py

Checks a document against a template in `shared/templates/`, or prints a template as a skeleton.

```text
doc_check.py FILE --template NAME [--lang en|sr]
doc_check.py --skeleton NAME [--lang en|sr]
doc_check.py --list
```

| Flag | Default | What it does |
|---|---|---|
| `--template TEMPLATE` | | the template the document follows: `adr`, `item`, `task-ticket`, `postmortem`, `diagram-context`, `diagram-container`, `diagram-flow` |
| `--skeleton NAME` | | print the template as a skeleton to fill |
| `--list` | | the templates and their headings, as JSON |
| `--lang {en,sr}` | detected; `en` for `--skeleton` | the language of the headings |
| `--templates TEMPLATES` | the folder beside the script (`references/templates/` in a skill) | another templates folder |

Exit `1` on a problem (a missing or misplaced heading, a placeholder or guide comment left, Mermaid C4 syntax, a
node id without a kind prefix, a class never defined); warnings do not fail.

## The process system

Neither is used by a skill yet ([roadmap.md](../roadmap.md)).

### profile.py

Merges a repository's profile from the built-in default, the named profile its git remote picks and its own
`.claude/process.toml`, and prints it with the layer that set each field
([guides/setup.md](../guides/setup.md#the-repository-profile)).

```text
profile.py [REPO] [--profile NAME]
profile.py --check FILE
```

| Flag | Default | What it does |
|---|---|---|
| `REPO` | the current folder | the repository |
| `--profile NAME` | the profile `extends` or the remote picks | the named profile to use instead |
| `--check FILE` | | check one profile file against `profile-schema.json` and stop |

Exit `1` when a profile is invalid (not TOML, an unknown key, a value outside its enum, a missing named profile, an
`extends` cycle); `3` when `remotes.toml` exists and the remote matches none of its patterns, with the remote and the
known profiles in the JSON.

### worktree.py

Makes, inspects and removes the git worktree of a run, `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>/` on the branch
`run/<run-id>`. The only shared script that writes, and only that worktree and its branch; it never commits, pushes,
fetches or prunes.

```text
worktree.py create REPO RUN_ID [--base BRANCH]
worktree.py status REPO RUN_ID [--base BRANCH]
worktree.py remove REPO RUN_ID [--force] [--keep-branch | --delete-branch] [--base BRANCH]
worktree.py list REPO
```

| Command or flag | What it does |
|---|---|
| `create` | make the worktree on a new branch `run/<run-id>`; `--base` defaults to the profile's `git.target`, else `main` |
| `status` | whether the worktree and the branch exist, commits ahead and behind, merged or not, files not committed |
| `remove` | remove the worktree, and the branch when it is merged into the base |
| `list` | the run worktrees of a repository and the run branches left without one |
| `REPO` | the repository, or any folder inside it |
| `RUN_ID` | `<YYYY-MM-DD-HHMM>-<process>` |
| `--base BRANCH` | the base branch; for `status` and `remove` the one recorded at `create` |
| `--force` | remove even with uncommitted changes |
| `--keep-branch` | never delete the branch |
| `--delete-branch` | delete the branch even when it is not merged |

Exit `1` when refused, with a status (`exists`, `refused`, `dirty`, `not-found` or `error`) and a message.

## The guard

### guard.py

The hook behind every skill's Never rules ([architecture/crosscutting.md](../architecture/crosscutting.md)). Claude
Code runs it from the `hooks:` block of a `SKILL.md`; it is not run by hand.

```text
guard.py pre SKILL [personal]      # on PreToolUse
guard.py post SKILL personal       # on PostToolUse, the data skills only
```

It reads the hook's JSON on stdin and prints a decision as JSON (`ask` or `deny`), or the cleaned tool output for
`post`, or nothing. Exit `1` on a usage error or an error of its own: Claude Code shows it and blocks nothing.

## Reading a repository

| Script | Usage | Flags and defaults |
|---|---|---|
| `ai_inventory.py` | `ai_inventory.py [REPO]` | `REPO` defaults to the current folder. What calls a model, with which settings, and what the model can reach; never opens `.env` files |
| `audit_scan.py` | `audit_scan.py [REPO] [--path PATH] [--max-per-rule N]` | `--path`: a folder or file inside `REPO`, the top-level docs read as well; `--max-per-rule` (default 50): hits kept per rule, the counts keep the total |
| `code_graph.py` | `code_graph.py [REPO] [--depth N] [--layers L] [--tests] [--git] [--months N] [--max-files N]` | `--depth` (default 0, the whole name): keep the first N parts of a module name; `--layers` (default `domain,application,infrastructure,api`): from the innermost out; `--tests`: include test files; `--git`: add change coupling, hot spots and owners; `--months` (default 12); `--max-files` (default 40): ignore commits touching more files |
| `containers.py` | `containers.py [REPO]` | what runs, what it talks to, what deployables share; setting names only, never values |
| `sql_inventory.py` | `sql_inventory.py REPO [--checks]` | `--checks`: add review hits per family |
| `cloud_inventory.py` | `cloud_inventory.py [REPO] [--compare EXPORT] [--checks]`, or `cloud_inventory.py --from-export EXPORT` | `--compare`: drift against a saved export; `--from-export`: read an export instead of code; `--checks`: add review hits per family. Never opens `*.tfvars`, `*.tfstate` or parameter files |
| `incident_timeline.py` | `incident_timeline.py LOG [LOG ...] [--repo REPO] [--window H] [--since ISO] [--until ISO] [--detected ISO] [--mitigated ISO] [--resolved ISO] [--max-signatures N]` | `--repo`: list its commits before the first error; `--window` (default 72): hours before the first error that count as before; `--since`, `--until`: cut the window; `--detected`, `--mitigated`, `--resolved`: the minutes to each phase; `--max-signatures` (default 20) |

Each exits `2` when the repository or an input is not there.

## Data

| Script | Usage | Flags and defaults |
|---|---|---|
| `data_profile.py` | `data_profile.py PATH [PATH ...] [--max-rows N] [--grain TABLE K1,K2]` | `PATH`: `.csv`, `.tsv`, `.jsonl` or `.ndjson` files or folders; `--max-rows` (default 200000): rows profiled per file, all are counted; `--grain`: check that the columns are a key of the table. Prints counts, never a personal value |
| `measure.py` | `measure.py DATA SPEC.json` | `DATA`: a data file or a folder of them; `SPEC.json`: the measures (filters, window, dedupe, value, by) |
| `model_stats.py` | none | the statistics the data-scientist scripts import; nothing to run |

## Prices

### cloud_prices.py

Prices a bill of materials against a provider's list prices, from saved tables or online.

```text
cloud_prices.py BOM.json --prices TABLE.json [--prices OTHER.json]
cloud_prices.py BOM.json --online [--timeout 20] [--max-file-mb 64] [--max-download-seconds 120]
```

| Flag | Default | What it does |
|---|---|---|
| `BOM` | | a bill of materials JSON file, or `-` for stdin |
| `--prices PRICES` | | a saved, dated price table; repeat it for several |
| `--online` | off | ask the provider's public price list (endpoints in `shared/cloud/PROVIDER.json`); the guard asks first |
| `--timeout TIMEOUT` | 20 | seconds per request or read |
| `--max-file-mb MAX_FILE_MB` | 64 | the largest price file to fetch |
| `--max-download-seconds MAX_DOWNLOAD_SECONDS` | 120 | the longest one price file may take |

Exactly one of `--prices` and `--online`. Exit `1` when the bill of materials is invalid.

## Repository tools

| Tool | Usage | Flags and defaults |
|---|---|---|
| `tools/sync_shared.py` | `python3 tools/sync_shared.py [--check]` | copies each shared file into every skill whose `SKILL.md` names it; `--check` writes nothing and exits `1` when a copy is missing or differs |
| `tools/selection_check.py` | `uv run python tools/selection_check.py [--out DIR] [--budget USD] [-j N] [--model MODEL] [--only TEXT] [--runs N] [--all-tools]` | loads every pack and makes one model call per case in `tools/selection_cases.json`: real money. `--out` (default `selection-results` in the current folder): where `selection.json` goes, pass a folder outside the repository; `--budget` (default 25): stop at this many dollars; `-j`, `--concurrency` (default 4); `--model` (default: the `claude` CLI's); `--only`: the cases whose id contains the text; `--runs` (default 1): runs per case; `--all-tools`: offer Claude's ordinary tools as well as Skill. Prints the summary |
| `tools/eval_table.py` | `python3 tools/eval_table.py [--root ROOT] [-o OUTPUT]` | sums the results under `plugins/PACK/evals/results/` into one Markdown page; `--root` (default `.`): the repository root; `-o`: write there instead of stdout |
| `fixtures/build_fixture.py` | `python3 fixtures/build_fixture.py NAME TARGET` | builds the fixture `fixtures/NAME/` with its git history into `TARGET`, an empty or missing folder; stops with a message when the target is not empty or the history does not match `files/` |

[skills.md](skills.md) is regenerated by the script kept at its own end, not by a tool yet
([roadmap.md](../roadmap.md#phase-1-foundations), item 8): from the repository root,
`` awk '/^```$/{f=0} f; /^```python$/{f=1}' docs/reference/skills.md | python3 - ``.
