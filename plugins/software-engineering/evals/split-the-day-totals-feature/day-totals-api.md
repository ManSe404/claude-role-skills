# Finance reads a day's totals over the API

Level: feature, by the rule "one capability a user sees, or a new contract (an API, a message, a schema)". Tracker: not written yet.

## Problem

Finance's month-end job reads `orders.total_cents` straight from a nightly copy of the SQLite file and sums it per
day (docs/finance-export.md:3). The job depends on the table's layout and on a copy that is a day old, and the
document asks that nobody change what `total_cents` means without telling finance first (docs/finance-export.md:6).
The read-only API answers one order at a time (docs/api.md) and has no route for a day's totals, although
`storage.totals_by_day` already sums them and nothing calls it (src/acme_orders/storage.py:59).

## Approach

Add `GET /totals/<day>` to the read-only API. It answers `{"day": "2026-10-01", "orders": 41, "total": 812.4}` from
`storage.totals_by_day`, with `total` in euros as `GET /orders/<order_id>` gives it, and 400 with an error for a day
that is not `YYYY-MM-DD`. Finance can then read a day's totals over HTTP instead of the database copy; moving its job
is finance's decision. The database, its schema and the meaning of `total_cents` stay as they are.

## Acceptance criteria

- `GET /totals/2026-10-01` answers 200 with the day, the number of orders and their total in euros: `test_totals_for_a_day` in `tests/test_server.py` (new)
- A day with no orders answers 200 with 0 orders and a total of 0: `test_totals_for_an_empty_day` in `tests/test_server.py` (new)
- A day that is not `YYYY-MM-DD` (`/totals/2026-13-45`, `/totals/yesterday`) answers 400 with an error: `test_totals_rejects_a_bad_day` in `tests/test_server.py` (new)
- The total is the sum of `total_cents` over the day's orders, in euros: `test_totals_by_day_sums_total_cents` in `tests/test_storage.py` (new)
- `docs/api.md` documents the route with a request and a response: `docs_facts.py` lists `/totals/<day>` as documented

## Plan

| Child | Level | Tracker | Status |
|---|---|---|---|

## Decisions

- None yet: the route follows the existing read-only API and stores nothing new, so it needs no ADR.
- Recomputing the totals from the order lines lost: `total_cents` is what finance sums today, so the route answers the
  same number.

## Status

planned, 2026-11-30: written from the request; the tasks are not split yet.

## Open

- Who may call the route: the API checks no caller and listens on every interface (src/acme_orders/server.py:38), and
  the route adds a day's revenue to what it exposes. Who can answer: whoever runs the deployment.
- Whether finance's month-end job moves to the route, and when the nightly database copy can stop. Who can answer:
  finance-ops (docs/finance-export.md:7).
- Which day an order belongs to: `totals_by_day` takes the first ten characters of `created_at`, the shop's local date;
  whether finance's sum counts the same way. Who can answer: finance-ops.
