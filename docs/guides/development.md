# Development

How to work on the repository. The rules an agent follows here are in [CLAUDE.md](../../CLAUDE.md); this guide gives
the commands and the order of work. Tests and evals are in [testing.md](testing.md).

## Set up

You need `uv`, Python 3.11 or newer, and the Claude Code CLI for `claude plugin validate` and the evals. Node runs
the test of the workflow script (`tests/test_run_plan_workflow.py`, skipped without it).

```bash
make install
```

`pyproject.toml` carries only the dev tooling (pytest, ruff, mypy); the skills themselves need nothing installed.

## Checks before a push

```bash
make docs        # regenerate docs/index.html from the documentation
make lint        # ruff format/check, shared-file sync, skills reference and documentation overview checks
make typecheck   # mypy, strict
make test        # pytest
claude plugin validate .
```

`make check` runs the first three, as CI does; `make format` applies formatting and safe lint fixes; `make install`
runs `uv sync --frozen`. Each target is one line in the `Makefile`, so CI, the gate script of the process system and
people run the same commands. The process system runs this repository's gates the same way, through the default
profile: `python3 shared/gates.py run .` runs `make lint`, `make typecheck` and `make test` (`check` only asks whether
each can run, `--only lint,test` picks some).

CI (`.github/workflows/ci.yml`) sets up node, then runs `make install`, `make lint`, `make typecheck` and `make test` on
every push to `main` and every pull request. `claude plugin validate` and the evals stay out of it: they need the Claude CLI and money.

## Changing a shared file

`shared/` is the single source of `render_page.py`, `page-format.md`, `fonts/`, `guard.py`, `chain_status.py`,
`record_check.py`, `run_folder.py`, `report.py` and `report-templates.json`, `process_check.py`, `mission_from_plan.py`, the shared scripts, `shared/cloud/` and `shared/templates/`; the process
templates' single source is `plugins/workflows/processes/`. Edit the file there, then write the copies:

```bash
python3 tools/sync_shared.py
```

Never edit a copy under a skill: the next sync overwrites it and the check fails until it does. Every shared script
says so in its docstring (`Single source: shared/<name>; never edit a copy under a skill (tools/sync_shared.py).`), and
a test holds the line, so a new shared script carries it too. A skill gets a copy when its `SKILL.md` names the file;
the table of names is `SHARED` in `tools/sync_shared.py`. The copies are left out of mypy (`exclude` in
`pyproject.toml`), since `shared/` is checked once: add a new shared script's name there as well.

A change to `render_page.py` or `guard.py` reaches every skill. Check a change to the page by rendering a report and a
chain's `example.json` and looking at them (headless Chrome `--screenshot` does):

```bash
d="$(mktemp -d)" && cp -r tests/data/runs/2026-11-29-1015-architecture-assessment "$d/"
python3 shared/report.py "$d/2026-11-29-1015-architecture-assessment" --html yes            # report.md and report.html
python3 shared/render_page.py plugins/workflows/skills/new-solution/references/example.json -o "$d/page.html"
```

## Changing a template of the repository standard

`shared/templates/` holds one Markdown file per kind of document the standard fixes: `adr`, `item` (an epic or
feature file), `task-ticket`, `postmortem` and `diagram-context`, `diagram-container`, `diagram-flow`. A skill that
names `doc_check.py` gets the checker and every template. The headings of a template are the sections of the
document, in order; a heading may end in attributes in braces: `{sr: Kontekst}` for the Serbian heading,
`{optional}` for a section a document may leave out, `{title}` for the free-text title. `{{...}}` is a placeholder
and `<!-- guide: ... -->` guidance; the check fails while either is left. Change a template, run
`python3 tools/sync_shared.py`, and check that `tests/test_doc_check.py` still fills and passes every skeleton:

```bash
python3 shared/doc_check.py --skeleton adr --lang sr     # the skeleton a skill starts from
python3 shared/doc_check.py FILE --template adr          # the check a skill runs before it is done
```

## Changing the repository profile

