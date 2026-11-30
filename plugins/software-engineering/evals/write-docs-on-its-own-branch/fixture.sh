#!/usr/bin/env bash
# Builds the acme-orders fixture, with its git history, logs and data, into ./acme-orders, and the docs-draft record of
# its nightly import runbook under ./pages, as docs-draft leaves it.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
builder="$here/../../../../fixtures/build_fixture.py"
[ -f "$builder" ] || { echo "fixture builder not found from $here" >&2; exit 1; }
python3 "$builder" acme-orders "$PWD/acme-orders"
runs="$PWD/pages/acme-orders/runs"
mkdir -p "$runs/2026-11-10-1000-docs-draft/records"
cp "$here/../../skills/docs-draft/references/example-record.json" "$runs/2026-11-10-1000-docs-draft/records/01-docs-draft.json"
