# Solutions architect

A small pack on top of the four specialist architect packs (`ai-architect`, `data-architect`, `software-architect`, `cloud-architect`) that owns the whole solution: `solution-brief` frames a client brief once and sends the right specialists with shared facts, and `solution-blueprint` joins their step records into one solution and names what contradicts. Each writes one step record, which the report of its run draws. Install it as `solutions-architect@claude-role-skills`; the skills are called as `/solutions-architect:<skill>`.

| Skill | Use it when | It writes |
|---|---|---|
| [solution-brief](../../../plugins/solutions-architect/skills/solution-brief/SKILL.md) | a client brief arrives that may cross several areas, before any specialist runs | a step record (section template `report`): the brief framed once, which areas and specialists are needed and in which order, why any is not needed, the exact calls to run next with the shared facts each must use; the planning step of the `new-solution` process |
| [solution-blueprint](../../../plugins/solutions-architect/skills/solution-blueprint/SKILL.md) | the specialists' records (or older pages) exist and must become one solution | a step record (section template `map`): the whole solution drawn as one picture, one list of decisions with where each came from, one cost summary per cloud or variant, every conflict between the specialists as a finding with the side recommended, what nobody covered, what to do first |

Without this pack, specialist pages contradict each other unnoticed: a model in one region and the data in another, each page with its own cost total and nothing adding them up. Joining the pages and naming the conflicts is all it does: it never redoes a specialist's work and never recomputes a specialist's number. `join_facts.py` lists where the pages disagree, as places to read, and Claude reads them and recommends a side. Every specialist writes a step record, not a page: the script reads the records in the pages folder's runs, whose `facts` keep the page shape, with the record's decisions and open items, and older pages beside them; given one run folder, it reads that run's records alone, which is how the `new-solution` process joins its own steps. Costs are grouped per currency and never added across currencies. Installing the pack installs the four specialist packs, because they come from the same marketplace.

Both skills write step records ("Moving a skill to records" in `shared/record-format.md`). Run alone, each makes an
architecture-level run and returns the record and `summary.md`. A requested report is Markdown. You can also ask for the HTML page.
The brief gives the Markdown path first. In the `new-solution` process `solution-brief` is the planning step (ADR 0015): its `facts.areas` say
which areas the brief needs (AI, data, software, cloud), and `process_check.py plan --record` drafts the specialist
steps from them. The brief records each stated requirement with its source and names the selected areas and
specialists in its verdict. Each hard constraint has a stable ID, its exact wording and source in `facts.requirements`,
marked `hard: true`. The blueprint gives each ID one Hard constraints row with the specialist decision and record or
the gap, and totals the met, open and conflicting rows in its verdict.
The blueprint verdict explains which choices fit or conflict and why, then names the decision that meets each
fully covered requirement. Each outstanding requirement gets its own open item with its
scope, the missing evidence or decision and its owner. For placement rules the blueprint checks each chosen region
and identifies any unknown location. Before adding the record, the author uses `join_facts.py --review-blueprint`
with the original inputs and saved record to compare the brief and the conflict findings with the verdict and open
items the runner can use. The review also checks each hard constraint ID and its wording against the saved table.
The reviews check the joined design.

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#solutions-architect).
- [roadmap/solutions-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/solutions-architect.md): the plan of the pack.
- [roadmap/architect-packs.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/architect-packs.md): the series of architect packs.
