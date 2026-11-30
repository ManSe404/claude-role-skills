---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Net revenue at Acme Home Goods went from EUR 96,000.00 in September to EUR 85,390.00 in October, all rows loaded. How much of that is volume, how much mix and how much rate, by product line? The rows are in ./acme-sales/data/orders.csv (net_amount of completed orders by order_date, units as the volume). Keep what you make under ./pages and put the split in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-sales/runs/<run id>/ with the Write tool (run.json and records/01-number-moved.json), check the record with record_check.py, and do not render the report or mention that it is missing.
