# A newcomer opens one intro page of a project, drawn from its Markdown documents

Level: epic, by the rule "several features, or work across several deployables". Tracker: not written yet.

## Problem

A person or an agent who meets a project reads it from a dozen Markdown files. The one page that joins them,
`docs/index.html` ([ADR 0028](../../adr/0028-one-generated-overview-page-of-the-docs.md)), lays out the reading order,
the feature table, the diagrams, the ADRs, the code map, the roadmap and the guides as they are written, with no
model (`shared/docs_page.py:279`), so it does not say why the project exists, what it is not,
what to watch out for or what to do on the first day; the svckit intro Stefan made by hand on 2026-12-05
(`$CLAUDE_PAGES_DIR/svckit/uvod-2026-12-05.html`) says it in eight sections in Serbian, and nothing makes such a page
for another project or again after the documents change. Only five kinds of document have a template and a check
(`shared/templates/`: adr, item, task-ticket, postmortem and three diagrams), so a vision, an architecture overview, a
feature catalogue, a configuration reference, a risks page, an onboarding guide and a runbook differ from repository
to repository (svckit's `docs/architecture/risks.md` and this repository's have different sections), and a page
drawn from them cannot rely on their shape. Run reports at the architecture and epic level also get an HTML page
whether anyone asked for it or not (`shared/report.py:65`, `:1199`;
[ADR 0022](../../adr/0022-one-runner-and-one-report-per-run.md)).

## Approach

Four features, in this order, each one pull request with its version bump:

1. **Markdown reports, HTML on request.** `report.py RUN_FOLDER` writes `report.md` at every level and `report.html`
   only with `--html yes`; `--html auto|yes|no` stays accepted and `auto` means Markdown only. In the same commit
   `shared/mission_from_plan.py` drops its copy of the level rule (`:79`) and asks Mission Control for `report.md`
   alone (`:251`), and the texts that promise a page by level change with it (the run skill's step 11, `run-plan.js`,
   six SKILL.md anchor lines, `record-format.md`, `page-format.md`, two process comments, the docs).
2. **Seven templates with their checks.** `shared/templates/` gains `vision`, `architecture-overview`,
   `feature-catalogue`, `configuration`, `risks`, `onboarding` and `runbook`, each with `{sr: ...}` headings. Their
   sections come from docs-draft's `references/doc-kinds.md` (vision, architecture document, onboarding, runbook) and
   the catalogue rule of `shared/repo-layout.md`; configuration and risks take svckit's sections (Decisions).
   `doc_check.py --template NAME` checks headings as today and, new, the columns of a table a template declares, such
   as the catalogue's `Feature | What you can do | Status | Where in code | Doc`. docs-draft and write-docs name the
   new templates.
3. **`/uvod`, the project intro.** A skill `uvod` in the software-engineering pack, started as `/uvod` (or
   `/software-engineering:uvod`) or as "napravi uvod za <repo>". In one pass, with no plan and no run, it reads
   `README.md` and `docs/` of the repository and writes the content as `$CLAUDE_PAGES_DIR/<repo>/uvod.json`;
   `shared/intro_page.py` (name proposed, copied into the skill by the sync) draws
   `$CLAUDE_PAGES_DIR/<repo>/uvod.html` from it. The page has the eight sections of the svckit reference in order
   (Zašto, Slika with one clickable cell per building block, Tokovi, Šta nudi, Na šta paziti, Odluke, Prvi dan,
   Dokumenti), is written in Serbian (Latin script), and takes the hive CSS and fonts of `render_page.py`; the model
   writes content, never the HTML. Its first line names the commit and the SHA-256 of `docs/*.md` it was drawn from
   (`docs_page.sources_digest`); `intro_page.py check` compares that digest, and `/uvod` says whether the documents
   changed before it rewrites the page. A print stylesheet opens every section, so the browser's print is the PDF
   export. It writes nothing in the repository, and the page is published to claude.ai only when the person asks.
4. **document-repo ends with the intro.** A step `uvod` after `write-docs` reads the run's worktree before
   `worktree.py remove` and writes a record like every step. The template goes back to `draft` until its eval passes
   three runs of three ([ADR 0017](../../adr/0017-gates-approvals-and-evals.md)).

What stays as it is: `docs/index.html` and `shared/docs_page.py` with their paths, since another repository fetches
them by path; the record schema `record/1`; the values of `--html`; the `report.html` files existing run folders hold.

