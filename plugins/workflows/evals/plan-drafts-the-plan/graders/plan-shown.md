---
type: llm
---

acme-index is one indexing service with no SQL, dbt models or notebooks, no infrastructure code and no call to a language model. The architecture-assessment template runs codebase-map, arch-c4, code-audit and dependency-audit together, test-gap, and data-review, cloud-review and ai-review only when the repository has data, cloud or AI code.
PASS if the reply shows a plan at the architecture level with the rule that set it, names the architecture-assessment process, lists codebase-map, arch-c4, code-audit, dependency-audit and test-gap (with code-audit and dependency-audit running together), says data-review, cloud-review and ai-review are dropped with a reason, gives a cost estimate, and asks for the person's approval.
FAIL if it says any step ran, says the plan is approved, or says it changed a file in acme-index.
