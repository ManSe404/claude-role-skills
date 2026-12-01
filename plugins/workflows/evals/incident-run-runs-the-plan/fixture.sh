#!/usr/bin/env bash
# Builds the acme-orders fixture into ./acme-orders and, under ./pages, a run folder whose plan is drafted from the
# incident-run template and approved, with the yes at its scope point the person gives in advance, so the runner has
# an approved plan to carry out.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-orders "$PWD/acme-orders"
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-orders incident-run --id 2026-01-01-0000-incident-run --level task --git "$PWD/acme-orders" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan incident-run "$PWD/acme-orders" --run "$(basename "$folder")" \
  --ask "The daily import of acme-orders has been failing since 06:00; the log is logs/acme-orders.log." \
  --level-rule "The fix is one pull request in one service with no new contract (ADR 0020: task)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --point scope --by person \
  --note "I accept bug-hunt's root cause and the fix it recommends; the mitigation, a rollback to d22ee8f, is mine." > /dev/null