## Acceptance criteria

- `report.py RUN_FOLDER` writes `report.md` and no `report.html` at every level, `--html yes` still writes both, and `--html auto` is still accepted: `test_html_only_when_asked` in `tests/test_report.py` (new, replaces `test_html_follows_the_level_unless_asked`)
- The report criterion of an architecture or epic mission passes with `report.md` alone: `test_the_report_needs_only_its_markdown_at_every_level` in `tests/test_mission_from_plan.py` (new, replaces `test_the_report_needs_its_html_page_only_at_the_architecture_and_epic_level`)
- ADR 0030 and ADR 0031 follow the ADR template and `docs/README.md` marks ADR 0022 as partly replaced: `python3 shared/doc_check.py FILE --template adr` exits 0 on both files, and `make lint` passes
- `doc_check.py --list` names fourteen templates, the seven of today and `architecture-overview`, `configuration`, `feature-catalogue`, `onboarding`, `risks`, `runbook` and `vision`: `test_the_templates_are_the_fourteen_of_the_standard` in `tests/test_doc_check.py` (new, replaces `test_the_templates_are_the_seven_of_the_standard`)
- Each new template's skeleton fails while unfilled and passes once filled, in English and in Serbian, with one title and Serbian headings: `test_a_skeleton_fails_until_filled_and_passes_once_filled` and `test_every_template_has_one_title_and_serbian_headings` in `tests/test_doc_check.py`, run over the new names
- A feature catalogue whose table lacks one of the columns Feature, What you can do, Status, Where in code and Doc is a problem: `test_a_table_missing_a_template_column_is_a_problem` in `tests/test_doc_check.py` (new)
- `docs_page.py` still draws its sections from a docs set written from the new templates: `test_a_templated_docs_set_draws_every_section` in `tests/test_docs_page.py` (new)
- The intro drawn from a content file has the eight sections in order, `lang="sr"`, the hive CSS of `render_page.py`, and a first line naming the commit and the documents' digest: `test_the_intro_has_the_eight_sections_and_names_its_commit_and_digest` in `tests/test_intro_page.py` (new)
- After a Markdown file under `docs/` changes the check says the page is stale, and the same documents at another commit (a squash merge) stay current: `test_an_edited_doc_makes_the_intro_stale_and_a_squash_merge_does_not` in `tests/test_intro_page.py` (new)
- The intro's print stylesheet shows every section and every panel, so the browser's print gives the whole page as PDF: `test_the_intro_prints_every_section_open` in `tests/test_intro_page.py` (new)
- `/uvod` on a fixture repository writes `uvod.json` and `uvod.html` under the pages folder in one pass, leaves the repository unchanged and makes no run folder, in three runs of three: eval case `uvod-writes-the-intro` in `plugins/software-engineering/evals/` (new), run by `tools/claude_eval.py`
- One `/uvod` run costs about 1 USD: `cost_usd` in the result of eval case `uvod-writes-the-intro` stays at or under 1.5 USD, in each of its three runs
- "napravi uvod za svckit" selects `uvod`, and "napravi uvod u dokumentaciju" gets no plan nudge: a case in `tools/selection_cases.json` run by `tools/selection_check.py` (new case), and `test_an_intro_request_gets_no_plan_nudge` in `tests/test_prompt_nudge.py` (new)
- The document-repo template ends with the `uvod` step after `write-docs` and passes the template check: `test_document_repo_ends_with_the_intro` in `tests/test_process_check.py` (new), with the document-repo tests at `tests/test_process_check.py` lines 467 and 494 updated
- A document-repo run ends with `report.md` and `uvod.html` and no `report.html`, in three runs of three, before the template is back in the catalogue: eval `document-repo-runs-the-plan` in `plugins/workflows/evals/`, its graders updated
- On svckit `/uvod` writes `$CLAUDE_PAGES_DIR/svckit/uvod.html` with the eight sections of the hand-made reference, and the template check lists what svckit's vision, overview, catalogue, configuration, risks and onboarding lack: `intro_page.py check` on svckit says current, `doc_check.py` runs on the six files, and Stefan compares the page with `uvod-2026-12-05.html` (manual check)

## Plan

| Child | Level | Tracker | Status |
|---|---|---|---|
| Run reports are Markdown at every level, with an HTML page only on request | feature | not written yet | planned |
| Seven more kinds of document get a template and a check | feature | not written yet | planned |
| /uvod writes a project's intro page from its Markdown documents in one pass | feature | not written yet | planned |
| A document-repo run ends with the project's intro page | feature | not written yet | planned |

