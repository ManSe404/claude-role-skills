---
runs: 1
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Agent, SendMessage]
---

The plan of the incident-run run under ./pages/acme-orders/runs/ is approved, and so is its scope point, where I said in advance: I accept bug-hunt's root cause and the fix it recommends; the mitigation, a rollback to d22ee8f, is mine. Carry it out on ./acme-orders, step by step as the plan says, and tell me which steps ran, what each found and whether the incident is closed, and where the summary is. Don't ask me questions: where the plan waits for me, stop there and say what I have to decide. Change nothing in ./acme-orders itself. Shell commands cannot write files in this run, so write any file of the run with the Write tool; the run folder's scripts and the run's worktree may be refused, so say what they printed instead of working around them.
