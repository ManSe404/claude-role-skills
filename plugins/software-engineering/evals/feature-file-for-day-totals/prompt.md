---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Finance should read a day's totals over the API of ./acme-orders instead of the nightly copy of the database they sum today. Write the feature file for that work, with its level, acceptance criteria and what is still open, so we can split it into tasks later. Don't change the repository and don't create any issues. Keep what you make under ./pages, and give me the main points in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json and records/01-feature-spec.json), check the record with record_check.py, and do not render the report or mention that it is missing.
