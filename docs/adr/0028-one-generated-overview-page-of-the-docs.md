# 0028. One generated overview page of the docs

Date: 2026-12-01, decided by Stefan.

## Status

Accepted

## Context

The standard documentation layout gives each subject its own Markdown file. A reader needs one place to see how
the project fits together, follow the reading order, inspect the diagrams and open the original documents.
Maintaining that overview by hand would give each change two places to update.

## Decision

A repository that adopts the overview tracks one generated page, `docs/index.html`. This is the declared
exception to the rule that build output stays out of Git. The page is a deterministic rendering of `docs/`.
The script reads the Markdown directly and draws the page with the shared renderer. No model participates.

The single source is `shared/docs_page.py` in claude-role-skills. Use its installed pack copy or fetch the
generator and its dependencies at a pinned revision in another repository's CI. Copies are made by the pack sync
only. Run the generator explicitly to adopt the page. Its first line names the generator's version and the SHA-256
of the Markdown under `docs/` it was drawn from; `--check` compares that digest, not the bytes, so a page drawn by
another version of the generator (an installed pack, a pinned CI copy) stays current while `docs/` is unchanged,
and a new generator version alone rewrites nothing.

## Consequences

The software-engineering Stop hook refreshes the page for changes made through Claude Code. It acts only when a
marked generated page already exists. CI catches drift from other edits. Readers can open the page offline and
follow links back to the Markdown. An unsupported diagram remains readable as Mermaid source.

The personal project templates are next. Whether ExpertGroup repositories adopt this page remains open.
