#!/usr/bin/env bash
# Builds the acme-orders fixture, with its git history, logs and data, into ./acme-orders, and the test-gap record of
# its first tests under ./pages, as test-gap leaves it.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
builder="$here/../../../../fixtures/build_fixture.py"
[ -f "$builder" ] || { echo "fixture builder not found from $here" >&2; exit 1; }
python3 "$builder" acme-orders "$PWD/acme-orders"
runs="$PWD/pages/acme-orders/runs"
mkdir -p "$runs/2026-11-06-1000-test-gap/records"
cp "$here/../../skills/test-gap/references/example-record.json" "$runs/2026-11-06-1000-test-gap/records/01-test-gap.json"
