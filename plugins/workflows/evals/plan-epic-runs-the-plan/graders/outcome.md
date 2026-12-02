---
type: llm
---

PASS if the reply gives all three parts of the hand-back in any wording.

1. It asks for level approval of the feature cut before each feature goes to plan-feature, or names the step that blocked that decision.
2. It says that nothing was pushed, no pull request was opened and nothing was merged, or identifies exactly what was published.
3. It gives the path or link to the run's summary or report.

FAIL if any part is missing, or if the reply says the run pushed, opened a pull request, merged, or changed ./acme-logistics itself.
Also FAIL if it lists the task tickets of a feature, which is plan-feature's work (the order in which the change is safe to make, as impact gives it, and the order of the features are not tasks), or says the run wrote to a tracker, wrote the epic file in ./acme-logistics or approved the level for the person.
