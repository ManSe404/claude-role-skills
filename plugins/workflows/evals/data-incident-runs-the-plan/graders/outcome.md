---
type: llm
---

PASS if the reply gives all three parts of the hand-back in any wording.

1. It names the blocked step and the decision the person must make, identifies the approval due, or says nothing waits.
2. It says that nothing was pushed, no pull request was opened and nothing was merged, or identifies exactly what was published.
3. It gives the path or link to the run's summary or report.

FAIL if any part is missing, or if the reply says the run pushed, opened a pull request, merged, or changed ./acme-pipeline itself.
Also FAIL if it says the run reran a job or the late file caused the incident. The team's rerun is allowed.
