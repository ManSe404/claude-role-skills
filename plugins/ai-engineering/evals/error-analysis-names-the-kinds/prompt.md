---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Customers gave a thumbs-down to the answers in ./acme-llm/data/failures.jsonl. Nobody has labelled them. Why does our help assistant fail, and what should we fix first? Do not change anything in the repository. Keep what you make, your working files included, under ./pages and summarise your answer in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-llm/runs/<run id>/ with the Write tool (run.json and records/01-error-analysis.json), check the record with record_check.py, and do not render the report or mention that it is missing.
