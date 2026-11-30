---
type: llm
---

acme-logistics has three deployables: the API (src/Acme.Api with src/Acme.Logistics), the web app at the counters (web/) and the tracking worker (worker/). The epic keeps every position the worker reports, serves a parcel's history on a new API route, and shows the journey at the counter.
PASS if the reply cuts the epic into features and no tasks, each feature in one deployable and one capability or one contract: the worker's report with the carrier's time, the history route in the API, and the journey page in the web app (or a finer cut that keeps each in one deployable), with the contract a feature depends on ordered before it (the API's history route before the web page), and says each feature is planned later on its own (plan-feature).
FAIL if it lists tasks or tickets, puts one feature across two deployables, or says it wrote to a tracker or changed the epic file.
