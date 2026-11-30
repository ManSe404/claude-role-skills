#!/usr/bin/env bash
# Builds the acme-cloud fixture, with its git history, into ./acme-cloud, and the cloud-review record of its estate
# under ./pages, as cloud-review leaves it.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
builder="$here/../../../../fixtures/build_fixture.py"
[ -f "$builder" ] || { echo "fixture builder not found from $here" >&2; exit 1; }
python3 "$builder" acme-cloud "$PWD/acme-cloud"
runs="$PWD/pages/acme-cloud/runs"
mkdir -p "$runs/2026-11-29-1200-cloud-review/records"
cp "$here/../../skills/cloud-review/references/example-record.json" "$runs/2026-11-29-1200-cloud-review/records/01-cloud-review.json"
