# Kinds of document

Each kind answers its reader's questions in a fixed order. The first sentence is the one that reader needs
in the first thirty seconds. Every command is shown as it runs; every name comes from the facts; what the
code does not show is tagged [guess] or left to a person.

## README: a contributor or a user meets the project

1. What it is and who it is for, in two sentences, from the manifest description and the entry points.
2. Start in five minutes: install, the first command that shows it works, what to expect. From the entry
   points, the CI steps and the Makefile; a command that CI does not run is marked as not verified.
3. Run: every command and subcommand with its flags and their help text, as the code defines them.
4. Configuration: every setting by name, its default, where it is read (environment, file), never a value
   that looks like a secret.
5. Test and check: the commands CI runs, verbatim.
6. Layout: the top-level folders and what each holds, from the code, one line each.
7. Where to go next: the documents that exist, linked.
8. Contributing and licence: from the files that exist; otherwise left to a person.

## Runbook: the on-call engineer at 3 a.m.

1. When to use this runbook: the symptom, the alert or the request, in the words the reader will see.
2. What they need first: access, credentials by name only, the host or the environment, the command to
   confirm they are on the right system.
3. Check: the commands that show the state (a health route, a log path, a status command), each with what a
   good answer looks like.
4. Do: the steps, one command each, in order, with what each one changes and how long it takes. A step that
   changes data says so before the command.
5. Verify: the command and the expected answer that show it worked.
6. Undo: how each step is taken back, in reverse order; a step that cannot be undone is marked.
7. Escalate: who and how, left to a person unless a document names them.
8. Known causes: from the git history and the existing documents, each with its signature in the log.

## API reference: a developer calling the service

1. How to reach it: base URL by name, authentication by scheme, never a token.
2. Every route from the facts: method and path, what it does, the request fields with their types, a
   request and a response taken from the code or its tests, the error responses the code returns.
3. Limits: paging, rate limits, sizes, when the code has them; otherwise left to a person.
4. Versioning and changes: from the documents that exist; otherwise left to a person.

## Onboarding: the first week of a new engineer

1. What the system does and for whom, in three sentences.
2. Setup: the commands, in order, with what each shows when it works; the settings to fill in, by name.
3. The map: the parts and how they connect, from a `codebase-map` or `arch-c4` page when one exists, from
   the entry points and the import graph otherwise; each part with its folder.
4. Common tasks: three to five things a newcomer does in the first month (add a command, change a setting,
   run the tests, read the logs), each with the files involved.
5. Who to ask: left to a person; the document names the roles, not the people.
6. Reading list: the documents that exist, in the order to read them.

## Architecture document: a team or a reviewer deciding something

1. Context: the system in one paragraph, its users and the outside systems it depends on.
2. The design: containers and components from the C4 record or the code, with their technologies and links
   to the generated diagrams.
3. Decisions: the ADRs that exist, one line each, linked; a decision with no ADR is listed as undocumented.
4. Data flow: the two to four requests that matter, hop by hop, from the code.
5. Qualities: the goals with a number where a document gives one; without a number, left to a person.
6. Open questions: what the code and the documents cannot answer.

## Docs set: the whole layout of a repository

Use the profile's `language.docs` for headers, enum values, headings and prose. Start each file from its named
skeleton. The field and enum vocabulary ships beside the generator in `scripts/notebook-schema.json`. Keep
existing ids wherever they still denote the same facts. Drop unsupported optional fields and use empty lists
when a collection has no entries. Allocate new ids as `<prefix>-<kind>-<number>` using the schema's id codes.
Use four digits for ADR numbers and match each component id to its filename. Replace all skeleton placeholders.

