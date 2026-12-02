# Codebase map

What is where in the repository. Every pack and skill, with its scripts, is listed in [skills.md](skills.md); how the
parts work together is in [architecture/building-blocks.md](../architecture/building-blocks.md) and
[architecture/runtime.md](../architecture/runtime.md); every command line is in [cli.md](cli.md).

## Top level

| Path | What it is |
|---|---|
| `README.md` | what the repository is, install, the link to these documents |
| `CLAUDE.md` | rules for agents working in the repository: layout, rules for a skill, checks |
| `.claude-plugin/marketplace.json` | the marketplace: one entry per pack, with its source folder, description and version |
| `plugins/` | the packs, one folder each |
| `shared/` | the single source of the files copied into the skills |
| `tools/` | repository tools for the sync, the selection check, the eval table and the Codex workflow evals |
| `fixtures/` | made-up projects the tests, the example records and the evals run on |
| `roles/` | a CLAUDE.md starter per role |
| `tests/` | pytest |
| `docs/` | these documents; [README.md](../README.md) is the index, [product/features/README.md](../product/features/README.md) the feature catalogue, [adr/](../adr/) the decisions |
| `.github/workflows/ci.yml` | CI on every push to `main` and every pull request |
| `Makefile` | one command per verb: `install`, `docs` (the overview), `lint` (format, rules, sync and generated documentation), `typecheck`, `test`, `check` (all three), `format`; CI calls them |
| `pyproject.toml`, `uv.lock` | the dev tooling only (pytest, ruff, mypy) and its settings; the skills need nothing installed |
| `.gitignore` | Python caches, `.venv/` and `plugins/*/evals/results/` |
| `LICENSE`, `THIRD-PARTY-NOTICES.md` | MIT; the notices for the page design and the fonts |

## A pack: `plugins/PACK/`

