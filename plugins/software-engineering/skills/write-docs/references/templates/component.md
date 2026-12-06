---
id: "{{component_id}}"
{name|naziv}: "{{component_name}}"
{description|opis}: "{{responsibility}}"
{kind|vrsta}: "{{component_kind}}"
{zone|zona}: "{{zone}}"
{status|stanje}: "{{component_status}}"
{evidence|dokaz}: {code|kod}
{checked|provereno}: "{{commit_date}}"
repo: "{{repository}}"
{goals|ciljevi}: ["{{goal_id}}"]
{decisions|odluke}: ["{{decision_id}}"]
{links|veze}:
  - {to|ka}: "{{other_component_id}}"
    {what|sta}: "{{verb_and_protocol}}"
{personal_data|licni_podaci}:
  - {data|podatak}: "{{category_id}}"
    {retention|rok}: "{{retention}}"
    {status|stanje}: "{{retention_status}}"
{open|otvoreno}: ["{{question_id}}"]
---
# Component {sr: Komponenta; title}

## What it does {sr: Šta radi}

{{responsibility}}

## Where it runs {sr: Gde radi}

{{deployment}}

## Workflow {sr: Tok rada}

{{workflow}}

## Code {sr: Kod}

{{entry_point}}

## Runbook {sr: Operativno uputstvo}

{{operation}}
