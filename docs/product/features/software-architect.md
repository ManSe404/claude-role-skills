# Software architect

For software architects. The skills decide what shape a system should have, draw it in C4 from a brief or from the code, review a design before it is built, and plan the way to a target in safe steps. Install it as `software-architect@claude-role-skills`; the skills are called as `/software-architect:<skill>`.

| Skill | Use it when | It writes |
|---|---|---|
| [arch-style](../../../plugins/software-architect/skills/arch-style/SKILL.md) | a brief arrives or someone proposes microservices | what shape the system should have (one deployable, modular monolith, serverless, a few services, an event backbone, microservices), decided by elimination, with fitness rules and an ADR draft from the shared `adr` template |
| [arch-c4](../../../plugins/software-architect/skills/arch-c4/SKILL.md) | a system must be drawn and explained | a step record, not a page: context, containers and components as boxes inside boxes, with zoom between levels and requests traced hop by hop, which the report of its run draws; the context, container and flow diagrams in Mermaid by the diagram conventions, checked by `doc_check.py` and written to `docs/diagrams/` after the yes; where a change is most likely to hurt as findings with their file and line; in a process it adds the record to the run, alone it makes a run of one step and renders its report |
| [arch-review](../../../plugins/software-architect/skills/arch-review/SKILL.md) | a design document, proposal or set of ADRs must be reviewed before it is approved or built | waiting chains checked against their latency goals, data written by two parts, promises with no mechanism, goals without numbers, dependencies with no failure plan, documents that contradict each other, open decisions; each shown from the documents, with what to decide first |
| [arch-evolve](../../../plugins/software-architect/skills/arch-evolve/SKILL.md) | a system must move to a new structure | steps that each leave the system working, with how each is verified and undone, and where to stop |

`arch-review` reads documents, not code. The structure of code that exists (cycles, layer breaks, hidden coupling) is
part of `code-audit`.

Every skill of the pack writes a step record and no page of its own
([ADR 0010](../../adr/0010-processes-compose-skills-skills-write-records.md),
[record-format.md](../../../shared/record-format.md#moving-a-skill-to-records)): its section of a report (`decision`
for `arch-style` and `arch-evolve`, `map` for `arch-c4`, `review` for `arch-review`), the findings tied to their file
or document and line, the decisions with the place of their ADR draft, the open questions, and the parts of the
system as `facts.components`, which the Services section of a process report reads. The documents a repository keeps
travel in the record whole and reach the repository only after the yes: the Mermaid diagrams of `arch-c4` and the
ADR drafts of `arch-style` and `arch-evolve`, each checked by `doc_check.py` against its template. In a process a
skill adds its record to the run; alone it makes a run of one step at the architecture level and renders its report,
a page beside the Markdown. `arch-c4` is a step of the architecture assessment. The module graph that `arch-c4` and
`arch-evolve` measure with `code_graph.py` follows the JavaScript and TypeScript path aliases a repository declares
(`js_aliases.py`).

The C4 verdict identifies the views the architect drew in the record and distinguishes them from existing diagrams
that were only checked.

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#software-architect).
- [roadmap/software-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/software-architect.md): the plan of the pack.
- [roadmap/code-audit.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/code-audit.md): why arch-review reviews designs only.
- [roadmap/architect-packs.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/architect-packs.md): the series of architect packs.
