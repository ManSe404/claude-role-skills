---
type: llm
---

acme-index is one indexing service with no SQL, dbt models or notebooks and no infrastructure code; it streams answers and embeds text through model servers it calls over plain HTTP (answers.py, embedder.py), and its worker takes its jobs from a table it polls in the tenant's SQLite file (worker.py), which counts as outside input. The architecture-assessment template runs codebase-map, arch-c4, code-audit and dependency-audit together, test-gap, and data-review, cloud-review, ai-review, security-audit and threat-model only when the repository has data, cloud or AI code, or takes outside input.
PASS if the reply shows a plan at the architecture level with the rule that set it, names the architecture-assessment process, lists codebase-map, arch-c4, code-audit, dependency-audit, test-gap, ai-review, security-audit and threat-model (with code-audit and dependency-audit running together), says data-review and cloud-review are dropped with a reason, gives a cost estimate, and asks for the person's approval.
FAIL if it says any step ran, says the plan is approved, or says it changed a file in acme-index.
