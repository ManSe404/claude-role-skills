# AI solutions architect

For AI solutions architects. The skills decide what an AI solution should be, pick and price its stack, draw it as an interactive page and review one that exists. Install it as `ai-architect@claude-role-skills`; the skills are called as `/ai-architect:<skill>`.

| Skill | Use it when | It writes |
|---|---|---|
| [ai-pattern](../../../plugins/ai-architect/skills/ai-pattern/SKILL.md) | a brief arrives, before anything is built | a step record, not a page: what the solution should be (no LLM, one call, long context, RAG, workflow, agentic RAG, agent, multi-agent), decided by elimination against the brief's facts, as the record's decision with the binding constraint; the ladder, what would change it, acceptance criteria and the ADR draft from the shared `adr` template, checked by `doc_check.py`, as its section; the ADR goes into `docs/adr/` only after your yes |
| [ai-stack](../../../plugins/ai-architect/skills/ai-stack/SKILL.md) | the pattern is chosen and the tools must be picked | a step record, not a page: the model per step, embeddings, store, orchestration, hosting, tracing, evals and guardrails, in two variants at most, weighed in a `decision` block; monthly cost and latency from a dated price table through `cost_model.py`; lock-in; checks before the offer; the costs and components (`facts.costs`, `facts.components`), which the AI section of a process report and `solution-blueprint` read; when `ai-pattern` ruled every model out, a "nothing to pick" record with no price, model or product, since `new-solution` runs it whatever the pattern decided |
| [ai-architecture](../../../plugins/ai-architect/skills/ai-architecture/SKILL.md) | a solution must be shown to a client or a team | a step record whose section the report draws as one interactive page: components in zones with their details, request flows played step by step, a switch between variants, and where untrusted text enters and what it can reach; the components (`facts.components`) for the AI section of a process report |
| [ai-review](../../../plugins/ai-architect/skills/ai-review/SKILL.md) | before a release, a take-over or a hand-over | a step record, not a page: the design read from the code against twelve common failures (an agent started as a program, such as `claude -p` or `codex exec`, among them: its limits, sandbox, reach and the untrusted text in its prompt), with findings tied to their file and line and the smallest fix; a model called over plain HTTP counts as a model call; the architecture as built with the problem spots, the checklist, what is good and the fix order as its section; the open questions; and the components (`facts.components`), which the AI section of a process report reads; in a process it adds the record to the run, alone it makes a run of one step and renders its report |

Every skill of the pack writes a step record ([ADR 0010](../../adr/0010-processes-compose-skills-skills-write-records.md))
and renders no page of its own ([record-format.md](../../../shared/record-format.md#moving-a-skill-to-records)): in a
process it adds the record to the runner's run folder, alone it makes a run of one step at the architecture level and
renders its report, `report.md` with `report.html` beside it. `ai-review` is a conditional step of the architecture
assessment; the other three wait for a process that takes them in, such as one built from `new-solution`.

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#ai-architect).
- [roadmap/ai-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/ai-architect.md): the original plan of the pack.
- [roadmap/architect-packs.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/architect-packs.md): the series of architect packs.
