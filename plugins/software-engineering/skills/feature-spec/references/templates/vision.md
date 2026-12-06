---
{version|verzija}: "{{version}}"
{date|datum}: "{{facts_date}}"
{outcome|ishod}:
  id: "{{outcome_id}}"
  {text|tekst}: "{{outcome}}"
  {metric|metrika}: "{{metric}}"
  {baseline|polazno}: {{baseline}}
  {today|danas}: {{today}}
  {target|cilj}: {{target}}
  {unit|jedinica}: "{{unit}}"
{problems|problemi}:
  - id: "{{problem_id}}"
    {kind|vrsta}: problem
    {text|tekst}: "{{problem}}"
    {evidence|dokaz}: "{{source}}"
{quality_goals|ciljevi_kvaliteta}:
  - id: "{{goal_id}}"
    {name|naziv}: "{{goal}}"
    {target|cilj}: "{{quality_target}}"
    scenario: "{{scenario}}"
    {status|stanje}: {not measured|nije mereno}
{constraints|ogranicenja}:
  - id: "{{constraint_id}}"
    {text|tekst}: "{{constraint}}"
{non_goals|ne_ciljevi}: ["{{non_goal}}"]
{open_questions|otvorena_pitanja}:
  - id: "{{question_id}}"
    {text|tekst}: "{{question}}"
    {owner|ko}: "{{owner}}"
{solutions|resenja}:
  - problem: "{{problem_id}}"
    {name|naziv}: "{{solution}}"
    {status|stanje}: "{{solution_status}}"
    {components|komponente}: ["{{component_id}}"]
    {decisions|odluke}: []
---
# Vision {sr: Vizija; title}

<!-- guide: Keep sourced fields only. Record an unknown measure as an open question with an owner. -->
## Context {sr: Kontekst}

{{context}}

## Stakeholders {sr: Zainteresovane strane}

{{stakeholders}}
