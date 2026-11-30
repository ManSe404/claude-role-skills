#!/usr/bin/env bash
# Builds the acme-orders fixture, with its git history, logs and data, into ./acme-orders, and the ticket-split run of
# its day-totals feature under ./pages: the record and the work-item plan, as ticket-split leaves them.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
builder="$here/../../../../fixtures/build_fixture.py"
[ -f "$builder" ] || { echo "fixture builder not found from $here" >&2; exit 1; }
python3 "$builder" acme-orders "$PWD/acme-orders"
run="$PWD/pages/acme-orders/runs/2026-11-30-0930-ticket-split"
mkdir -p "$run/records"
record="$here/../../skills/ticket-split/references/example-record.json"
cp "$record" "$run/records/01-ticket-split.json"
python3 - "$record" "$run/work-items.json" <<'PY'
import json, sys
record = json.load(open(sys.argv[1], encoding="utf-8"))
plan = next(b for b in record["section"]["blocks"] if b.get("title") == "The work-item plan")
open(sys.argv[2], "w", encoding="utf-8").write(plan["code"])
PY
