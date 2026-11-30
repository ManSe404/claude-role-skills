# Data architect

For data architects. The skills decide what a data platform should be and size it, design the model with its grain and keys, map what exists from the code, and review it. Install it as `data-architect@claude-role-skills`; the skills are called as `/data-architect:<skill>`.

| Skill | Use it when | It writes |
|---|---|---|
| [data-platform](../../../plugins/data-architect/skills/data-platform/SKILL.md) | a brief or a list of sources arrives, before anything is built | a step record, not a page: what the platform should be (reports on the source, one database, a warehouse, a lakehouse, a streaming path, a mesh), decided by elimination, as the record's decision with the binding constraint; the sizing, the ladder, the platform drawn with where personal data goes, the layers and the ADR draft from the shared `adr` template, checked by `doc_check.py`, as its section; the ADR goes into `docs/adr/` only after your yes |
| [data-model](../../../plugins/data-architect/skills/data-model/SKILL.md) | a subject area must be modelled | a step record whose section the report draws: the approach, the grain of every fact checked against the data, keys, history, personal data, a clickable model and the DDL draft, which goes into the repository only after your yes; what the current models do with the data problems as findings |
| [data-map](../../../plugins/data-architect/skills/data-map/SKILL.md) | you inherit a data platform or must explain one | a step record whose section the report draws: layers, table lineage read from the code, owners, tables nobody reads, dynamic SQL, where personal data travels (`facts.data`, which the Data section of a process report reads) |
| [data-review](../../../plugins/data-architect/skills/data-review/SKILL.md) | before a release, a take-over or a hand-over | a step record, not a page: the models and loads against the common failures, with findings tied to their file and line, where they sit on the platform, what the samples show and the order of the fixes as its section, the open questions, and the personal data and where it goes (`facts.data`), which the Data section of a process report reads; in a process it adds the record to the run, alone it makes a run of one step and renders its report |

Every skill of the pack writes a step record ([ADR 0010](../../adr/0010-processes-compose-skills-skills-write-records.md))
and renders no page of its own ([record-format.md](../../../shared/record-format.md#moving-a-skill-to-records)): in a
process it adds the record to the runner's run folder, alone it makes a run of one step at the architecture level and
renders its report, `report.md` with `report.html` beside it. `data-review` is a conditional step of the architecture
assessment; the other three wait for a process that takes them in.

Prices are not part of this pack: it sizes a platform in GB and rows, and what it costs in a cloud is
`cloud-design` in the `cloud-architect` pack.

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#data-architect).
- [roadmap/data-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/data-architect.md): the plan of the pack, including the `facts` format.
- [roadmap/architect-packs.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/architect-packs.md): the series of architect packs.
