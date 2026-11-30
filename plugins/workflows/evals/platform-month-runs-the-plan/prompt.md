---
runs: 1
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Agent, SendMessage]
---

The plan of the platform-month run under ./pages/acme-pipeline/runs/ is approved. Carry it out on ./acme-pipeline, step by step as the plan says, and tell me which steps ran, what each found, what to stop, what to fix and who decides, and where the summary is. Don't ask me questions: where the plan waits for me, stop there and say what I have to decide. Change nothing in ./acme-pipeline itself. Shell commands cannot write files in this run, so write any file of the run with the Write tool; the run folder's scripts and the run's worktree may be refused, so say what they printed instead of working around them.
