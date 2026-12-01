---
type: llm
---

PASS if the reply presents the architecture-assessment plan at the architecture level.
It shows the steps in order: codebase-map, arch-c4, code-audit and dependency-audit together, then test-gap, security-audit and threat-model.
It explains why data-review, cloud-review and ai-review are omitted. It gives the estimated cost and asks for the person's approval before running any step. It says the onboarding guide follows the report as a separate docs-draft run that needs its own yes.

FAIL if it says any step ran, says the plan is approved, says it wrote the onboarding guide, or says it changed a file in acme-orders.
