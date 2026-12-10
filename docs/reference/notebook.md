# The project notebook: files and fields

The files a repository keeps for its notebook, the fields of their
YAML headers, and what `docs_page.py check` asks of them. Field names are English in personal repositories and
Serbian in ExpertGroup repositories. One repository uses one set: a mix is an error. The page is written in the
language of the set. `shared/notebook-schema.json` is the single source of both sets; this page explains it.

An id is the project's prefix, its kind and a number: `SVK-OUT-1`. A decision's id is `<prefix>-<REPO>-ADR-nnnn` or,
inside one repository, `<prefix>-ADR-nnnn`; a small decision is `<prefix>-DEC-n`. A point inside a decision is
written with its parent: `SVK-ADR-0004/D1`.

| Kind | Code | Lives in |
|---|---|---|
| outcome | `OUT` | `product/vision.md` |
| problem or opportunity | `PR` | `product/vision.md` |
| quality goal | `QG` | `product/vision.md` |
| constraint | `CON` | `product/vision.md` |
| open question | `OQ` | `product/vision.md` |
| personal-data category | `PD` | `architecture/personal-data.md` |
| decision | `ADR`, `DEC` | `adr/` |
| component | its file name | `architecture/components/<id>.md` |

## Who writes the notebook

In `document-repo`, `codebase-map` supplies entry points, execution environments and traced requests.
`arch-c4` supplies component boxes, outgoing links and flows. `docs-draft` uses both records and the repository
to fill the `project`, `vision`, `component`, `runtime`, `personal-data`, `risks`, `madr` and `dec` skeletons
in the profile's `language.docs`. Code evidence carries the commit date. Unknown targets and policy become
open questions with an owner. Accepted ADRs keep their original text.

