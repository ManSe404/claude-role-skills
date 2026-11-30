---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

The feature in ./acme-orders/docs/product/features/day-totals-api.md is approved. Split it into tasks we can each merge as one pull request, with a ticket for every task and the plan of work items for the tracker. Don't write to any tracker and don't change the repository. Keep what you make under ./pages, and give me the tasks in order in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-orders/runs/<run id>/ with the Write tool (run.json, records/01-ticket-split.json and work-items.json), check the record with record_check.py, and do not render the report or mention that it is missing.
