# {{System}}: context {title}

<!-- guide: C4 level 1 drawn as a Mermaid flowchart. Ids are <kind>_<name> (usr_, svc_, db_, q_, st_, ext_, job_, mdl_); a label is the name, then the technology on a second line; every arrow says verb and protocol; status is a classDef. -->

## Question {sr: Pitanje}

{{The one question this diagram answers, for example: who uses the system and which outside systems does it talk to?}}

## Diagram {sr: Dijagram}

```mermaid
flowchart LR
  usr_{{person}}["{{Person or role}}"]
  subgraph sys["{{System}}"]
    svc_{{system}}["{{System}}<br/>{{technology}}"]
  end
  ext_{{outside}}["{{Outside system}}<br/>{{technology}}"]
  usr_{{person}} -->|"{{uses, HTTPS}}"| svc_{{system}}
  svc_{{system}} -->|"{{calls, HTTPS}}"| ext_{{outside}}
  classDef shipped fill:#221a0f,stroke:#8ae0a3,stroke-width:2px,color:#f7f0e3
  classDef partial fill:#221a0f,stroke:#ff8f45,stroke-width:2px,color:#f7f0e3
  classDef planned fill:#221a0f,stroke:#6cb4ff,stroke-width:2px,stroke-dasharray:4 3,color:#f7f0e3
  classDef broken fill:#221a0f,stroke:#ff7b6e,stroke-width:2px,color:#f7f0e3
  class svc_{{system}} shipped
```

## Notes {sr: Napomene; optional}

<!-- guide: What is a guess, what is out of the picture, and links to the container diagram and the ADRs. -->
{{Notes}}