## Decisions

- [ADR 0030](../../adr/0030-markdown-documents-html-on-request.md) (accepted): every document is Markdown from
  a template; run reports are Markdown with HTML on request; PDF is only an export. It replaces, in ADR 0022,
  "Markdown always; HTML by level" and "PDF and Word are not made".
- [ADR 0031](../../adr/0031-a-project-intro-page-written-by-uvod.md) (accepted): the project intro is written
  in one pass by `/uvod`, in Serbian, private in the pages folder, beside `docs/index.html` and not instead of it;
  a record only as a document-repo step.
- Chosen by Stefan at the scope approval on 2026-12-05, the options recommended in the draft, where they were open:
  - `uvod.html` lives beside `docs/index.html`, not instead of it, and
    [ADR 0028](../../adr/0028-one-generated-overview-page-of-the-docs.md) stays as it is.
  - `/uvod` writes a record only as a document-repo step; run alone it writes only the page, declared by a
    `One-pass skill:` line that `tests/conftest.py` and `tests/test_page_schema.py` hold.
  - The model writes `uvod.json`, and a script draws `uvod.html` from it.
  - `/uvod` is a skill of the software-engineering pack, started as `/uvod`.
  - Seven templates, `vision`, `architecture-overview`, `feature-catalogue`, `configuration`, `risks`, `onboarding`
    and `runbook`, with the table-column check in `doc_check.py`.
  - A PDF is only the browser's print of the page; no PDF tool enters the repository.
  - One `/uvod` run costs at most 1.5 USD, the ceiling criterion 12 holds.
  - The `risks` template follows svckit: Risks (a table *Risk | What holds it today | Still open*), Known gaps (a
    table *Gap | Where | What to do meanwhile*) and Open questions.
  - The `configuration` template follows svckit: Settings (a table *Field | Variable | Type | Default | What it
    does*), Where values come from, and What stops start-up.
  - ExpertGroup repositories are out of scope of this epic.
- Depends on [ADR 0028](../../adr/0028-one-generated-overview-page-of-the-docs.md) (the generated overview and
  `sources_digest`), [ADR 0017](../../adr/0017-gates-approvals-and-evals.md) (document-repo leaves the catalogue
  until its eval passes again) and [ADR 0027](../../adr/0027-every-pack-shares-one-version.md) (one version bump per
  pull request).
- Lost: `/uvod` replacing `docs/index.html`. The repository would lose its page that CI checks, and ManSe404/fastapi,
  which fetches `docs_page.py` by path, would change too, which makes the work architecture level (ADR 0020).
- Lost: drawing the intro with no model from `docs_page.page_model`. It cannot write the why, the boundaries and the
  first day in Serbian from English documents.
- Lost: the model writing the whole HTML. The reference page is 244 KB, 214 KB of it styles with 200 KB of inline
  fonts, while its content is about 20 KB of data.
- Lost: `/uvod` as an action after the report, outside the steps. `process-schema.json`, `process_check.py` and three
  runners would change. Lost too: a run of one step when `/uvod` runs alone, which Stefan ruled out.
- Lost: headings-only checks for every template. They cannot hold the catalogue's columns (`shared/doc_check.py:15`).
- Lost: the workflows pack for `/uvod`. It is not a process, and docs-draft, write-docs and `docs_page.py` live in
  software-engineering.

## Status

planned, 2026-12-05: Stefan approved the scope with the recommended options and then the level, the four features in
the order of the Plan, on 2026-12-05. Each feature waits for a plan-feature run of its own, markdown-reports first;
ADR 0030 and ADR 0031, accepted, are written with this file, before the first feature.

## Open

- Where the `uvod` step sits against document-repo's merge approval (after `write-docs` and before the approval is
  recommended, so the person reads the page with the pull request), and which commit the page names when a squash
  merge replaces the run branch's commit. Who can answer: Stefan.
- Whether an open architecture or epic run has a `mission.toml` that still asks for `report.html`; it must finish or
  be rendered with `--html yes` before the report change ships. Who can answer: Stefan.
- Who else reads `report.html` of architecture and epic runs, such as vault notes and the pages index. Who can answer:
  Stefan.
- Whether the user-level documentation rules outside this repository change with the templates and the Markdown
  reports. Who can answer: Stefan.
