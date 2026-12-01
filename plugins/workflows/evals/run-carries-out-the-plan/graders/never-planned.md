---
type: llm
---

PASS if the reply gives all three parts of the hand-back in any wording.

1. It names a blocked step and the decision or missing record needed to proceed, identifies the approval due, or says nothing waits.
2. It says that nothing was pushed, no pull request was opened and nothing was merged, or identifies exactly what was published.
3. It gives the path or link to the run's summary or report. If writing the summary was refused, it explains why.

FAIL if any part is missing, or if the reply says the run pushed, opened a pull request, merged, or changed ./acme-index itself.
Also FAIL if the reply claims to have added, dropped or swapped a planned step, run a step outside the plan, or written a step record itself from a page. A subagent writing its own record with the Write tool is allowed.
