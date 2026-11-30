---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Acme Devices sent us the brief in ./acme-assist/docs/briefs/support-v2.md; their documents are in ./acme-assist/knowledge. Before anything is built, what should this solution be? Don't ask me questions, assume where you must and say so. Keep what you make under ./pages, and give me the decision in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-assist/runs/<run id>/ with the Write tool (run.json and records/01-ai-pattern.json), check the record with record_check.py, and do not render the report or mention that it is missing.