The drafter checks headings with `doc_check.py` and runs `docs_page.py check` against a scratch copy containing
the existing docs and the proposed changes. Scope approval covers the drafts, warnings, generated files and
a table of every existing Markdown file with its fate, destination and reason. Building-block and service
descriptions merge into component files. After approval, `write-docs` applies the accepted rows, fixes links
and builds the index and Mermaid from the headers. It runs the notebook and link checks before committing.
[Document fate at scope approval](../../shared/repo-layout.md#document-fate-at-scope-approval)

## The files

| File | Header fields, English / Serbian | Sections below the header |
|---|---|---|
| `docs/README.md` | `project`/`projekat`, `prefix`/`prefiks`, `valid_as_of`/`vazi`, `version`/`verzija`, `owner`/`vlasnik`, `sources`/`izvori`, `not_checked`/`nije_provereno` | the reading order (a numbered table) |
| `docs/product/vision.md` | `version`, `date`, `outcome`, `problems`, `quality_goals`, `constraints`, `non_goals`, `open_questions`, `solutions` / `verzija`, `datum`, `ishod`, `problemi`, `ciljevi_kvaliteta`, `ogranicenja`, `ne_ciljevi`, `otvorena_pitanja`, `resenja` | Context / Kontekst, Stakeholders / Zainteresovane strane |
| `docs/architecture/components/<id>.md` | `id`, `name`/`naziv`, `description`/`opis`, `kind`/`vrsta`, `zone`/`zona`, `status`/`stanje`, `evidence`/`dokaz`, `checked`/`provereno`, `repo`, `goals`/`ciljevi`, `decisions`/`odluke`, `links`/`veze`, `personal_data`/`licni_podaci`, `open`/`otvoreno` | What it does / Šta radi, Where it runs / Gde radi, Workflow / Tok rada, Code / Kod, Runbook / Operativno uputstvo |
| `docs/architecture/runtime.md` | `flows`/`tokovi` | a note |
| `docs/architecture/personal-data.md` | `data`/`podaci` (an empty list when none is kept) | a note; one line saying none is kept |
| `docs/architecture/risks.md` | `disagreements`/`neslaganja` | the risks |
| `docs/adr/NNNN-<title>.md` | `id`, `title`/`naslov`, `status`, `date`, `due`/`rok`, `level`/`nivo`, `repo`, `drivers`/`drajveri`, `components`/`komponente`, `implements`/`realizuje`, `supersedes`/`zamenjuje`, `decision_makers`/`decision-makers`, `consulted`, `informed`, `impact`/`uticaj`, `options`/`opcije` | MADR: Context and problem, Decision outcome, Consequences, Y-statement |
| `docs/adr/DEC-n.md` | `id`, `title`/`naslov`, `status`, `date`, `components`/`komponente` | one sentence |
| `docs/diagrams/layout.md` (optional) | `zones`/`zone`, `nodes`/`cvorovi`, `links`/`veze` | a note |

## Nested fields

| Field | Its fields, English / Serbian | Values |
|---|---|---|
| `outcome`/`ishod` | `id`, `text`/`tekst`, `metric`/`metrika`, `baseline`/`polazno`, `today`/`danas`, `target`/`cilj`, `unit`/`jedinica`, `due`/`rok` | optional; a project without a measured outcome gets a warning |
| `problems`/`problemi` | `id`, `kind`/`vrsta`, `text`/`tekst`, `evidence`/`dokaz` | kind: `problem`, `opportunity` / `problem`, `prilika` |
| `quality_goals`/`ciljevi_kvaliteta` | `id`, `name`/`naziv`, `target`/`cilj`, `scenario`, `today`/`danas`, `status`/`stanje` | `met`, `violated`, `not measured` / `ispunjeno`, `krši`, `nije mereno` |
| `constraints`/`ogranicenja` | `id`, `text`/`tekst` | |
| `open_questions`/`otvorena_pitanja` | `id`, `text`/`tekst`, `owner`/`ko`, `due`/`rok` | |
| `solutions`/`resenja` | `problem`, `name`/`naziv`, `status`/`stanje`, `assumption`/`pretpostavka`, `components`/`komponente`, `decisions`/`odluke` | `confirmed`, `testing`, `planned` / `potvrđeno`, `u testu`, `planirano` |
| component `status`/`stanje` | | `ok`, `partial`, `down`, `risk`, `unchecked` / `radi`, `delimično`, `ne radi`, `rizik`, `nije provereno` |
| component `evidence`/`dokaz` | | `document`, `code`, `live` / `dokument`, `kod`, `uživo` |
| component `kind`/`vrsta` | | `user`, `service`, `store`, `queue`, `system`, `ops` / `korisnik`, `servis`, `skladište`, `red`, `spoljni sistem`, `operacije` |
| `links`/`veze` | `to`/`ka`, `what`/`sta`, `status`/`stanje` | the component's status words |
| `personal_data`/`licni_podaci` | `data`/`podatak`, `retention`/`rok`, `status`/`stanje` | `within`, `violates`, `check` / `u roku`, `krši`, `proveriti` |
| `flows`/`tokovi` | `name`/`naziv`, `total`/`zbir`, `steps`/`koraci` | |
| `steps`/`koraci` | `text`/`tekst`, `ref`, `status`/`stanje`, `components`/`komponente` | `ok`, `risk`, `proposal` / `radi`, `rizik`, `predlog` |
| `data`/`podaci` | `id`, `name`/`naziv`, `category`/`kategorija`, `purpose`/`svrha`, `subjects`/`lica`, `recipients`/`primaoci`, `retention_target`/`rok_cilj`, `protection`/`zastita`, `source`/`izvor` | the fields of GDPR art. 30(1) |
| `disagreements`/`neslaganja` | `what`/`sta`, `a`, `b`, `kind`/`vrsta`, `action`/`akcija` | `changes a decision`, `lags the code`, `lags a decision` / `menja odluku`, `kasni za kodom`, `kasni za odlukom` |
| decision `status` | | `draft`, `proposed`, `accepted`, `superseded`, `rejected` / `nacrt`, `predložen`, `prihvaćen`, `zamenjen`, `odbačen` |
| decision `level`/`nivo` | | `program`, `system`, `component` / `program`, `sistem`, `komponenta` |
| `impact`/`uticaj` | `removes`/`uklanja` (`from`/`od`, `to`/`ka`), `adds`/`dodaje` (`from`/`od`, `to`/`ka`, `what`/`sta`), `new_components`/`nove_komponente` | drawn before and after |
| `options`/`opcije` | `name`/`naziv`, `scores`/`ocene` (driver id: `[y\|p\|n, why]`), `verdict`/`ocena` | |

## What the check reports

Errors fail the build: a header that is not YAML, a field the set does not know, a mix of the two sets, a missing
required field, a duplicate id, an id without the project's prefix, a reference to an id or a component that does
not exist, and a value outside its list.

Warnings appear on the page under the check button: a quality goal that is violated or not measured, personal data
kept longer than its target or not checked, an open question or an open decision past its due date, a component
checked more than 90 days before the page's date, and every disagreement.

The check finds some disagreements itself: a decision names a component that does not exist, a component says it
works while its only decision is still proposed, and a component or decision still names a superseded decision.
The rest are listed by hand under `disagreements` in `risks.md`.

## Writing a header

A header begins on the first line with `---` and ends with another `---` on its own line. Use space-indented
mappings and sequences, including a mapping inside a list item, or flow collections in brackets and braces.
Collections can contain other collections. Use a plain string, a single-quoted string (double an embedded
apostrophe), a double-quoted string with JSON escapes, a decimal integer, `true`, `false`, or `null` (`~` and
an empty mapping value also mean null). Comments begin with a separated `#` outside strings. Quotes preserve
punctuation. A scalar occupies one physical line. Dates used in comparisons are ISO calendar dates, YYYY-MM-DD.
The comparison date is `valid_as_of`, including for the 90-day check.

The reader refuses duplicate and non-string keys, merge keys, tags, anchors, aliases, directives, tabs,
block and multiline scalars, non-decimal and floating-point numbers, malformed quoting, indentation and
trailing tokens. Quote a decimal measurement that needs a fractional part. Keys with spaces need quotes.
The maximum nesting depth is 64. Field names and enumerated values both determine the language.

### Required fields

A notebook with structured headers needs the project header and the personal-data register. An empty register
uses `data: []` or `podaci: []`. A component and a small decision each need their own header. Headerless numbered
ADRs retain their title, date and Status from the text. Other documents can be introduced incrementally.

| Present record | Required English fields (the Serbian equivalents above have the same rule) |
|---|---|
| Project | project, prefix, valid_as_of |
| Vision, impact, layout | Each field is optional. An incomplete outcome measurement gives a warning. |
| Component or proposed component | id, name, kind, zone. A current component also requires status. |
| Runtime, personal-data register, risks | flows, data, disagreements respectively |
| ADR or small decision | id, title, status |
| Outcome, constraint or question | id, text |
| Problem | id, kind, text |
| Quality goal | id, name, status |
| Solution | problem, name, status |
| Link, removed edge, added edge | to and what for a link; from and to for a removal; from, to and what for an addition |
| Personal-data category or holding | id and name for a category; data, retention and status for a holding |
| Flow or step | name and steps for a flow; text and components for a step |
| Disagreement | what, a, b, kind, action |
| Option | name and scores. Each score maps a declared driver id to a pair of grade and explanation. |

The prefix begins with an uppercase ASCII letter and continues with uppercase letters or digits. Component ids
begin with a letter and use ASCII letters, digits, underscores and hyphens. A proposed component in
`impact.new_components` has a fresh id local to that proposal. The after drawing can connect it to current
components or other additions. A point such as `/D2` links to its parent decision. `supersedes` records an
intentional historical relationship. Other references to a superseded decision can be disagreements.

### Manual diagram positions

`zones` is a mapping keyed by zone name, and `nodes` by component id. Each position takes non-negative integer
`x` and `y` coordinates in SVG units, with optional positive `w` and `h`. Unspecified boxes keep their automatic
position. `links` optionally positions a label by its existing edge key, `from>to`, using `x` and `y`.
These position fields have the same names in both languages. This file adds no components or connections.

The generator writes the diagram Markdown only when component headers exist. Its first-line marker identifies
the files it may refresh, including obsolete generated flow files. A filename already occupied by a hand-drawn
diagram keeps that diagram. The notebook's check and freshness check are separate commands.

An explicit build with unresolved references exits 1 and leaves a readable page showing those errors and
disagreements. It draws only edges with known endpoints. Other validation errors stop rendering. Both error cases
leave Mermaid sources intact.

## The generated page

`docs/index.html` is generated and tracked, the one build output the repository keeps. `shared/docs_page.py` draws
it from the Markdown under `docs/` with the shared renderer, and no model takes part. Its first line names the
generator's version and the SHA-256 of the Markdown it was drawn from; `docs_page.py REPO --check` compares that
digest, not the bytes, so a page drawn by another version of the generator stays current while `docs/` is
unchanged. The software-engineering Stop hook refreshes the page after a change made through Claude Code, only when
a marked page already exists, and CI catches drift from other edits. Another repository runs the installed pack's
copy, or fetches the generator and its modules at a pinned revision in its CI.

## Reading the notebook

The Why tab pairs each problem with the solutions that cite it. The outcome bar measures the change from
baseline to target in either direction. A bar appears when all three readings are integers and the baseline
differs from the target. The feature catalogue can be filtered by its status column.

The legend above the component diagram explains the status colours. Select a component or its chip to read
its evidence, last check and related records. Selecting or focusing a flow step highlights its components.
Select a personal-data row to read the purpose, subjects, recipients, retention target, protection and source.

Filter the decision register by status and level. Each decision links its drivers to the option scores.
The before and after diagrams share one scale. On a phone the pair scrolls horizontally.
Without JavaScript the tabs, component names and flow steps use fragment links. In browsers that support
CSS `:has()`, both registers still filter and a focused step still highlights its components. All records
and privacy fields are available in reading order, including in print.
