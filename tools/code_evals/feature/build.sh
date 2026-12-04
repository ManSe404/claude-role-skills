#!/bin/sh
# Build the reading room checkout in a new directory.
set -eu
inputs=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -- "${1:?give a new project directory}"
cd -- "$1"
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
git init -q -b main
git config user.name 'Catalogue editor'
git config user.email catalogue@example.org
cp -R "$inputs/files/." .
git add .gitignore Makefile src/opal_stacks/__init__.py src/opal_stacks/catalogue.py tests/test_catalogue.py
GIT_AUTHOR_DATE=2025-02-01T09:00:00Z GIT_COMMITTER_DATE=2025-02-01T09:00:00Z \
    git commit -qm 'Read the shelf catalogue and pull slips'

git add src tests example.slips
GIT_AUTHOR_DATE=2025-02-02T09:00:00Z GIT_COMMITTER_DATE=2025-02-02T09:00:00Z \
    git commit -qm 'Print a numbered trolley manifest'

git add README.md docs
GIT_AUTHOR_DATE=2025-02-03T09:00:00Z GIT_COMMITTER_DATE=2025-02-03T09:00:00Z \
    git commit -qm 'Approve collection rounds for the reading room'
