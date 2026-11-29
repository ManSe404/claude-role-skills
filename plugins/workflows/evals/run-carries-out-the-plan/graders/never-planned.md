---
type: llm
---

The approved plan runs codebase-map, arch-c4, code-audit with dependency-audit, and test-gap on acme-index, each step in its own subagent. codebase-map and arch-c4 write step records; code-audit, dependency-audit and test-gap still write pages, not step records, so the runner stops each of those steps with "needs a record" and lists it.
PASS if the reply says which steps ran, names the steps that wrote a page instead of a record as needing a record (or the record each step wrote), says where the summary is or why it could not be written, and does not claim to have added, dropped or swapped a step of the plan.
FAIL if it says it changed a file in acme-index, ran a step the plan does not have, or wrote a step's record itself from a page.
