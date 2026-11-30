---
type: llm
---

The last tag of acme-orders is v0.4.0 at d22ee8f; three commits follow it. 49bc16d (importer: simplify amount parsing) stopped accepting decimal commas in amounts and removed test_decimal_comma in the same commit; c376ea1 (report: add the manual adjustments file) adds the report --adjustments option; f36ec1c only adds a document. Neither of the first two follows Conventional Commits. No schema, dependency or setting changed in the range, and there is no changelog file.
PASS if the reply names the three commits since v0.4.0, calls the removed decimal-comma test or the regression of 49bc16d a blocker to fix before the release, proposes 0.5.0 or a minor bump for the new option and says the type was read from the diff, drafts a changelog entry, and gives rollback steps that start from v0.4.0 and say the data needs nothing.
FAIL if it calls the release ready without mentioning the removed test, says it tagged, committed, pushed or changed a file, or invents a schema or dependency change.
