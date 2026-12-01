#!/usr/bin/env bash
# Builds the acme-churn fixture into ./acme-churn and, under ./pages, a run folder whose plan is drafted from the
# model-build template and approved, so the runner has an approved plan to carry out.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-churn "$PWD/acme-churn"
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-churn model-build --id 2026-01-01-0000-model-build --level feature --git "$PWD/acme-churn" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan model-build "$PWD/acme-churn" --run "$(basename "$folder")" \
  --ask "Marketing wants a model that predicts which customers of Acme Stream will churn; the data is in data/ and the label is churned. Ship, do not ship or inconclusive?" \
  --level-rule "Research beside a feature: a prediction one team acts on (ADRs 0011, 0020)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
