# Counter staff see a parcel's whole journey

Level: epic, by the rule "several features, or work across several deployables". Tracker: not written yet.

## Problem

At the counter, staff answer "where is my parcel?" from one status line: the web app lists each shipment's tracking
number and status (web/src/app/shipments/shipments.ts:12), and the API answers only the carrier's latest position
(`GET api/shipments/{id}/tracking`, src/Acme.Api/Controllers/ShipmentsController.cs:55). The worker asks the carrier
and posts each answer back to the API (worker/src/acme_worker/tracking.py:18, worker/src/acme_worker/api_client.py:6),
which keeps only the newest one, so every earlier position is lost. Customers who call about a late parcel wait while
staff ring the carrier.

## Approach

Keep every position the worker reports, serve a parcel's history from the API, and show it at the counter. The
worker reports each position with the carrier's time, the API stores the history and answers it on a new route, and
the web app's shipment list opens a parcel's journey. Each part ships on its own, the contract first; nothing changes
for the carrier.

## Acceptance criteria

- The worker reports each carrier answer with the carrier's time: a test of `report_tracking` in `worker/tests/test_tracking.py` (new)
- `GET api/shipments/{id}/tracking/history` answers every recorded position, oldest first: an API test in `tests/Acme.Api.Tests/TrackingHistoryTests.cs` (new)
- An unknown shipment answers 404 on the history route: an API test in `tests/Acme.Api.Tests/TrackingHistoryTests.cs` (new)
- At the counter, a shipment in the list opens its journey with each position and its time: a component test in `web/src/app/shipments/journey.spec.ts` (new)

## Plan

| Child | Level | Tracker | Status |
|---|---|---|---|

## Decisions

- None yet: the history is a new route and a new field in the worker's report, both additive; an ADR follows only if
  the history needs its own store.

## Status

planned, 2026-11-30: written from the request; the features are not cut yet.

## Open

- How long positions are kept. Who can answer: operations.
- Whether customers see the journey too, outside the counter. Who can answer: the product owner.
