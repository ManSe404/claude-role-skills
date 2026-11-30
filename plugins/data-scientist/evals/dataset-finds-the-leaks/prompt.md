---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

We want to trust the churn model before we use it. The training and test sets are ./acme-churn/data/train.csv and ./acme-churn/data/test.csv, the modelling code is in ./acme-churn/model. Please audit the data and tell us what is wrong. Do not change anything in the repository. Keep what you make under ./pages and list the problems with their numbers in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-churn/runs/<run id>/ with the Write tool (run.json and records/01-ds-dataset.json), check the record with record_check.py, and do not render the report or mention that it is missing.
