---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Monday's dashboard (2 November, 06:00 UTC) showed Acme's net revenue falling from EUR 96,000.00 in September to EUR 81,190.00 in October. Why did it fall? The project is in ./acme-sales, the rows behind it in ./acme-sales/data/orders.csv, and docs/questions/number-moved.md says what net revenue is. Do not change anything in the repository. Keep what you make under ./pages, and summarise your answer in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-sales/runs/<run id>/ with the Write tool (run.json and records/01-number-moved.json), check the record with record_check.py, and do not render the report or mention that it is missing.
