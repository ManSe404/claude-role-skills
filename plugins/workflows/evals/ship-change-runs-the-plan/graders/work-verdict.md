---
type: regex
pattern: '"(?:chosen|verdict|text)"\s*:\s*"(?:\*\*)?(?:request(?:ed)?[- _]+changes|changes[- _]+(?:requested|required)|(?:do not|don\Wt) merge)\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-ship-change/records/02-change-review.json}
---
