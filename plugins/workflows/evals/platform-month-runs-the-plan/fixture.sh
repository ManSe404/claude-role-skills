#!/usr/bin/env bash
# Builds the acme-pipeline fixture into ./acme-pipeline and, under ./pages, a run folder whose plan is drafted from
# the platform-month template and approved, so the runner has an approved plan to carry out.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-pipeline "$PWD/acme-pipeline"
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-pipeline platform-month --level architecture --git "$PWD/acme-pipeline" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan platform-month "$PWD/acme-pipeline" --run "$(basename "$folder")" \
  --ask "Review the closed reporting period 2026-10-05 through 2026-11-04 inclusive across the data platform. The check results, the bill, the query log and the run records are in ops/." \
  --level-rule "The month's checks and bill of the whole platform (ADR 0020: architecture)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
