# {{System}}: containers {title}

<!-- guide: C4 level 2 drawn as a Mermaid flowchart: every deployable and every store, one subgraph per trust zone. Same id, label, arrow and status rules as the context diagram. -->

## Question {sr: Pitanje}

{{The one question this diagram answers, for example: which deployables and stores make up the system and how do they talk?}}

## Diagram {sr: Dijagram}

```mermaid
flowchart LR
  usr_{{person}}["{{Person or role}}"]
  subgraph zone_app["{{Trust zone or deployable boundary}}"]
    svc_{{api}}["{{API}}<br/>{{technology}}"]
    job_{{worker}}["{{Worker}}<br/>{{technology}}"]
  end
  db_{{main}}[("{{Database}}<br/>{{technology}}")]
  q_{{jobs}}[["{{Queue}}<br/>{{technology}}"]]
  usr_{{person}} -->|"{{uses, HTTPS}}"| svc_{{api}}
  svc_{{api}} -->|"{{reads and writes, SQL}}"| db_{{main}}
  svc_{{api}} -->|"{{publishes, AMQP}}"| q_{{jobs}}
  q_{{jobs}} -->|"{{delivers, AMQP}}"| job_{{worker}}
  classDef shipped fill:#221a0f,stroke:#8ae0a3,stroke-width:2px,color:#f7f0e3
  classDef partial fill:#221a0f,stroke:#ff8f45,stroke-width:2px,color:#f7f0e3
  classDef planned fill:#221a0f,stroke:#6cb4ff,stroke-width:2px,stroke-dasharray:4 3,color:#f7f0e3
  classDef broken fill:#221a0f,stroke:#ff7b6e,stroke-width:2px,color:#f7f0e3
  class svc_{{api}},db_{{main}} shipped
  class job_{{worker}},q_{{jobs}} planned
```

## Notes {sr: Napomene; optional}

{{Notes}}
