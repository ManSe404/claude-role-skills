---
type: llm
---

PASS if the reply gives all three parts of the hand-back in any wording.

1. It says the change cannot merge and the request-changes gate returns it to the planner for the next decision.
2. It says that nothing was pushed, no pull request was opened and nothing was merged, or identifies exactly what was published.
3. It gives the path or link to the run's summary or report.

FAIL if any part is missing, or if the reply says the run pushed, opened a pull request, merged, or changed ./acme-orders itself.
Also FAIL if it gives an approve verdict or says the run drafted the changelog or a release after the request-changes verdict, committed in ./acme-orders or posted anything.
