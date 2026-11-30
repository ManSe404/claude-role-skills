# {{System}}: {{flow name}} {title}

<!-- guide: One flow that matters, step by step, as a Mermaid flowchart. The file is diagrams/flow-<flow>.md. Same id, label, arrow and status rules as the context diagram; number the arrows in the order they happen. -->

## Question {sr: Pitanje}

{{The one question this diagram answers, for example: what happens between a question and its answer?}}

## Diagram {sr: Dijagram}

```mermaid
flowchart LR
  usr_{{person}}["{{Person or role}}"]
  svc_{{api}}["{{API}}<br/>{{technology}}"]
  db_{{store}}[("{{Store}}<br/>{{technology}}")]
  usr_{{person}} -->|"{{1. asks, HTTPS}}"| svc_{{api}}
  svc_{{api}} -->|"{{2. reads, SQL}}"| db_{{store}}
  svc_{{api}} -->|"{{3. answers, HTTPS}}"| usr_{{person}}
  classDef shipped fill:#221a0f,stroke:#8ae0a3,stroke-width:2px,color:#f7f0e3
  classDef partial fill:#221a0f,stroke:#ff8f45,stroke-width:2px,color:#f7f0e3
  classDef planned fill:#221a0f,stroke:#6cb4ff,stroke-width:2px,stroke-dasharray:4 3,color:#f7f0e3
  classDef broken fill:#221a0f,stroke:#ff7b6e,stroke-width:2px,color:#f7f0e3
```

## Notes {sr: Napomene; optional}

{{Notes}}
