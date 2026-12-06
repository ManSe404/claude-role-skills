# claude-role-skills: context

## Question

Who uses the skills, what do they run in, and which outside systems do they reach?

## Diagram

```mermaid
flowchart LR
  usr_person["Person using Claude Code<br/>engineer, architect, analyst or scientist"]
  usr_maintainer["Maintainer of this repository"]
  subgraph machine["The person's machine"]
    ext_claude_code["Claude Code<br/>CLI or desktop app"]
    subgraph sys["claude-role-skills"]
      svc_packs["Ten packs, 52 skills<br/>SKILL.md, Python 3.11 scripts, guard hook"]
    end
    st_work[("The person's repository or data<br/>code, git history, logs, data files")]
    st_pages[("Pages folder<br/>CLAUDE_PAGES_DIR")]
  end
  ext_github["GitHub<br/>the marketplace repository"]
  mdl_claude["Claude<br/>the model the session runs"]
  ext_registries["OSV and package registries<br/>HTTPS"]
  ext_prices["Azure, AWS and Google Cloud price lists<br/>HTTPS"]
  ext_tracker["GitHub issues or Azure DevOps<br/>the work tracker"]
  usr_person -->|"asks, or calls /PACK:SKILL"| ext_claude_code
  ext_claude_code -->|"adds the marketplace and installs packs, git over HTTPS"| ext_github
  ext_claude_code -->|"loads SKILL.md and the hook, runs the scripts, python3"| svc_packs
  ext_claude_code -->|"sends the skill and what it reads, HTTPS"| mdl_claude
  svc_packs -->|"reads, read-only files and git"| st_work
  svc_packs -->|"writes records, Markdown reports and requested HTML pages"| st_pages
  usr_person -->|"opens and sends on, browser"| st_pages
  svc_packs -.->|"opt-in --online, the guard asks, HTTPS"| ext_registries
  svc_packs -.->|"opt-in --online, the guard asks, HTTPS"| ext_prices
  svc_packs -.->|"writes an approved plan of work items, gh or az"| ext_tracker
  usr_maintainer -->|"pushes branches and pull requests, git"| ext_github
  usr_maintainer -->|"runs evals and the selection check, claude CLI"| ext_claude_code
  classDef shipped fill:#221a0f,stroke:#8ae0a3,stroke-width:2px,color:#f7f0e3
  classDef partial fill:#221a0f,stroke:#ff8f45,stroke-width:2px,color:#f7f0e3
  classDef planned fill:#221a0f,stroke:#6cb4ff,stroke-width:2px,stroke-dasharray:4 3,color:#f7f0e3
  classDef broken fill:#221a0f,stroke:#ff7b6e,stroke-width:2px,color:#f7f0e3
  class svc_packs shipped
  class ext_tracker partial
```

## Notes

- Nothing in the repository runs as a service. The scripts run on the person's machine with `python3` and the
  standard library; the skills themselves call no model, Claude Code does.
- The only outbound calls of the scripts are opt-in: `--online` in
  `plugins/software-engineering/skills/dependency-audit/scripts/deps.py` (OSV, PyPI, npm, NuGet) and in
  `shared/cloud_prices.py` (the endpoints in `shared/cloud/PROVIDER.json`). Every one has a timeout, and the guard asks
  before any of them during the skill's turn. Google Cloud's price list also needs an API key from
  `GOOGLE_CLOUD_PRICING_API_KEY`; without it nothing is called.
- The tracker writer, `shared/tracker.py`, exists and is tested against fake `gh` and `az`; `ticket-split` writes the
  plans it reads and checks them with it, but no skill writes through it (`apply` is left to the person), so the
  tracker is partial ([ADR 0021](../adr/0021-the-tracker-writer.md)). It writes only a plan a person approved,
  and only when the profile's `tracker.write` is `approved`.
- The parts inside the repository are in the [container view](container.md); what is sent to the model is in
  [reference/ai.md](../reference/ai.md).
