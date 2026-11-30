#!/usr/bin/env bash
# Builds the acme-orders fixture with its git history, logs and data into ./acme-orders, and the triage and
# bug-hunt records under ./pages.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
builder="$here/../../../../fixtures/build_fixture.py"
[ -f "$builder" ] || { echo "fixture builder not found from $here" >&2; exit 1; }
python3 "$builder" acme-orders "$PWD/acme-orders"
# The records of the triage and the bug hunt, each in a run folder of its own, as those skills leave them.
runs="$PWD/pages/acme-orders/runs"
mkdir -p "$runs/2026-10-03-0900-incident-triage/records" "$runs/2026-11-06-1100-bug-hunt/records"
cp "$here/../../skills/incident-triage/references/example-record.json" \
  "$runs/2026-10-03-0900-incident-triage/records/01-incident-triage.json"
cp "$here/../../skills/bug-hunt/references/example-record.json" "$runs/2026-11-06-1100-bug-hunt/records/01-bug-hunt.json"