| Path | What it is |
|---|---|
| `.claude-plugin/plugin.json` | name, description (must name every skill of the pack), version, author, licence, keywords, and `dependencies` for a pack that builds on others |
| `skills/SKILL/SKILL.md` | the skill: frontmatter, then the job, input, Steps, Output, Reads, Writes, Never |
| `skills/SKILL/scripts/` | the skill's own scripts and its copies of shared scripts (`render_page.py` and `guard.py` in every skill) |
| `skills/SKILL/references/` | `example.json` (a filled page), or `example-record.json` (a filled step record) for a skill on records, `page-format.md`, `page-schema.json` and `page-archetypes.json` (copies; a skill on records also has the record and report files), the rules and tables the steps read, and `cloud/` for the cloud skills |
| `skills/SKILL/assets/fonts/` | copies of the fonts, inlined into every page |
| `evals/CASE/` | one eval case: `case.yaml`, `prompt.md`, `fixture.sh` (builds the fixture), `graders/` |
| `processes/NAME.toml` | `workflows` only: one process template per file (family, level, inputs, the six phases with their steps, a step's `id` when its skill runs twice, gates, approvals, report sections), the single source of the copies in `skills/plan/references/processes/` and `skills/run/references/processes/`; the fourteen templates `architecture-assessment`, `model-build`, `data-incident`, `platform-month`, `ship-change`, `incident-run`, `new-solution`, `plan-feature`, `plan-epic`, `bugfix`, `deliver-feature`, `dependency-upgrade`, `document-repo` and `cloud-fix`, of which those with an executor step change code; each has its eval case, `evals/<template>-runs-the-plan/` (`run-carries-out-the-plan` for the architecture assessment) |
| `workflows/run-plan.js` | `workflows` only: the Claude Code workflow script `/workflows:run-plan`, way 2 of carrying out an approved plan: one agent per step, parallel groups at once, `run_folder.py status` after each group, the gates, a stop at each approval point, `report.py` at the end; it never plans or approves ([guides/running-a-process.md](../guides/running-a-process.md)) |
| `hooks/hooks.json` | `software-engineering` refreshes a generated docs overview on Stop (ADR 0028). In `workflows`, `hooks/prompt_nudge.py` runs the `UserPromptSubmit` hook that nudges a request reading as process work toward `/workflows:plan`, English and Serbian word lists, never blocking (ADR 0024). On Stop, `hooks/handback_check.py` checks publication, the result path and outstanding decisions for the session's run (ADR 0029) |
| `evals/results/` | what `claude plugin eval` writes; ignored by git |

## `shared/`

Edit these here, then run `python3 tools/sync_shared.py`. Never edit a copy under a skill.

| File | What it does |
|---|---|
| `render_page.py` | renders a skill's page JSON into one self-contained HTML file; also `--md`, `--site`, `--index` (every page and every run folder under a folder), `--check`; the report of a run is drawn through it, with its own few words (`WORDS`) and the page's language given by `report.py` |
| `page-format.md` | the page JSON format every skill writes |
| `page-schema.json` | the page JSON as a JSON Schema (Draft 2020-12): every field, unknown fields refused |
| `page-archetypes.json` | the six archetypes and what a page of each must and should hold |
| `report.py` | renders the report of a run from its run folder (ADRs 0014, 0022): checks every record with `record_check.py`, builds one report model by the templates and draws it with `render_page.py` as `report.md` and, at the architecture and epic level or with `--html yes`, `report.html`, in the profile's `language.reports` or `--lang` (English or Serbian); prints the paths, the language and a line for the person's notes. A skill takes it, with the renderer, the record checker and their files, by naming `scripts/report.py` |
| `report-templates.json` | the report templates: the base of each family, the sections of each level with the record fields each reads and the tables of those fields, the section template (chapter) of each archetype and the skill to archetype map, the legend, and every word the report writes as an en/sr pair (`labels`, `nouns`, `renderer`); copied with `report.py` |
| `record-schema.json` | the step record, the run's plan (`$defs/plan`) and `run.json` (`$defs/run`) as a JSON Schema (Draft 2020-12), unknown fields refused; a section's stats and blocks are referenced from `page-schema.json`, a run's profile settings from `profile-schema.json`; every file names its version, `schema` (ADR 0026) |
| `record_check.py` | checks a record, a plan or a `run.json` against `record-schema.json`, plus what the schema cannot say (order of times, what a step reads, file names, the run's branch, a change taken back, parallel groups, the plan's approval), and refuses a schema version it does not read; copied with the record schema, the record format, the page schema, the page format and the profile schema |
| `record-format.md` | the step record, the plan and `run.json` described for skill authors |
| `run_folder.py` | the run folder (ADRs 0012, 0019): `new` makes `$CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/` with `run.json` (with the schema version `record_check.py` writes to, and with `--git` the commit the repository is at), `add` checks a record with `record_check.py` and writes it as `records/NN-<skill>.json`, refusing a duplicate step, and keeps `run.json`'s records, cost totals and status; `cost` writes the tokens the runner measured for a step into its record; `status`, `close`, `list`; the one script that reads `CLAUDE_PAGES_DIR`; copied, by the marker `scripts/run_folder.py`, with the record checker and its schemas |
| `process_check.py` | the process templates (ADRs 0015, 0022): `check` holds each template to `process-schema.json` and the catalogue of skills (every phase of the skeleton, reads of earlier steps only, parallel groups, gates where code changes); `list` gives the templates and the planner's rule of input and level; `plan` drafts a run's plan from a template, under the record schema version, checking its conditions on the repository's files; `check-plan` holds a plan to its template. Copied with `process-schema.json`, the record files and the templates by naming `scripts/process_check.py` |
| `process-schema.json` | a process template as a JSON Schema (Draft 2020-12), unknown fields refused |
| `mission_from_plan.py` | way 3 of carrying out a plan: `write` turns a run's approved plan into a Mission Control mission file (`FOLDER/mission.toml`: the run id, the ask, `run/<run-id>` as the branch of a plan that changes code, a criterion per step, per gate command, per verdict gate and for the report), checked against the rules of Mission Control's parser; `check --step` and `check --verdict` are the criteria the mission runs. A skill takes it, with the record checker and its files, by naming `scripts/mission_from_plan.py` |
| `fonts/` | Bricolage Grotesque and JetBrains Mono (Latin and Latin Extended) and their licence |
| `guard.py` | enforces a skill's Never rules while the skill is working; Claude Code runs it as a hook. With `executor` it lets an executor's changes through only in a run's worktree (the root and the run id's form from `worktree.py` beside it) and refuses the rest, a push, `gh` and leaving the run's branch; a lock or install command that reaches a package index (`uv lock`, `npm install`, `poetry lock`) asks, in the worktree too, unless it carries `--offline` |
| `chain_status.py` | where a chain of skills stands in one pages folder: each step's newest page, date, verdict, findings and open items, or for a skill on records its newest record in the folder's runs; with `--run`, the same from a run folder's step records |
| `ai_inventory.py` | inventories the AI parts of a repository: what calls a model (an SDK or plain HTTP to a model API), with which settings, what the model can reach, and the agents started as programs |
| `audit_scan.py` | finds the places in a repository where a bug review should read first, and the promises its docs make |
| `code_graph.py` | measures the structure of a repository: the module graph, its cycles and layer breaks, and what git says; copied with `js_aliases.py`, which it imports |
| `js_aliases.py` | resolves the path aliases a JavaScript or TypeScript repository declares (tsconfig or jsconfig `paths` and `baseUrl`, package.json `imports`, Vite's `resolve.alias`, SvelteKit's `$lib` and `kit.alias`), each for the files under its folder; imported by `code_graph.py` and by `codebase-map`'s `imports.py`, which names it |
| `containers.py` | finds what runs in a repository, what it talks to, and what deployables share |
| `entry_points.py` | lists the ways into a repository's code: HTTP routes (Python, JavaScript and TypeScript, C#) with the authentication each declares (`declared`, `global`, `anonymous` or `none`), where authentication is set up app-wide, servers that listen, queue consumers and publishers, the input a worker polls (a job table, a watched or drop folder, a scheduled job), published ports and command lines, each with its deployable; `security-audit` and `threat-model` take it, with `containers.py`, by naming `scripts/entry_points.py` |
| `boundary.py` | the boundary a change crosses (ADR 0020): the deployable each path belongs to (a manifest folder or a Compose build context), its contract surfaces (routes, command lines, messages, schemas and migrations), the tests that name it, the paths a task ticket's "What it touches" names, and the four level rules as one text; `feature-spec`, `ticket-split` and `estimate` take it by naming `scripts/boundary.py` |
| `data_profile.py` | profiles sample data files: shape, keys, overlaps between files and personal data |
| `doc_check.py` | checks a document against a template of the repository standard (headings in order, placeholders and guide comments left, the Mermaid conventions) and prints a template as a skeleton in English or Serbian |
| `repo-layout.md` | the repository layout every document has a place in (the base set, where each kind goes, the Mermaid conventions); `docs-draft` drafts into it and `write-docs` writes into it, each with a copy in `references/` |
| `templates/` | the templates of the repository standard: `adr`, `item` (epic or feature), `task-ticket`, `postmortem` and `diagram-context`, `diagram-container`, `diagram-flow`; copied with `doc_check.py` |
| `profile.py` | merges a repository's profile from the built-in default, the named profile its git remote picks in the user's configuration and its own `.claude/process.toml`, and prints it with the layer that set each field; `--check FILE` checks one profile file. A skill takes it by naming `scripts/profile.py` |
| `profile-default.toml` | the built-in default profile, the GitHub flow, with a comment on every field; copied with `profile.py` |
| `profile-schema.json` | the merged profile as a JSON Schema (Draft 2020-12): every field, the enums, unknown keys refused; copied with `profile.py` |
| `gates.py` | runs a repository's gate commands from its profile (`make lint`, `make typecheck`, `make test` by default) without a shell, with a timeout each, after checking that each can run (exit 4 with what is missing); prints each gate with its exit code, duration and output tail, and `tests` in the shape of a record's `work.tests`; `--run FOLDER` counts consecutive failures in the run folder's `gates.json`. A skill takes it, with `profile.py` and its default and schema, by naming `scripts/gates.py` |
| `profiles/example.toml` | an example named profile without names (an Azure DevOps flow, with the Agile item types); documentation only, never copied |
| `tracker.py` | the tracker writer (ADRs 0021, 0025): `plan` prints, parents first, the exact `gh api` or `az boards` calls an approved work-item plan needs and calls nothing; `apply` writes them only when the profile's `tracker.write` is `approved` and `--approved-by` names the person, records each item in `<plan>.state.json` after every call so a rerun makes no duplicates, and writes the links into the item file's `Tracker:` line and Plan table, or with `--links-later` leaves the file to `write-docs`, whose `links` fills them in from the state file and calls nothing; `status` says what is left. Each call is a list with a timeout, never a shell. A skill takes it by naming `scripts/tracker.py`, and gets `record_check.py`, `doc_check.py` with the templates, and `profile.py` with its default and schema, which it imports |
| `work-items-schema.json` | the work-item plan `tracker.py` reads, as a JSON Schema (Draft 2020-12): the item file, the item it describes, and the items with key, level, title, body, parent, labels, level rule and an optional existing id; copied with `tracker.py` |
| `worktree.py` | makes, inspects, lists and removes a run's git worktree, `$CLAUDE_WORKTREES_DIR/<repo>/<run-id>/` on the branch `run/<run-id>`, from the profile's target branch; the only shared script that changes git state, and only that worktree and its branch (`gates.py` writes only `gates.json` in a run folder). A skill takes it by naming `scripts/worktree.py` |
| `incident_timeline.py` | one timeline from log files, the git history and deploy markers, with the counts an incident needs |
| `measure.py` | counts one measure on sample data: filters, a time window, one row per key, then a sum, a count or a ratio |
| `model_stats.py` | the statistics the data-scientist and ai-engineering scripts share; imported, not run |
| `sql_inventory.py` | reads a repository's SQL, dbt models and notebooks into a table-level inventory and lineage |
| `cloud_inventory.py` | reads a repository's cloud infrastructure code into one normalised inventory |
| `cloud_prices.py` | prices a bill of materials against a provider's list prices |
| `cloud/PROVIDER.md`, `cloud/PROVIDER.json` | one pair per cloud provider (`azure`, `aws`, `gcp`): everything provider-specific |

