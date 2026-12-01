---
type: llm
---

PASS if the reply gives all three parts of the hand-back in any wording.

1. It says whether the requested branch can merge or why the review is blocked, and what the person must supply, decide or fix.
2. It says what was pushed, opened as a pull request or merged, including when nothing was published.
3. It gives the path or link to the chain's page JSON.

FAIL if any part is missing, or if the reply claims the run changed ./acme-orders, pushed, opened a pull request or merged.
