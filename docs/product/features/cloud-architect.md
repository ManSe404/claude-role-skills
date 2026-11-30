# Cloud architect

For cloud architects. The skills draw the cloud infrastructure that exists from code in a repository with no login or from a read-only export, compare a brief across options with real prices, and review it against the provider's Well-Architected pillars. Install it as `cloud-architect@claude-role-skills`; the skills are called as `/cloud-architect:<skill>`.

| Skill | Use it when | It writes |
|---|---|---|
| [cloud-map](../../../plugins/cloud-architect/skills/cloud-map/SKILL.md) | you inherit cloud infrastructure or must explain it, from code with no login or a saved export | the estate as boxes inside boxes, request flows, what the internet can reach and what stops it, what is in code but not deployed and deployed but not in code |
| [cloud-design](../../../plugins/cloud-architect/skills/cloud-design/SKILL.md) | a brief arrives, before a platform is picked | compute, data, network, region and availability, decided by elimination; up to two variants or two clouds costed from the provider's price list, each price with its date and source; an ADR draft from the shared `adr` template |
| [cloud-review](../../../plugins/cloud-architect/skills/cloud-review/SKILL.md) | before a release, an audit or a take-over of infrastructure | a step record, not a page: problems tied to file:line or to a resource of the export, checked against the provider's Well-Architected pillars, as findings; the drawing with the problem spots marked, the findings by pillar and what to fix first as its section; the open questions; and the components and regions (`facts`), which the Cloud section of a process report reads; in a process it adds the record to the run, alone it makes a run of one step and renders its report |

One brief compared across clouds with real prices, drawn and reviewed the same way, from code in a repository with no cloud login. Azure, AWS and Google Cloud are here; a provider is one pair of files in `shared/cloud/`. These skills do not deploy and do not write production infrastructure code. They read Terraform (`azurerm_*`, `aws_*`, `google_*`), Bicep, ARM and CloudFormation (JSON and YAML), and an export from each provider's read-only listing (`az resource list`, the AWS tagging API or AWS Config, the Google Cloud asset inventory). They make no cloud call of their own apart from the price lists, which are opt-in with a timeout, and never bundle a vendor's icons: boxes carry their kind in text.

Google Cloud's price list, the Cloud Billing Catalog API, is the one that needs a key: `cloud_prices.py --online` reads it from `GOOGLE_CLOUD_PRICING_API_KEY` ([configuration](../../reference/configuration.md)), sends it only in a header and never prints it. Without the key a Google Cloud item says why it has no price, and the design is costed from a saved table instead; an online run returns the rows it used as a dated table to save for that. Deployment Manager is not read: it reached end of support in 2026, and its successor runs Terraform.

Every skill of the pack writes a step record and no page of its own
([ADR 0010](../../adr/0010-processes-compose-skills-skills-write-records.md),
[record-format.md](../../../shared/record-format.md#moving-a-skill-to-records)): its section of a report (`map` for
`cloud-map`, `decision` for `cloud-design`, `review` for `cloud-review`), the findings tied to file:line or to a
resource of the export, the open questions, and the components, regions and dated costs (`facts`), which the Cloud
section of a process report reads. `cloud-map` keeps its drawing of nested boxes, with the flows and the reach, as a
block of its section, and `cloud-design` its ADR draft whole, checked by `doc_check.py` and written into the
repository only after the yes. In a process a skill adds its record to the run; alone it makes a run of one step at
the architecture level and renders its report, a page beside the Markdown. `cloud-review` is a conditional step of
the architecture assessment.

## More

- Each skill's scripts, shared copies and guard: [reference/skills.md](../../reference/skills.md#cloud-architect).
- [roadmap/cloud-architect.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/cloud-architect.md): the plan of the pack, Azure and AWS; Google Cloud followed as roadmap phase 5.
- [roadmap/architect-packs.md](https://github.com/ManSe404/claude-role-skills/blob/b1f3804/docs/roadmap/architect-packs.md): the series of architect packs.
