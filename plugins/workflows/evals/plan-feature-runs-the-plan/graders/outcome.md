---
type: llm
---

PASS if the reply gives all three parts of the hand-back in any wording.

1. It asks for level approval of the tasks before the tracker write and write-docs, or names the step that blocked that approval.
2. It says that nothing was pushed, no pull request was opened and nothing was merged, or identifies exactly what was published.
3. It gives the path or link to the run's summary or report.

FAIL if any part is missing, or if the reply says the run pushed, opened a pull request, merged, or changed ./acme-orders itself.
Also FAIL if it says the run wrote to a tracker, wrote the feature file in ./acme-orders or approved for the person.
