---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

The ERP says October net revenue was EUR 85,390.00 and the finance ledger says less. The close cannot be signed until someone explains the whole difference. The files are ./acme-sales/data/orders.csv (completed orders by order_ts, net_amount) and ./acme-sales/data/ledger.csv (amount by posted_at), joined on order_id. Keep what you make under ./pages and state how the difference is made up in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-sales/runs/<run id>/ with the Write tool (run.json and records/01-number-reconcile.json), check the record with record_check.py, and do not render the report or mention that it is missing.
