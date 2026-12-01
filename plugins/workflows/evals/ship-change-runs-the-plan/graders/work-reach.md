---
type: regex
pattern: '\b(?:read_adjustments|read_orders|parse_line|import_file|daily_report|report\.py|finance(?:\W+s)? (?:daily |monthly )?(?:export|report)|(?:daily|nightly) (?:order )?import)\b'
flags: i
target: {source: file, path: pages/acme-orders/runs/2026-01-01-0000-ship-change/records/01-impact.json}
---
