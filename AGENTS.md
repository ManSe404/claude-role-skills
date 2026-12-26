# claude-role-skills

A process system built on Claude Code skills by role: a planner composes a process (one family at one level) from
the skills, each skill writes a step record, and the process ends in one report (built, with
all fourteen templates in the catalogue, and what is still open in `docs/roadmap.md`). Every pack shares one
version, moved by `python3 tools/bump_version.py`. The skills come from one marketplace with one plugin per role: `software-engineering`,
`ai-architect`, `data-architect`, `data-engineer`, `software-architect`, `cloud-architect`, `solutions-architect` (on top of the
four specialist packs), `data-analyst`, `data-scientist`, `ai-engineering` and `workflows` (the planner, the runner, the
process templates and `take-over`, over all the others).
`docs/README.md` is the index of the documentation; what comes next is `docs/roadmap.md`, one line per item, and each
planned epic or feature has its own file in `docs/product/features/`. The repository keeps no decision records of
its own (`docs/adr/README.md`): a rule goes into this file, a fact about how the system works into `docs/reference/`
or `docs/architecture/`, and the reasoning stays out of the repository. The plans
written before each pack was built are no longer in the repository; they are readable at commit `b1f3804`
(https://github.com/ManSe404/claude-role-skills/tree/b1f3804/docs/roadmap).

## Layout

- `plugins/<role>/skills/<skill>/` holds `SKILL.md`, `scripts/` and `references/`. A skill must
  work on its own, because an installed plugin has nothing outside its own folder.
- `shared/` is the single source of `render_page.py`, `page-format.md`, `page-schema.json`, `page-archetypes.json`, `fonts/`,
  `ai_inventory.py`, `data_profile.py`, `sql_inventory.py`, `measure.py`, `model_stats.py`, `guard.py`, `code_graph.py` (copied
  with `js_aliases.py`, the JavaScript path aliases it and `codebase-map`'s `imports.py` follow), `containers.py`,
  `boundary.py` (the boundary a change crosses and the level rules; marked by `scripts/boundary.py`),
  `audit_scan.py`, `repo-layout.md` (the repository layout docs-draft drafts into and write-docs writes into), `entry_points.py` (the routes with their authentication, listeners, queues, the tables, folders and schedules a worker polls, ports and command lines;
marked by `scripts/entry_points.py` and copied with `containers.py`, which it imports), `incident_timeline.py`,
`doc_check.py`, `docs_page.py` (the tracked project notebook, `docs/reference/notebook.md`; its sibling notebook modules read bilingual headers, check references and draw the component graph with `render_page.py`),
  `cloud_inventory.py` and `cloud_prices.py`, of `profile.py` with `profile-default.toml` and `profile-schema.json`
  (the repository profile, marked by `scripts/profile.py` because `data_profile.py` holds its name; the example is
  `shared/profiles/example.toml`), of `gates.py` (the gate script, marked by `scripts/gates.py`; it takes the
  profile's gate commands, so the profile files travel with it), of `record_check.py` with `record-schema.json` and
  `record-format.md` (the step record, the plan and `run.json`), of `run_folder.py` (the run folder: new, add, cost,
  published, approve, status, reply, close, list; marked by `scripts/run_folder.py` and copied with the record checker and its schemas), of `worktree.py`
  (a run's git worktree, marked by `scripts/worktree.py`; the one shared script that changes git state, and only its
  own worktree and branch), of `tracker.py` with `work-items-schema.json` (the tracker writer, marked by
  `scripts/tracker.py`: it writes an approved work-item plan through `gh` or `az` only when the profile allows it, and
  takes `record_check.py`, `doc_check.py` with the templates and `profile.py` with it, because it imports them), of
  `report.py` with `report-templates.json` (the report of a run, drawn through `render_page.py` from the records
  `record_check.py` passed; marked by `scripts/report.py` and copied with both and their files), of `process_check.py`
  with `process-schema.json` (the process templates: check, list, draft a run's plan, check a plan; marked by
  `scripts/process_check.py`, and copied with the record files and the templates, whose single source is
  `plugins/workflows/processes/`), of `mission_from_plan.py` (a run's approved plan as a Mission Control mission,
  and the checks its criteria run; marked by `scripts/mission_from_plan.py` and copied with the record files), and of
  `shared/cloud/`, one file per cloud provider, and `shared/templates/`, the templates
  of the repository standard (notebook sources, legacy ADR, epic or feature file, task ticket, postmortem, diagrams).
  `doc_check.py` checks their headings and `docs_page.py check` validates the assembled notebook. Edit templates
  there, then run `python3 tools/sync_shared.py`; a skill gets a copy when its SKILL.md names the file.
  Never edit the copies under a skill. A cloud provider is `shared/cloud/<provider>.md` and `.json`:
  nothing provider-specific goes in a SKILL.md or in the core of a script.
- The page design is a hive (honey on dark amber, hexagons) and dark only; it lives in the CSS of `render_page.py` and in
  `_hex_plate`. Check a change by rendering an `example.json` and looking at it (headless Chrome `--screenshot` does).
  `render_page.py` also writes a folder index of pages and runs (`--index`) and a Markdown note of a page (`--md`).
- `shared/render_page.py` stays one file of about 5,000 lines on purpose (about 950 of them the page's CSS and
  JavaScript as text): every skill that draws carries its own copy, and repositories outside this one fetch the
  renderer as that one file at a pinned commit to build their notebook, so its path and its being one file are a
  contract. A split multiplies the sixty copies by the number of modules and breaks those fetches; it is a decision
  for the owner ([risks](docs/architecture/risks.md#technical-debt)), never a side effect of another change.
- `fixtures/<name>/` is a made-up project: `files/` (state after the last commit, `.fixture`
  suffix dropped on build), `history.py` (the commits) and `extras/` (logs and data, not committed).
- A change updates the documents it makes wrong in the same commit: the pack's page in `docs/product/features/` and
  the catalogue there (`README.md`),
  `docs/architecture/` and `docs/diagrams/`, and `docs/reference/skills.md`, which is generated: regenerate it
  with `python3 tools/skills_reference.py` after a skill or a manifest changes (`make lint` fails while it is stale).
- `plugins/workflows/workflows/run-plan.js` is a Claude Code workflow script (`/workflows:run-plan`), plain JavaScript
  with no file access: agents do the reading. `tests/workflow_harness.mjs` runs it offline with node.
- `plugins/<role>/evals/` holds the eval cases for `claude plugin eval`.
  In that sandbox shell commands cannot write files, so `page-made` checks the page's JSON, not its HTML, and
  `record-made` the record a skill on records wrote with the Write tool (its run folder's scripts cannot run). A grader
  never reads `target: trace`: the trace holds the text of SKILL.md, so a pattern found there proves nothing. Use
  `tool_used` on `Bash` with `input_match`. An `llm` grader sees only the final reply and not the code or the page.

## Rules for a skill

- `SKILL.md` sections in this order: the job, input, Steps, Output, Reads, Writes, Never. Under 120 lines.
- Claude picks a skill from its `description` and `when_to_use` alone; the body loads after. `description` says
  in one sentence what the skill does and names its subject (a repository, an AI solution, a data platform, a
  system's structure, cloud infrastructure). `when_to_use` starts with "Use when" or "Use before" and says in one or two
  sentences when, and where a neighbouring request goes. Together under 400 characters: with many skills installed
  the listing is over its budget and Claude Code cuts descriptions. A new skill adds its prompts, and those of its
  neighbours, to `tools/selection_cases.json`.
- Scripts: Python 3.11+, standard library only, read-only, JSON on stdout (`run_folder.py reply` prints Markdown), referenced as
  `${CLAUDE_SKILL_DIR}/scripts/<name>.py`. Every outbound call has a timeout and is opt-in.
- Scripts count, Claude reads and tags: every number in a record comes from a script, Claude reads what a script
  points at before it claims anything, and every claim it did not count is tagged `[high]`, `[med]` or `[guess]`. A
  script that scans for problems gives places to read, not findings.
- A deciding skill starts at the bottom of its ladder of options and climbs only for a requirement it can name; its
  rule script rules options out and never chooses. Every architect fixture holds a brief whose right answer is the
  boring one.
- Every SKILL.md frontmatter has the `hooks:` block that runs `scripts/guard.py` (a copy of `shared/guard.py`), with
  `personal` for the skills that ship `data_profile.py` and `executor` for the executor skills.
  `tests/test_skill_files.py` holds its exact form. The command looks for the guard in the plugin, the project and
  `~/.claude`, and exits 0 when it is missing: a script python cannot open exits 2, and exit 2 blocks the call.
  `${CLAUDE_SKILL_DIR}` does not expand in hook commands. Claude Code runs a skill's hooks only in the main
  conversation, so the workflows pack's `hooks/hooks.json` guards a process step's subagent with `guard.py step`;
  a new skill or a changed guard mode goes into the tables in `shared/guard.py` (`tests/test_guard.py` holds them).
- A page declares its `archetype`; SKILL.md names it and runs `render_page.py PAGE.json --check` before
  the page is done. This holds until a process takes the skill in: then the skill writes a step record instead and
  the report is rendered from the records as `report.md`.
  Offer the HTML page and render it only on request with `report.py RUN_FOLDER --html yes`. The planner (`plan`) and the runner (`run`)
  write records and no page; a skill whose `SKILL.md` names `record_check.py` is held to that by the tests. A wrapper
  skill (a line `Wrapper skill:` after the job, as `take-over`) starts another skill and writes neither a page nor a
  record. A new block type or field goes into `render_page.py`, `page-format.md` and `page-schema.json`.
- Moving a skill to records follows "Moving a skill to records" in `shared/record-format.md`, as the ten
  steps of the architecture assessment did: the Output section becomes the section template (`` Section template: `<archetype>` `` and what
  `section` holds), the last steps give the two ways to run in the words given there (in a process: add the record
  to the runner's run folder with `run_folder.py add`; alone: `run_folder.py new`, add, save `summary.md`, close and
  hand back the paths, running `report.py` only on request), the SKILL.md names `record_check.py`, `scripts/run_folder.py` and `scripts/report.py` so the sync
  copies them, `references/example-record.json` replaces `example.json`, the eval's `page-made` becomes
  `record-made`, and the shared version moves (`python3 tools/bump_version.py patch`). A document the repository keeps goes into the record whole, as
  a `code` block, and into the repository only after the person's yes.
- A skill that changes code is an executor and follows "Writing an executor skill" in
  `shared/record-format.md`, as `fix` and `iac-change` do: the line `Executor skill: ...` after the job, the hook in
  executor mode (changes pass only in the run's worktree; a push, `gh`, leaving the branch, a cloud account and its
  credentials are refused), the worktree from
  `worktree.py`, `gates.py` before and after the change, `blocked` after three failures in a row with the change taken
  back (`work.rolled_back`), `work` with branch, commit, files and tests, the pull request's description as its
  section, and the push and the pull request in `work.publish`, which the runner runs after the person's merge
  approval: an executor never pushes, opens a pull request or merges.
- A page is JSON rendered by `render_page.py`; `references/example.json` is the filled example (a skill on records
  has `references/example-record.json`), produced by running the skill on the fixture and then checked by hand. A text-only skill renders the note
  (`--md`) first and the page beside it; `shared/page-format.md` lists those skills.
- Nothing real in fixtures and examples: fictional names, `example.*` addresses, no client data.

## Checks

`make lint` (ruff format check, ruff check, the shared-file sync, the skills reference and the project notebook checks, which `make docs-check` runs alone), `make typecheck` (mypy), `make test` (pytest), or
`make check` for all three, then `claude plugin validate .`. CI runs the make targets. Evals cost money: run
them only when asked, and keep their results out of the repository.
