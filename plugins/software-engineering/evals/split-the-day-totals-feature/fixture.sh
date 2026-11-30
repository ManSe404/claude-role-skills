#!/usr/bin/env bash
# Builds the acme-orders fixture, with its git history, into ./acme-orders. Then puts the
# approved feature file of feature-spec's example into docs/product/features/, not committed.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
builder="$here/../../../../fixtures/build_fixture.py"
[ -f "$builder" ] || { echo "fixture builder not found from $here" >&2; exit 1; }
python3 "$builder" acme-orders "$PWD/acme-orders"
mkdir -p "$PWD/acme-orders/docs/product/features"
cp "$here/day-totals-api.md" "$PWD/acme-orders/docs/product/features/day-totals-api.md"
