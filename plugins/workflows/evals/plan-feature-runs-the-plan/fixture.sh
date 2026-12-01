#!/usr/bin/env bash
# Builds the acme-orders fixture into ./acme-orders and, under ./pages, a run folder whose plan is drafted from the
# plan-feature template and approved, with the yes at its scope point the person gives in advance, so the runner has
# an approved plan to carry out.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-orders "$PWD/acme-orders"
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-orders plan-feature --id 2026-01-01-0000-plan-feature --level feature --git "$PWD/acme-orders" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan plan-feature "$PWD/acme-orders" --run "$(basename "$folder")" \
  --ask "Finance should read a day's totals over the API of acme-orders instead of the nightly copy of the database they sum today. Plan it." \
  --level-rule "One capability a user sees, with a new route in the API (ADR 0020: feature)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --point scope --by person \
  --note "The feature file feature-spec writes is right; split it." > /dev/null
