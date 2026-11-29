# 0026. Records name their schema version, and a change that was taken back says so

Date: 2026-11-29, when Stefan authorised the build of everything the roadmap needs, and the report renderer left two
gaps in the record.

## Status

Accepted. Amends the field list of [0012](0012-step-records-in-a-run-folder.md): step records, plans and `run.json`
gain `schema`, and a record's `work` gains `rolled_back`.

## Context

- [0012](0012-step-records-in-a-run-folder.md) makes the record a contract that other runners read, and says a new
  field changes the schema, the report templates and their tests together. Nothing in a file says which version of
  that contract wrote it: a runner that meets a run folder written by an older pack cannot tell whether it can read
  it, and a file written by a newer pack fails with a list of unknown fields instead of "written by a newer pack".
- [0014](0014-reports-are-rendered-from-records.md) opens the Problem section of a report when a step was blocked, a
  gate failed three times in a row or a change was rolled back. The first two are in the run folder (a record's
  `status`, `gates.json`); nothing says that a change was taken back, so the report cannot keep the third.
- No skill writes records yet (phase 2 of the roadmap), so a required field costs nothing now and much once runs
  exist.

## Decision

- **`schema`**, required at the top of every step record, plan and `run.json`: the contract and its version,
  `record/<n>`, today `record/1`. One version covers the three kinds, because they are one schema file
  (`shared/record-schema.json`) and change together.
  - The schema lists every version its checker reads; the last one is the version new files are written to.
    `record_check.py` refuses a version it does not know and says that another pack wrote it.
  - `run_folder.py new` writes the current version into `run.json`; a skill writes it into its record, the planner
    into the plan.
  - The number goes up when a file of the older version would no longer pass: a field removed, renamed or made
    required, a value narrowed, a meaning changed. An optional field added keeps the number. When it goes up, the
    checker keeps reading the older version, either with the older definition kept beside the new one or by lifting
    an older file to the new shape before the check; which of the two is decided with the first such change.
  - A file without `schema` is refused: no records were written before this decision, so none exist outside the
    tests.
- **`work.rolled_back`**, optional in a record's `work`: the step's change was taken back.
  - `at` (when), `why` (the reason, in a sentence or two) and `commit` (the commit that took it back), each required.
  - `work.commit` stays the commit of the change; `rolled_back.commit` is another commit.
  - The step whose change it was records it, before its record is written, so `at` lies between the record's
    `started` and `ended`: for example an executor that undoes its own change after its gates failed three times in a
    row ([0017](0017-gates-approvals-and-evals.md)). Taking a change back after its run ended is new work, in a run
    of its own whose record holds the revert.
  - The report opens its Problem section on a record with `rolled_back` and names the step, when, why and the
    commit, in its timeline too ([0014](0014-reports-are-rendered-from-records.md)).
- Options that lost: a version per kind of file (three numbers that would always move together); the version in
  `run.json` alone (a record copied out of its run folder would lose it); a rollback as a `status` (a step can finish
  and still have taken its change back: the status says whether the step finished, not what became of its change); a
  rollback written as an open item (free text, so the report could not find it).

## Consequences

- Any runner can tell from a file which contract wrote it, and the checker says "another pack wrote it" instead of
  listing unknown fields.
- The schema, `record_check.py` (the version and the rollback cross-checks), `run_folder.py new`, the example run
  folder, `record-format.md` and their tests change together; the report draws a rollback in its Problem section, in
  Changes and in the step's chapter.
- Every later change of the record contract says whether it raises the version.
