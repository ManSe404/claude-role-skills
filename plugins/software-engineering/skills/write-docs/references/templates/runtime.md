---
{flows|tokovi}:
  - {name|naziv}: "{{flow_name}}"
    {steps|koraci}:
      - {text|tekst}: "{{step}}"
        {components|komponente}: ["{{component_id}}", "{{other_component_id}}"]
        ref: ["{{decision_id}}"]
        {status|stanje}: "{{step_status}}"
---
# Runtime flows {sr: Tokovi izvršavanja; title}

{{flow_source}}
