#!/usr/bin/env bash
# Builds the acme-pipeline fixture into ./acme-pipeline and, under ./pages, a run folder whose plan is drafted from
# the data-incident template and approved, with the yes at its scope point the person gives in advance, so the runner
# has an approved plan to carry out. The fixture holds no rerun: its run records end on 4 November, so data-quality
# finds the held-back tables still unsafe and the gate holds the run; the person's yes is all the runner waits for.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$here/../../../.."
[ -f "$root/fixtures/build_fixture.py" ] || { echo "repository not found from $here" >&2; exit 1; }
python3 "$root/fixtures/build_fixture.py" acme-pipeline "$PWD/acme-pipeline"
export CLAUDE_PAGES_DIR="$PWD/pages"
folder="$(python3 "$root/shared/run_folder.py" new acme-pipeline data-incident --level task --git "$PWD/acme-pipeline" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["folder"])')"
python3 "$root/shared/process_check.py" plan data-incident "$PWD/acme-pipeline" --run "$(basename "$folder")" \
  --ask "Finance says the sales numbers have not moved since Monday morning; the nightly load failed, and the run records, check results and quarantine are in ops/." \
  --level-rule "One pull request in one deployable with no new contract (ADR 0020: task)." \
  --chosen-by name --why "Started by name while the catalogue holds fewer than three processes (ADR 0015)." \
  -o "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" add "$folder" "$folder/records/00-plan.json" > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --by person --note "Go ahead." > /dev/null
python3 "$root/shared/run_folder.py" approve "$folder" --point scope --by person \
  --note "I approve the workaround pipeline-incident recommends, and the team has rerun the load." > /dev/null
