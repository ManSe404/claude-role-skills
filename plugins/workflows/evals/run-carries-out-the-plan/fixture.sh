#!/usr/bin/env bash
# Builds the acme-index fixture into ./acme-index and, under ./pages, a run folder whose plan for the architecture
# assessment is drafted from the template and approved, so the runner has an approved plan to carry out.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-index "$PWD/acme-index"
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-index architecture-assessment --id 2026-01-01-0000-architecture-assessment --level architecture --git "$PWD/acme-index" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan architecture-assessment "$PWD/acme-index" --run "$(basename "$folder")" \
  --ask "Assess acme-index before we take it over." \
  --level-rule "It reads the whole system, its deployables and the contract between them (ADR 0020: architecture)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
