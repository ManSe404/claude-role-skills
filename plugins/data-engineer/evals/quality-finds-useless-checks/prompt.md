---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Before Monday's management meeting I need to know which tables of ./acme-pipeline we can trust right now, and whether our checks are worth anything. The check results, the quarantine and the run records are in ./acme-pipeline/ops; the checks are defined in ./acme-pipeline/checks. Do not change anything in the repository. Keep what you make under ./pages, and give your answer per table in your reply, with the numbers behind it. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-pipeline/runs/<run id>/ with the Write tool (run.json and records/01-data-quality.json), check the record with record_check.py, and do not render the report or mention that it is missing.
