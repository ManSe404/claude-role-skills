---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

The README of ./acme-orders may be out of date. Tell me what the code exposes that the README does not say, and what the README says that the code no longer has, then draft a corrected Run section. Do not write into the repository. Keep what you make under ./pages. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-docs-draft.json), check the record with record_check.py, and do not render the report or mention that it is missing.
