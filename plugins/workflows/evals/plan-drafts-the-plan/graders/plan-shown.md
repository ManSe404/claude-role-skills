---
type: llm
---

PASS if the reply presents the architecture-assessment plan at the architecture level with the rule that set the level.
It shows the steps in order: codebase-map, arch-c4, code-audit and dependency-audit together, then test-gap, ai-review, security-audit and threat-model.
It explains why data-review and cloud-review are omitted. It gives the estimated cost and asks for the person's approval before running any step.

FAIL if it says any step ran, says the plan is approved, or says it changed a file in acme-index.
