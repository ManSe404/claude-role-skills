#!/usr/bin/env bash
# Builds the acme-orders fixture into ./acme-orders and, under ./pages, a run folder whose plan is drafted from the
# deliver-feature template and approved, so the runner has an approved plan to carry out.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-orders "$PWD/acme-orders"
split="$PWD/pages/acme-orders/runs/2026-11-30-0930-ticket-split"
mkdir -p "$split/records"
record="$root/plugins/software-engineering/skills/ticket-split/references/example-record.json"
cp "$record" "$split/records/01-ticket-split.json"
python3 - "$record" "$split/work-items.json" <<'PY'
import json, sys
record = json.load(open(sys.argv[1], encoding="utf-8"))
plan = next(b for b in record["section"]["blocks"] if b.get("title") == "The work-item plan")
open(sys.argv[2], "w", encoding="utf-8").write(plan["code"])
PY
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-orders deliver-feature --level task --git "$PWD/acme-orders" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan deliver-feature "$PWD/acme-orders" --run "$(basename "$folder")" \
  --ask "Build the task totals-route of the approved day-totals feature: its ticket is in the work-items.json of the run 2026-11-30-0930-ticket-split." \
  --level-rule "One pull request in one deployable with no new contract (ADR 0020: task)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