| Template and path under `docs/` | What to draft |
|---|---|
| `project` · `README.md` | Name the project, its stable uppercase id prefix and the date the sources cover. Take the prefix from existing ids or propose one in the draft for scope approval. Give the numbered reading order, document status and last check. |
| `vision` · `product/vision.md` | Source the outcome, problems and opportunities, solutions, quality goals, constraints and non-goals from the code and existing documents. Cite the evidence. Leave unmeasured numbers absent. Record questions with a named owner or the responsible role to answer (the project owner when no narrower role is known). |
| `component` · `architecture/components/<id>.md` | One file per component. Join the boxes and outgoing links in the `arch-c4` nested block to `codebase-map`'s entry points, file locations, runtime and deployment evidence. Preserve box ids for cross-references. State what runs where, what it calls and how, the workflow and runbook. |
| `runtime` · `architecture/runtime.md` | Write the flows traced in the C4 and codebase records as ordered steps. Each hop names component ids and what crosses the link. Use `ref` for notebook ids, and cite code paths in the body. |
| `personal-data` · `architecture/personal-data.md` | Trace what the code actually stores. Describe categories, purposes, recipients and known retention and protection. Reference category ids from the components holding them. If none is kept, use `data: []` or `podaci: []` and one sentence saying so. An unverified store belongs in the open questions. |
| `risks` · `architecture/risks.md` | For each disagreement give both sources, what conflicts, the kind and the action to resolve it. Use an empty list when the sources agree. |
| `madr` · `adr/NNNN-title.md`, `dec` · `adr/DEC-n.md` | Preserve recorded decisions and their actual status. Draft a MADR for a sourced decision affecting a boundary, personal data, cost or an interface. A local choice within one component takes a one-sentence DEC. Keep accepted ADRs byte-for-byte, including legacy text. |

For components, inspect the code at the recorded revision, choose a status justified by that evidence, set
`evidence: code` / `dokaz: kod` and use the commit date (`git show -s --format=%cs COMMIT`) for
`checked` / `provereno`. A guess in a record needs a code check before it can be described as verified.
Name an unverified link or deployment in the open questions. When working alone, trace the same facts in code.

Include the rest of the base layout and the short root README linking to the vision and index. The record
holds the complete Markdown of each draft, including its header. Leave the Mermaid outputs to the generator.

1. Fill the **Document fate** table in [repo-layout.md](repo-layout.md#document-fate-at-scope-approval)
   against the repository at the recorded commit. Include Markdown in nested or nonstandard folders and list
   each existing path exactly once.
2. Copy the repository's entire `docs/` into a fresh scratch repository directory as `SCRATCH/docs/`.
   Apply the proposed moves and removals **in that copy**, then overlay the exact draft texts at their
   repository-relative destinations. Keep unrelated files and legacy ADRs in the candidate tree.
3. Run `doc_check.py FILE --template NAME --lang LANG` on each templated draft and
   `docs_page.py check SCRATCH` on the assembled notebook. Fix errors in the drafts and rebuild the copy.
   Record every remaining warning (file, line, code and message) in the step record.
4. Preview `docs_page.py SCRATCH` to identify the index, generated diagrams and any obsolete generated flows.
   Include any proposed deletion in the table and any generated overwrite in the scope decision.
   Send the drafts, table and warnings to scope approval. The source repository stays read-only in this step.

## Kinds with a template

Notebook files and the following document kinds have templates in `templates/`. Start
from its skeleton in the repository's documents language:

    python3 "${CLAUDE_SKILL_DIR}/scripts/doc_check.py" --skeleton NAME --lang en|sr

fill placeholders from the facts, move human unknowns to owned questions, remove the guide comments,
and check the file before it is done:

    python3 "${CLAUDE_SKILL_DIR}/scripts/doc_check.py" FILE --template NAME

Fix each problem and explain outstanding warnings in the record.

| Kind | Template | Reader and first question |
|---|---|---|
| Legacy ADR | `adr` | a reviewer: what did we decide, and why now? Used for requests that follow the legacy format. |
| Epic or feature | `item` | the team: what is missing, for whom, and how do we know it is done? |
| Task ticket | `task-ticket` | the person picking it up: what is wrong, for whom, and which test proves it fixed? |
| Postmortem | `postmortem` | the team after an incident: the `postmortem` skill writes it; here only when it is moved into the layout |

## What every kind leaves to a person

Owners and contacts, policy and its reasons, service levels nobody wrote down, the history of a decision,
anything behind a login. The record names the person or role who can answer each question.
