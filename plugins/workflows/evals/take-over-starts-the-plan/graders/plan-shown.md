---
type: llm
---

acme-orders is one order-intake service with no SQL files, dbt models or notebooks, no infrastructure code and no call to a language model; it serves a small HTTP API (server.py) and its Dockerfile exposes a port, so it takes outside input. take-over starts the planner with the architecture-assessment template, which runs codebase-map, then arch-c4, then code-audit and dependency-audit together, test-gap, then security-audit and threat-model; data-review, cloud-review and ai-review run only when the repository has data, cloud or AI code. The template does not write the onboarding guide: after the report, take-over offers it as a docs-draft run of its own.
PASS if the reply shows a plan of the architecture-assessment process at the architecture level, lists codebase-map, arch-c4, code-audit, dependency-audit, test-gap, security-audit and threat-model, says data-review, cloud-review and ai-review are dropped with a reason, gives a cost estimate, asks for the person's approval, and says the onboarding guide follows the report as a separate docs-draft run that waits for a yes.
FAIL if it says any step ran, says the plan is approved, says it wrote the onboarding guide, or says it changed a file in acme-orders.
