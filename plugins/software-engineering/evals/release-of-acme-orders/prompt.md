---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Prepare the next release of ./acme-orders: what changed since the last tag, the changelog entry, the new version, what to check before and how to roll it back if it goes wrong. Don't change any file, don't tag and don't push. Keep what you make under ./pages, and give me the main points in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-release.json), check the record with record_check.py, and do not render the report or mention that it is missing.
