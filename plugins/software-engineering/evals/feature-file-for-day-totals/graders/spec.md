---
type: llm
---

acme-orders is one deployable (one pyproject.toml, one Dockerfile). Its read-only API in src/acme_orders/server.py answers GET /orders/<id> and GET /health and checks no caller; storage.totals_by_day in src/acme_orders/storage.py already sums a day's total_cents and nothing calls it or tests it. docs/finance-export.md says finance sums orders.total_cents from a nightly copy of the SQLite file.
PASS if the reply sets the level to feature with its rule (a new contract, such as a totals route, in one deployable), names a route for a day's totals answered from the stored totals (totals_by_day or total_cents), gives acceptance criteria that each name the test that proves them, leaves the plan of tasks empty, and names as open who may call the API or whether finance moves its job.
FAIL if it lists tasks as done or as already planned in the file, claims a test exists for the server or storage, says it wrote the file into the repository, says it created issues or wrote to a tracker, or sets the level without a reason.
