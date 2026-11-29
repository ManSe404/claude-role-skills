#!/usr/bin/env bash
# Builds the acme-cloud-gcp fixture, with its git history, into ./acme-cloud-gcp.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
builder="$here/../../../../fixtures/build_fixture.py"
[ -f "$builder" ] || { echo "fixture builder not found from $here" >&2; exit 1; }
python3 "$builder" acme-cloud-gcp "$PWD/acme-cloud-gcp"
