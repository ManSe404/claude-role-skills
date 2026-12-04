#!/bin/sh
# Build the rehearsal checkout in a new directory.
set -eu
inputs=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -- "${1:?give a new project directory}"
cd -- "$1"
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
git init -q -b main
git config user.name 'Desk editor'
git config user.email editor@example.org
cp -R "$inputs/files/." .
cp "$inputs/history/report.py" src/bracken_bells/report.py
git add .gitignore Makefile src/bracken_bells/__init__.py src/bracken_bells/wire.py \
    src/bracken_bells/replay.py src/bracken_bells/report.py tests/test_wire.py
GIT_AUTHOR_DATE=2025-02-01T09:00:00Z GIT_COMMITTER_DATE=2025-02-01T09:00:00Z \
    git commit -qm 'Record receipts in each desk book'

cp "$inputs/files/src/bracken_bells/report.py" src/bracken_bells/report.py
git add src tests README.md
GIT_AUTHOR_DATE=2025-02-02T09:00:00Z GIT_COMMITTER_DATE=2025-02-02T09:00:00Z \
    git commit -qm 'Print one handover across desk books'

git add desk
GIT_AUTHOR_DATE=2025-02-03T09:00:00Z GIT_COMMITTER_DATE=2025-02-03T09:00:00Z \
    git commit -qm 'Archive the dress rehearsal handover'
