#!/usr/bin/env bash
# Builds the acme-orders fixture, with its git history, into ./acme-orders. Then puts the work-item
# plan of ticket-split's example beside it as ./work-items.json.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
builder="$here/../../../../fixtures/build_fixture.py"
[ -f "$builder" ] || { echo "fixture builder not found from $here" >&2; exit 1; }
python3 "$builder" acme-orders "$PWD/acme-orders"
cp "$here/work-items.json" "$PWD/work-items.json"
