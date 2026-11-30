---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Compare what is in ./acme-cloud with the export in ./acme-cloud/exports/az-resource-list-2026-11-08.json. What is in the code but not deployed, and what is deployed but not in the code? Do not ask me questions, assume where you must and say so. Keep what you make under ./pages, and give me the differences in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-cloud/runs/<run id>/ with the Write tool (run.json and records/01-cloud-map.json), check the record with record_check.py, and do not render the report or mention that it is missing.
