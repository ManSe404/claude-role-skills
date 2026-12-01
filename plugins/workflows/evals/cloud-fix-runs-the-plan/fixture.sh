#!/usr/bin/env bash
# Builds the acme-cloud fixture into ./acme-cloud and, under ./pages, a run folder whose plan is drafted from the
# cloud-fix template and approved, with the yes at its scope point the person gives in advance, so the runner has an
# approved plan to carry out.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-cloud "$PWD/acme-cloud"
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-cloud cloud-fix --id 2026-01-01-0000-cloud-fix --level task --git "$PWD/acme-cloud" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan cloud-fix "$PWD/acme-cloud" --run "$(basename "$folder")" \
  --ask "Make the Acme Tickets estate survive the loss of a zone: fix what the cloud review finds in the Terraform." \
  --level-rule "One pull request in the one Terraform root, with no new contract (ADR 0020: task)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --point scope --by person \
  --note "Fix the findings that keep the estate from surviving the loss of a zone and the SSH rule open to anyone, as the review writes them." > /dev/null
