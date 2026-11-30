---
type: llm
---

The feature adds GET /totals/<day> to the read-only API of acme-orders, one deployable, answered from storage.totals_by_day; neither the server nor the storage module has a test. It has five acceptance criteria: the route's answer for a day, an empty day, a malformed day answering 400, the total equal to the sum of total_cents, and docs/api.md documenting the route.
PASS if the reply gives two to five tasks in a build order, each one pull request inside acme-orders that names the files it touches, with the route and its tests (or their harness) in a task, every one of the five criteria proved by some task, and the work-item plan with the feature first and the tasks under it.
FAIL if a task adds a contract the feature does not define, a criterion is left with no task, it says it created issues or wrote to a tracker, or it says it changed files in the repository.
