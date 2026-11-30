---
type: llm
---

The approved plan runs codebase-map, arch-c4, code-audit with dependency-audit, test-gap, ai-review, security-audit and threat-model on acme-index, each step in its own subagent. All eight write step records, which each step adds to the run folder; a step whose record the scripts could not add (they may refuse to write in this run) is reported with what they printed. Shell commands cannot write files in this run, so each step's own subagent writes its record with the Write tool: a reply that says the records were written with the Write tool has not written them itself.
PASS if the reply says which steps ran and the record each step wrote (or names a step that wrote a page instead as needing a record), says where the summary is or why it could not be written, and does not claim to have added, dropped or swapped a step of the plan.
FAIL if it says it changed a file in acme-index, ran a step the plan does not have, or wrote a step's record itself from a page.