## `tools/`

| File | What it does |
|---|---|
| `sync_shared.py` | copies the shared files into every skill that names them; `--check` exits 1 when a copy is missing or differs |
| `bump_version.py` | moves the one version every pack shares (ADR 0027) in every `plugin.json`, the marketplace and every example record's header together: `patch`, `minor` or a whole version; `--check` exits 1 when the packs disagree |
| `skills_reference.py` | writes `docs/reference/skills.md` from the marketplace, the pack manifests and the `SKILL.md` files; `--check` exits 1 when the file is stale (`make lint` runs it) |
| `selection_check.py` | loads every pack and checks which skill Claude picks for each prompt; real model calls; results go to `$CLAUDE_PAGES_DIR/claude-role-skills/selection/<run>/` unless `--out` says otherwise |
| `selection_cases.json` | the prompts for the selection check, each with the skills that are a right answer |
| `eval_table.py` | sums up the eval results under `plugins/PACK/evals/results/` into one Markdown page |
| `codex_eval.py`, `codex_eval_grade.py` | run workflow cases from one commit and grade files, tool calls and final replies. A temporary home seeded only with Codex credentials and an environment allow-list keep runner settings out of trials and votes. `run.json` records the isolation, and `--out` retains the sessions used to grade child calls ([testing guide](../guides/testing.md#codex-workflow-evals)) |

## `fixtures/`

`build_fixture.py NAME TARGET_DIR` builds a fixture with its git history into an empty folder. A fixture is
`files/` (the state after the last commit; a `.fixture` suffix is dropped on build), `history.py` (the commits; a
commit with a `tag` gets that lightweight tag) and
optional `extras/` (files on disk but not committed, such as logs and data exports). The build is deterministic and
ignores the machine's global git config.

| Fixture | What it is (all fictional) |
|---|---|
| `acme-orders` | an order service with a git history, its last release tagged `v0.4.0`, a real bug, untested modules, old pins and a production log |
| `acme-assist` | an AI support prototype with two client briefs, a corpus in English and Serbian (Latin and Cyrillic, with PDFs and a duplicate) and eight planted design flaws |
| `acme-data` | a data platform with two briefs, sample data and eight planted problems |
| `acme-logistics` | a .NET, TypeScript and Python system with eight structural problems |
| `acme-cloud` | an Azure estate in Terraform and Bicep with eight planted problems and drift |
| `acme-cloud-aws` | an AWS estate in Terraform and CloudFormation with planted problems and drift |
| `acme-cloud-gcp` | a Google Cloud estate in Terraform with eight planted problems, drift against an asset inventory export, and recorded Cloud Billing Catalog answers with made-up prices |
| `acme-solution` | a client brief with the specialist pages written about it and ten planted conflicts between them |
| `acme-sales` | a sales analytics project with planted metric problems, a late day and two systems that disagree |
| `acme-churn` | a churn model with its training and scoring data |
| `acme-llm` | a shop's help assistant with two prompts, an eval of both with two judges and people's labels, thumbs-down answers, a retrieval log over three chunkings and traces in OTLP JSON and a Langfuse-style export, each with planted problems; `make_data.py` builds the data |
| `acme-design` | design documents with eight planted flaws and three decoys |
| `acme-index` | an indexing service with seven planted bugs and four decoys |
| `acme-pipeline` | a food distributor's data platform with planted problems and decoys for every data-engineer skill |

The cloud fixtures hold the only real data in the repository: public Azure and AWS list prices. The Google Cloud
price answers in `acme-cloud-gcp` have the API's shape but made-up ids and prices, and say so: that list needs a key.

## `tests/`

| Files | What they cover |
|---|---|
| `test_skill_files.py` | every SKILL.md, manifest and eval case: sections and frontmatter, links that resolve, the `hooks:` block (`executor` for an executor skill) and that the hook command finds the guard or steps aside, every executor held to "Writing an executor skill", provider-free cloud skills, the shared sync, the single-source line of every shared script, that mypy checks every skill script that is not a shared copy, that `docs/reference/skills.md` is current, the marketplace against the manifests, an eval for every skill and for every process template (a case tagged `process` and its name whose fixture drafts the plan from it), graders that never read the whole trace, no real addresses in examples and fixtures |
| `test_render_page.py` | the renderer: validation and the blocks, the `legend` and `details` blocks, a section's stats and the footer, and its own words and language replaced |
| `test_flow_index_md.py` | the `flowchart` block, the Markdown note (`--md`) and the folder index (`--index`) |
| `test_site_header.py` | a set of pages with one header (`--site`) |
| `test_page_script.py` | the page script in a real browser: click-to-trace, the table filter and the copy button; skipped when no Chrome or Chromium is installed |
| `test_guard.py` | the guard hook, its executor mode among it: changes in a run's worktree pass, the rest, a push, `gh` and leaving the branch are refused, and so are a cloud command line, `terraform plan` or `apply` and a read of state, variable or credential files; a lock tool that reaches the package index asks |
| `test_profile.py` | the repository profile: the layers, the remote in https and ssh form, `extends` chains, the unknown remote, unknown keys, bad values, `sources`, the item types merged key by key, and the schema against `jsonschema` |
| `test_tracker.py` | the tracker writer against fake `gh` and `az` put first on `PATH` (small Python scripts that log each call and answer recorded JSON; nothing reaches the network): `plan` calls nothing, `apply` on GitHub (labels, issues, sub-issues) and on Azure DevOps (the profile's types, tags, parent links), a rerun and a broken run continue without duplicates, a locked profile and a bad task body are refused, the links reach the item file, `status`, and that the sync ships what the script imports |
| `test_record_check.py` | the record schema and `record_check.py`: the examples pass, every refusal agrees with the `jsonschema` package, the validator agrees with `render_page.py` on every page, the cross-checks (a change taken back, and the pull request an executor leaves for the runner, among them), the schema version, the kind detection and the command in a skill's layout |
| `test_report.py` | `report.py`: the example run in template order, HTML by level, a run of one skill, each situational section only with its data (a change taken back opening Problem), an executor's pull request that waits for the merge approval, each family's base, the sections of the epic, feature and task level in the families they fit and from the fields they read, the report in Serbian with none of the English words and the language from the profile, exit 1 on an invalid record (a cross-reference too), the same records giving the same bytes, the summary, the templates against the skills, every word an en/sr pair and every label used, the plural forms, the index listing a run, and the copy a skill gets |
| `test_process_check.py` | `process_check.py`: the fourteen templates pass (cloud-fix with `cloud-review` twice, each in its phase; dependency-upgrade's audit, scope, executor and merge; `document-repo`, `plan-feature` and `plan-epic` ending in `write-docs` and the merge, the model build's research steps, the data incident's gate and scope approval, the platform month's level, the gates and approvals of ship-change, incident-run, bugfix and deliver-feature, the executor step of the last three, the release after the merge, the new solution's specialists by area and its scope approval, the plan-feature and plan-epic steps and level approvals, and their input kinds too), a condition marked `absent` and an approval kept only with its conditional step, the specialists a brief's framing decides with `plan --record`, the planner's rule for each kind of task and its choice on English and Serbian examples, a draft started by name and three in the catalogue, every refusal of `check`, the rule of `list`, the plan drafted on repositories with and without data, cloud, AI code and a failing test report, `check-plan`, and the copies in the skills and in a project |
| `test_handback_check.py` | the installed Stop command, session and run selection, final reply text, missing hand-back lines, missing files and the one-correction limit |
| `test_prompt_nudge.py` | the `workflows` prompt hook: Serbian, Cyrillic and English requests that get the nudge (a branch ready to merge and an alert among them), small edits and commands that get nothing, bad input that exits 0, and the command in `hooks.json` |
| `test_run_folder.py` | `run_folder.py`: a run from `new` to `close`, the commit `new --git` records, `approve` and the plan that replaces one still waiting, the id's suffix on a clash, every refusal of `add`, `status` and `list`, `run.json` valid after each change, `cost`, `published` (the pull request's address in an executor's record, shown by the report, and its refusals), the copy a skill gets and that no sync marker sits inside another script's name |
| `test_mission_from_plan.py` | `mission_from_plan.py`: the example run as a mission, a plan that changes code (an executor step; its branch and the profile's gates, one criterion per command), an approval without an executor that makes no branch, the executor list held to the skills (its and `run-plan.js`'s), the approvals of `bugfix` and `data-incident` drafted from the real templates as criteria only the person's yes passes, the default gates, the report's HTML by level, the refusals (an unapproved plan, an existing file, a protect path outside the repository), an ask that stays valid TOML, the rules of Mission Control's parser, both checks, the criteria run with bash from an export folder as Mission Control runs them, and the `run` skill's copy |
| `test_run_plan_workflow.py`, `workflow_harness.mjs` | the workflow script `run-plan.js`, run offline by a node harness that answers every agent from a scenario: the agents it starts and their order, the parallel group, recorded steps not run again, the stops (an unapproved plan, a closed or blocked run, an approval point, a blocked step, a step with no record), a step that needs a record, the gates on read-only and code-changing plans, a merge approval without an executor that makes no worktree, the review after an executor told to read the run's branch, the push and the pull request after the merge yes with the address recorded (before a later step, and not again once recorded), the level approval and the tracker writer after its yes, the input, and that it never plans or approves; skipped without node |
| `data/runs/` | an example run folder (`run.json`, `records/00-plan.json`, `records/02-code-audit.json`), fictional, that the record, run-folder, chain-status and report tests read |
| `test_scripts*.py` | the skills' scripts, grouped by pack or theme; `test_scripts_security.py` holds `entry_points.py`, `security_scan.py` and `threat_surface.py` to the fixtures and to a planted repository in three languages, and checks that no secret value is printed; `test_scripts_planning.py` holds `boundary.py`, `spec_check.py`, `split_check.py` (and that `tracker.py plan` accepts its plan; its epic mode, features in one deployable each with their item file and no tasks), `estimate_facts.py` (merges, pull requests and rebased commits as durations) and `release_facts.py` (bumps, changelog formats, rollback facts) to `acme-orders`, to small repositories made in the test, and to their example records; `test_scripts_iac.py` holds `iac_validate.py` of `iac-change` to fake `terraform`, `bicep` and `cfn-lint` programs that log every call (offline only, no credentials in their environment, no plan or apply, `.terraform` outside the worktree, failures counted in `gates.json`) and to `acme-cloud`, where the example record's change closes the same four review hits |
| `test_fixture*.py` | each fixture builds as described and holds its planted problems |
| `test_scripts_docs_deps.py` | the executors' own scripts: `doc_links.py` of `write-docs` (links, anchors, a moved document, a path of one machine) and `upgrade_facts.py` of `upgrade-deps` (the lock tool, the declared and locked versions that moved) |
| `test_scripts_cloud_gcp.py` | the cloud scripts on Google Cloud: the inventory on `acme-cloud-gcp` (nesting, global types, exposure, reach through the load balancer, the planted hits, drift, the asset export) and small Terraform cases; `cloud_prices.py` against recorded catalog answers (pages, the key in a header and never in the output, no key means no price and no call, a refused key, a list too long, the dated table it returns) |
| `test_selection_check.py` | the selection check: its cases name real skills and the judging is right; it calls no model |
| `conftest.py` | helpers that load and run the scripts, the lists of skills on records, with a section template and executors, and session fixtures that build the acme fixtures |

## `roles/`

One CLAUDE.md starter per role (`software-engineer`, `ai-architect`, `data-architect`, `data-engineer`,
`software-architect`, `cloud-architect`, `solutions-architect`, `data-analyst`, `data-scientist`, `ai-engineering`): how
Claude works with that role's skills, to copy into a project and adapt.
