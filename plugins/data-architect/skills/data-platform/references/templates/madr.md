---
id: "{{decision_id}}"
{title|naslov}: "{{decision_title}}"
status: {draft|nacrt}
date: "{{decision_date}}"
{due|rok}: "{{due_date}}"
{level|nivo}: "{{decision_level}}"
repo: "{{repository}}"
{drivers|drajveri}: ["{{goal_id}}"]
{components|komponente}: ["{{component_id}}"]
{implements|realizuje}: []
{supersedes|zamenjuje}: []
{decision_makers|decision-makers}: ["{{owner}}"]
consulted: []
informed: []
{impact|uticaj}:
  {removes|uklanja}: []
  {adds|dodaje}: []
  {new_components|nove_komponente}: []
{options|opcije}:
  - {name|naziv}: "{{option}}"
    {scores|ocene}:
      "{{goal_id}}": ["{{grade}}", "{{reason}}"]
    {verdict|ocena}: "{{verdict}}"
---
# Architecture decision {sr: Arhitektonska odluka; title}

## Context and problem {sr: Kontekst i problem}

{{context}}

## Decision outcome {sr: Ishod odluke}

{{decision}}

## Consequences {sr: Posledice}

{{consequences}}

## Y-statement {sr: Y-izjava}

<!-- guide: In this context, facing this need, we chose this option to achieve this quality, accepting this drawback. -->
{{y_statement}}
