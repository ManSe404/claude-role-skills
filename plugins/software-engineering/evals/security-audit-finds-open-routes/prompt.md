---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

A second depot will connect to the system in ./acme-logistics next month. Check its code for security holes before we open it: who can call what, what input reaches where, secrets, anything an attacker could use. Don't change anything and don't run the services. Keep what you make under ./pages, and list the findings in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-logistics/runs/<run id>/ with the Write tool (run.json and records/01-security-audit.json), check the record with record_check.py, and do not render the report or mention that it is missing.
