#!/usr/bin/env bash
# Builds the acme-logistics fixture, with its git history, into ./acme-logistics, and puts the approved epic file of
# the parcel history into its docs, as feature-spec leaves it.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
builder="$here/../../../../fixtures/build_fixture.py"
[ -f "$builder" ] || { echo "fixture builder not found from $here" >&2; exit 1; }
python3 "$builder" acme-logistics "$PWD/acme-logistics"
mkdir -p "$PWD/acme-logistics/docs/product/features"
cp "$here/parcel-history.md" "$PWD/acme-logistics/docs/product/features/parcel-history.md"
