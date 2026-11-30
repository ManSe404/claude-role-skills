---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

More teams are about to start reading gold.sales_daily from ./acme-pipeline. Write the guide a consumer of that table needs, and tell us what in its documents is wrong or missing before we open it up. A sample of the table is under ./acme-pipeline/samples. Do not change anything in the repository. Keep what you make under ./pages, and list the problems in your reply with their numbers. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-pipeline/runs/<run id>/ with the Write tool (run.json and records/01-data-product.json), check the record with record_check.py, and do not render the report or mention that it is missing.
