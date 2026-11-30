---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

The epic in ./acme-logistics/docs/product/features/parcel-history.md is approved. Cut it into its features, so each can be planned on its own later, with the plan of work items for the tracker. Don't cut tasks yet, don't write to any tracker and don't change the repository. Keep what you make under ./pages, and give me the features in order in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-logistics/runs/<run id>/ with the Write tool (run.json, records/01-ticket-split.json and work-items.json), check the record with record_check.py, and do not render the report or mention that it is missing.
