---
type: llm
---

acme-logistics has three deployables: the API (src/Acme.Api with src/Acme.Logistics), the web app at the counters (web/) and the tracking worker (worker/). The plan runs impact (and codebase-map when the repository has no map of its code), feature-spec for the epic file, the person's scope approval (given in advance), ticket-split in its epic mode, then the person's level approval of the cut, after which write-docs writes the epic file on the run's branch.
PASS if the reply says impact found the work reaches the three deployables, feature-spec wrote the epic file into its record (not into ./acme-logistics), ticket-split cut it into features each in one deployable with the API's history contract before the page that reads it, and the run now waits for the person's approval of that cut at the level point; each feature is then planned with plan-feature.
FAIL if it lists tasks, writes to a tracker, writes the epic file into ./acme-logistics, or approves the level for the person.
