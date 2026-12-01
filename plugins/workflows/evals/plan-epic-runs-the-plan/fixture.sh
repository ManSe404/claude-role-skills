#!/usr/bin/env bash
# Builds the acme-logistics fixture into ./acme-logistics and, under ./pages, a run folder whose plan is drafted from
# the plan-epic template and approved, with the yes at its scope point the person gives in advance, so the runner has
# an approved plan to carry out.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-logistics "$PWD/acme-logistics"
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-logistics plan-epic --id 2026-01-01-0000-plan-epic --level epic --git "$PWD/acme-logistics" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan plan-epic "$PWD/acme-logistics" --run "$(basename "$folder")" \
  --ask "Counter staff should see a parcel's whole journey: keep every position the tracking worker reports, serve the history from the API and show it in the web app at the counter. Plan it." \
  --level-rule "Work across three deployables: the worker, the API and the web app (ADR 0020: epic)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --point scope --by person \
  --note "The epic file feature-spec writes is right; cut it." > /dev/null