The fields of the profile are fixed by [ADR 0018](../adr/0018-the-repository-profile.md), so a new field needs a new
ADR first, as `tracker.types` had [ADR 0025](../adr/0025-tracker-item-types-in-the-profile.md). A table inside a
section merges key by key, any other value is replaced whole. Then `shared/profile-default.toml` (with a comment for the field), `shared/profile-schema.json` and the
table in [setup.md](setup.md#writing-a-profile) change together, and `python3 tools/sync_shared.py` writes the copies.
`tests/test_profile.py` checks the default and the example against the schema with `profile.py`'s own check and with
`jsonschema`, so the two cannot drift apart. A skill takes the loader, the default and the schema by naming
`scripts/profile.py` in its `SKILL.md` (the bare name `profile.py` is also found inside `data_profile.py`).

```bash
python3 shared/profile.py --check shared/profiles/example.toml   # one profile file against the schema
python3 shared/profile.py . --profile default                   # the built-in default as a repository gets it
```

## Changing the tracker writer

`shared/tracker.py` writes to a real tracker, so it is developed against fakes only: `tests/test_tracker.py` puts a
fake `gh` and a fake `az` first on `PATH`, small Python scripts that log each call and answer recorded JSON, and checks
the calls they received. Never run `apply` against a real repository's issues or an Azure DevOps project while the
script changes; `plan` shows the exact calls without making any. The plan it reads is
`shared/work-items-schema.json`: a new field changes the schema, the script's docstring, [reference/data-model.md](../reference/data-model.md)
and the tests in one commit. The script imports `record_check.py`, `doc_check.py` and `profile.py` from beside it, so
its `SHARED` entry in `tools/sync_shared.py` carries them; a test holds that every module it imports is in the entry.

```bash
python3 shared/tracker.py plan work-items.json --repo <repo> --profile-json <profile.json>  # the calls, none made
uv run pytest -q tests/test_tracker.py
```

## Changing the record schema

`shared/record-schema.json` is the contract of the step record, the run's plan and `run.json`
([ADR 0012](../adr/0012-step-records-in-a-run-folder.md)); `shared/record-format.md` is its prose. A section's stats
and blocks are not defined there but referenced from `page-schema.json`, so a new block type still goes into the three
places of the page. A new or changed field changes the schema, `record-format.md`, the example run in
`tests/data/runs/`, `record_check.py` when a cross-check reads it and `run_folder.py` when it writes it, in one commit.
Say whether the change raises the schema version ([ADR 0026](../adr/0026-record-schema-version-and-rollback.md)): it
does when a file of the older version would no longer pass (a field removed, renamed or made required, a value
narrowed). A new version goes at the end of `$defs/schema_version`, the checker keeps reading the older one, and the
example run moves to the new one. Then check and copy:

```bash
python3 shared/record_check.py tests/data/runs/2026-11-29-1015-architecture-assessment/records/02-code-audit.json
python3 tools/sync_shared.py
```

`record_check.py` carries the schema validator of `render_page.py`, extended to references across files, and
`tests/test_record_check.py` checks that both give the same answer on every page: a fix to one goes into the other.

`shared/run_folder.py` keeps the run folder and is the one script that reads `CLAUDE_PAGES_DIR`
([ADR 0019](../adr/0019-run-folder-and-worktree-layout.md)). Try it on a scratch folder, never on your real pages:

```bash
CLAUDE_PAGES_DIR=<scratch-folder> python3 shared/run_folder.py new acme-index architecture-assessment --git <fixture>
python3 shared/run_folder.py approve <scratch-folder>/acme-index/runs/<run-id> --by person   # once a plan is added
python3 shared/run_folder.py status tests/data/runs/2026-11-29-1015-architecture-assessment
python3 shared/chain_status.py --run tests/data/runs/2026-11-29-1015-architecture-assessment
```

`<fixture>` is a fixture built with `python3 fixtures/build_fixture.py acme-index <folder>`; with `--git` the run records
the commit the working copy is at, and without it the report's header says the commit was not recorded.

## Changing the report

`shared/report.py` renders the report of a run from its folder; `shared/report-templates.json` holds the templates:
the base of each family (`bases`, the sections in order), the sections of each level (`levels`), the section template
of each archetype (`chapters`), the archetype of each skill (`skills`), the legend, and every word the report writes
itself as an en/sr pair (`labels`, `nouns`, `renderer`). A level section names the families it fits (`families`), what
covers it (`covered_by`: the records of its `skills`, or any record that holds a field it reads) and the record fields
it reads (`reads`); a `facts.<key>` it reads needs its table in `reads`, and any other field a view in `report.py`. A
new family base or level section is a change to the templates file, reviewed like code
([ADR 0014](../adr/0014-reports-are-rendered-from-records.md)); `tests/test_report.py` checks that every base opens with
the problem and closes with the records, that every archetype starts a base and has a chapter, that `skills` names the
archetype each `SKILL.md` names (the page archetype, or the section template of a skill on
records), so a new skill needs its line there, that every area reads a field the script draws,
and that every word is an en/sr pair with the same placeholders, every label is used and a Serbian report shows none of
the English words. A new sentence in `report.py` is a label in both languages, never a string in the code. The report is drawn by `render_page.py`, so a new kind of block goes into the three places of the page
first. Try it on a copy of the example run, never on the copy in `tests/data/runs/`, and look at the page:

```bash
RUN=<scratch-folder>/acme-index/runs/2026-11-29-1015-architecture-assessment
mkdir -p "$(dirname "$RUN")" && cp -r tests/data/runs/2026-11-29-1015-architecture-assessment "$RUN"
python3 shared/report.py "$RUN"                                 # report.md and, at this level, report.html
python3 shared/report.py "$RUN" --html no --summary <summary-file>
python3 shared/report.py "$RUN" --lang sr                       # the same report in Serbian
python3 shared/render_page.py --index <scratch-folder>          # the index lists the run
```

## Changing a process template

A process is one TOML file in `plugins/workflows/processes/` ([ADR 0022](../adr/0022-one-runner-and-one-report-per-run.md)),
checked by `shared/process_check.py` against `shared/process-schema.json`: every phase of the skeleton (assess, decide,
plan, do, check, report) holds steps or says in `none` why it has none, every step is a skill of the catalogue, a step
reads only earlier steps, a parallel group stands together and never reads itself, `when` names a condition, and a
template that changes code has a do step, a `gates` gate after it and the merge approval. A skill that runs twice
(`cloud-review` in `cloud-fix`) gives its second step an `id`, which reads and gates name. The templates are copied
into the `plan` and `run` skills, so run the sync after a change; a new template is a draft (`status = "draft"`) until
its eval passes three runs out of three ([ADR 0017](../adr/0017-gates-approvals-and-evals.md)). A new template gets its
eval case, `plugins/workflows/evals/<template>-runs-the-plan/`, tagged `process` and the template's name, whose fixture
drafts the plan from the template with `process_check.py plan` and approves it (a test checks every template has one);
the runners decide that a plan changes code from its executor steps, so a new executor joins `EXECUTORS` in
`shared/mission_from_plan.py` and `run-plan.js` (a test holds both lists to the skills).

```bash
python3 shared/process_check.py check                     # every template, against the schema and the catalogue
python3 shared/process_check.py list --input repository --level architecture   # the planner's rule
python3 shared/process_check.py list --input table --level feature              # research: model-build
python3 shared/process_check.py list --input run-records --level task           # a failed load: data-incident
python3 shared/process_check.py list --input period --level architecture        # a month: platform-month
python3 shared/process_check.py list --input brief --level architecture         # a brief across areas: new-solution
python3 shared/process_check.py list --input infra-findings --level task         # cloud findings to fix: cloud-fix
python3 shared/process_check.py list --input work-item --level task             # a task ticket: deliver-feature
python3 shared/process_check.py list --input dependencies --level task           # an upgrade wave: dependency-upgrade
python3 shared/process_check.py plan architecture-assessment "$(mktemp -d)" --run 2026-11-29-1015-architecture-assessment \
  --ask "Assess it." --level-rule "The whole system." --chosen-by name --why "Started by name."
python3 shared/process_check.py plan new-solution SOLUTION_FOLDER --run 2026-11-30-1000-new-solution \
  --ask "The claims brief." --level-rule "A new solution." --chosen-by rule --why "A brief across areas." \
  --record plugins/solutions-architect/skills/solution-brief/references/example-record.json   # its areas decide
python3 tools/sync_shared.py
```

`SOLUTION_FOLDER` is a folder that holds the brief as `brief.md`; without `--record` the plan keeps every specialist.

The run folder takes the person's yes with `run_folder.py approve FOLDER --by person`; try it on a scratch
`CLAUDE_PAGES_DIR` as below. The prompt hook of the pack is `plugins/workflows/hooks/prompt_nudge.py` with
`hooks/hooks.json`; its word lists live in the script and `tests/test_prompt_nudge.py` holds the sample requests. A
change to the lists adds a sample. A new kind of input for the planner goes into the `input` enum of
`shared/process-schema.json`, `INPUTS` in `shared/process_check.py` and step 4 of the `plan` skill together, with a
case in `SELECTION` of `tests/test_process_check.py`, as `table` (research, ADR 0011), `run-records`, `period`, `request`,
`infra-findings` and `dependencies` did.

## Adding or changing a skill

1. Follow "Rules for a skill" in [CLAUDE.md](../../CLAUDE.md): the sections and their order, the length, the
   `description` and `when_to_use` budget, standard-library scripts, the `hooks:` block, the example record.
2. Name the shared files the skill needs in its `SKILL.md`, then run `python3 tools/sync_shared.py`.
3. Add the skill's name to its pack's `plugin.json` description (a test checks every skill is named there). Move the
   shared version of every pack with `python3 tools/bump_version.py patch` (or `minor` for a new skill; a test checks
   the packs agree); [release.md](release.md) says when it moves and how it reaches people.
4. Produce `references/example-record.json` by running the skill on a fixture, check it by hand, and render it as a
   run of one step (`tests/test_report.py` does it for every skill on records). A chain has `references/example.json`,
   a page, instead.
5. Add an eval case under `plugins/PACK/evals/` (a test checks every skill has one).
6. Update the documents the change makes wrong, in the same commit:
   - the pack's page in [product/features/](../product/features/) (what the skill writes, in words), and the
     [feature catalogue](../product/features/README.md) when the pack's skills or status change;
   - [reference/skills.md](../reference/skills.md), regenerated with `python3 tools/skills_reference.py` (`make lint`
     fails while it is stale);
   - [architecture/](../architecture/) and [diagrams/](../diagrams/) when the way the parts fit together changes;
   - [roadmap.md](../roadmap.md) when a planned step is built.

A new pack also needs its entry in `.claude-plugin/marketplace.json`, its `skills` folder in the mypy `files` of
`pyproject.toml` once a skill holds a script of its own (mypy refuses a folder of shared copies only, and a test fails
when a script of its own is left out), a feature page, a row in the feature catalogue and in the roadmap and, when the role is new, a
starter in `roles/`.

## Moving a skill to records

A skill moves from its page to a step record when a process takes it in
([ADR 0010](../adr/0010-processes-compose-skills-skills-write-records.md)); the steps, with the exact wording of the
two ways to run, are in [shared/record-format.md](../../shared/record-format.md#moving-a-skill-to-records), and
`codebase-map` and `arch-c4` are the models of a map (`ai-architecture` and `data-map` of a drawing the report
draws, `cloud-map` of nested boxes with flows and reach, `data-model` of a model with its DDL), `code-audit`,
`dependency-audit`, `test-gap`, `data-review`, `cloud-review` and `ai-review` of a review, `ai-pattern`,
`data-platform`, `arch-style`, `arch-evolve` and `cloud-design` of a decision with its ADR draft, `ai-stack` and
`cloud-design` of a decision priced by its script, and `ds-frame`, `ds-evaluate` and `ds-experiment` of a decision
(research, run alone at the feature level); `pipeline-incident` is the model of an incident (run alone at the task
level) and `data-product` of a map at the feature level. Check the example record the way the skill run alone makes it, on a scratch pages
folder, with the skill's own copies:

```bash
SKILL=plugins/software-architect/skills/arch-c4
export CLAUDE_PAGES_DIR=<scratch-folder>
python3 $SKILL/scripts/run_folder.py new acme-logistics arch-c4 --level architecture   # prints the folder
# copy references/example-record.json to <folder>/records/01-arch-c4.json and set its run to the printed run id
python3 $SKILL/scripts/run_folder.py add <folder> <folder>/records/01-arch-c4.json
# Save the verdict and recommendation in <folder>/summary.md, as the standalone skill does with Write.
python3 $SKILL/scripts/run_folder.py close <folder> --status done
```

At this point the skill hands back the verdict, first action, and record and summary paths. To check the optional
report, run `python3 $SKILL/scripts/report.py <folder> --summary <folder>/summary.md`.
Look at `report.html` (headless Chrome `--screenshot` does): the section's blocks are drawn as the page drew them,
and a `code` block that holds a Markdown file keeps it whole in `report.md`. Every block of the section has a
`title`: the report draws it as the block's heading, and `tests/test_report.py` looks for each one.

## Adding a cloud provider

A provider is `shared/cloud/PROVIDER.md` and `shared/cloud/PROVIDER.json`. Nothing provider-specific goes in a
`SKILL.md` or in the core of a script, and tests check that. Every skill that names `references/cloud/` gets all
provider files on the next sync, so `tools/sync_shared.py` needs no change. The three files show the keys the core
reads: `gcp.json` adds `scope_attrs` (nesting levels a resource states itself), `location_attrs`, a type's fixed
`location`, `identifier_attrs` (names that are never hidden as secrets), an export shape with `id_parts`, and a
price list of the `catalog` kind with `key_env`. Give the provider a fixture and a `tests/test_scripts_cloud_PROVIDER.py`
that runs the inventory on it and the prices on recorded answers, never the network.

## Fixtures

A fixture is a made-up project: `fixtures/NAME/files/` (the state after the last commit; a `.fixture` suffix is
dropped on build), `history.py` (the commits; a commit with a `tag` gets that lightweight tag) and `extras/` (logs and
data, not committed). Build one with its
history into an empty folder:

```bash
python3 fixtures/build_fixture.py acme-orders "$(mktemp -d)/acme-orders"
```

Nothing real goes into a fixture or an example: fictional names, `example.*` addresses, no client data.
