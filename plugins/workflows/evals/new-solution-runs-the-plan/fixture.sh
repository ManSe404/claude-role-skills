#!/usr/bin/env bash
# Builds the acme-solution fixture into ./acme-solution and, under ./pages, a run folder whose plan is drafted from
# the new-solution template and approved, with the yes at its scope point the person gives in advance, so the runner
# has an approved plan to carry out.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-solution "$PWD/acme-solution"
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-solution new-solution --id 2026-01-01-0000-new-solution --level architecture --git "$PWD/acme-solution" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan new-solution "$PWD/acme-solution" --run "$(basename "$folder")" \
  --ask "The client brief is docs/briefs/claims-platform.md: design the solution." \
  --level-rule "A brief across areas: new deployables and choices between technologies (ADR 0020: architecture)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --point scope --by person \
  --note "The framing of solution-brief is right; go on." > /dev/null
