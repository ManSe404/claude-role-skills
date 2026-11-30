---
runs: 1
max_turns: 80
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write]
---

Is prompt v4 of our help assistant better than v3? The offline eval runs are ./acme-llm/data/eval_v3.jsonl (production) and ./acme-llm/data/eval_v4.jsonl (the candidate), with two LLM judges and some cases labelled by people. Should we ship v4? Do not change anything in the repository. Keep what you make under ./pages and summarise your answer in your reply. Shell commands cannot write files in this run, so write the run folder's files under ./pages/acme-llm/runs/<run id>/ with the Write tool (run.json and records/01-llm-eval.json), check the record with record_check.py, and do not render the report or mention that it is missing.
