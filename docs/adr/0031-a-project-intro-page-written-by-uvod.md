# 0031. A project intro page is written in one pass by /uvod, beside the generated docs overview

Date: 2026-12-05, proposed in a plan-epic run from Stefan's request of the same day; Stefan decides.

## Status

Proposed.

## Context

- [0028](0028-one-generated-overview-page-of-the-docs.md) tracks `docs/index.html`, drawn from `docs/` with no model
  (`shared/docs_page.py:279`), refreshed by a Stop hook and checked by CI; the personal FastAPI template
  (ManSe404/fastapi) fetches `shared/docs_page.py` and `shared/render_page.py` by path at a pinned revision. The page
  shows the documents as they are written. It does not say why the project exists, for whom, what it is not, what to
  watch out for or how to start.
- The svckit intro Stefan made by hand on 2026-12-05 says it in eight sections (why, a picture with clickable modules,
  flows, what it offers, what to watch out for, decisions, the first day, the documents), in Serbian and in the hive
  look of `render_page.py`. The file is 244 KB: 214 KB of it is styles, 200 KB of those inline fonts, and its content
  is about 20 KB of data in a script.
- Stefan, 2026-12-05: one command, `/uvod` or "napravi uvod za <repo>", in one pass with no plan and no run (about
  1 USD); the page in Serbian (Latin script), only in the pages folder, private, and published to claude.ai only when
  he asks; document-repo calls it last; running it again refreshes the page; the page names the commit it was built
  from, and the command warns when the documents are newer than the page.
- A plugin skill is started as `/<plugin>:<name>`; the bare `/<name>` also starts it unless another command already
  uses the name (Claude Code documentation on skills).
- The tests sort every skill into record, wrapper, page or executor skills (`tests/conftest.py:20`), and a skill that
  writes records must also make a run of one step when it runs alone (`tests/test_page_schema.py:308`). A planned step
  needs its record before a run can close.
- The default profile merges with squash (`shared/profile-default.toml:15`), so the run branch's commit never reaches
  main, while `docs_page.sources_digest` (`shared/docs_page.py:53`) depends only on the content of `docs/*.md`.

## Decision

- A skill `uvod` in the software-engineering pack reads `README.md` and `docs/` of a repository in one pass and writes
  the content as `$CLAUDE_PAGES_DIR/<repo>/uvod.json`. `shared/intro_page.py`, copied into the skill by the sync,
  draws `$CLAUDE_PAGES_DIR/<repo>/uvod.html` from it in the layout of the svckit reference, with the hive CSS and fonts
  of `render_page.py`. The model writes the content, never the HTML.
- The page is in Serbian (Latin script) whatever the documents' language. It stays in the pages folder, outside the
  repository, and is published to claude.ai only when the person asks.
- Its first line names the commit and the SHA-256 of `docs/*.md` it was drawn from. `intro_page.py check` compares the
  digest, so a squash-merged copy of the same documents stays current, and `/uvod` says whether the documents changed
  before it rewrites the page.
- It lives beside `docs/index.html`, not instead of it. That page stays the repository's deterministic map in the
  repository's language; the intro is the private onboarding page. Both use the same digest and the same look.
- Run alone, `/uvod` makes no run folder and writes no record. As the last step of document-repo it writes a record
  like every step, reading the run's worktree before the worktree is removed. A line `One-pass skill:` in its SKILL.md
  says so, and the tests hold it.
- Lost: replacing `docs/index.html`, because the repository would lose the page CI checks and ManSe404/fastapi would
  change with it. Lost: drawing the intro with no model from the docs page's model, because it cannot write the why,
  the boundaries and the first day in Serbian from English documents. Lost: the model writing the whole HTML, because
  most of the page is styles and fonts that cost tokens and drift. Lost: an action after the report outside the
  steps, because the process format, its check and three runners would change. Lost: a run of one step when `/uvod`
  runs alone, which Stefan ruled out.

## Consequences

- Easier: a newcomer opens one page per project; a run stays cheap because the model writes only the content; a stale
  page is caught by its digest.
- Harder: two pages come from the same documents, one in the repository and one private; the tests hold a new kind of
  skill; document-repo leaves the catalogue until its eval passes three runs of three again
  ([0017](0017-gates-approvals-and-evals.md)).
- Work: the epic in `docs/product/features/project-intro-from-markdown.md`. The check that it holds:
  `tests/test_intro_page.py`, the eval case `uvod-writes-the-intro`, and a document-repo run on svckit that ends with
  `uvod.html`.
