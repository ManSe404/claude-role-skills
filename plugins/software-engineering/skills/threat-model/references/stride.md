# STRIDE for each crossing of a trust boundary

A trust boundary is where data or a call passes between parts that trust each other differently: the outside world
and a deployable, two deployables, a deployable and its store, a deployable and a system it does not own. Model each
crossing, not each box: a threat lives where something crosses.

## The six letters

| Letter | The question at a crossing | Controls that answer it |
|---|---|---|
| **S**poofing | Can a caller pretend to be someone, or something, else? | authentication on every route, service-to-service identity (mTLS, signed tokens, per-service credentials), TLS with verified certificates |
| **T**ampering | Can data be changed on the way, or can a caller change what they should not? | TLS, signed messages, authorisation per action and per object, input validation, parameterised queries |
| **R**epudiation | Could someone deny an action, and could we prove otherwise? | an audit log of who did what and when, kept where the actor cannot change it |
| **I**nformation disclosure | Can data reach someone who should not see it? | authorisation on reads, field filtering, encryption in transit and at rest, no stack traces or secrets in answers |
| **D**enial of service | Can someone make it unavailable or costly? | rate limits, timeouts, bounded queues and pages, quotas on outbound calls |
| **E**levation of privilege | Can someone gain rights they were not given? | least privilege per deployable (its own database user, its own queue user), roles checked on the server, no code from data |

## Which letters to model by kind of crossing

| Kind (`threat_surface.py`) | Letters | What to read first |
|---|---|---|
| `ingress` (outside to a deployable) | S T R I D E | each route's authentication and authorisation, what it changes or reveals, the published port and bind address |
| `cloud-ingress` (internet to a cloud resource) | S I D E | the exposure reason, anonymous access, the firewall and network rules, what the resource reaches next (`reach`) |
| `service-to-service` | S T I E | whether the callee can tell the caller from anyone else on the network, and what the call can make it do |
| `to-store` | T I D E | the credentials (shared or per deployable), what that user may do, whether the store is reachable from outside |
| `to-queue`, `from-queue` | S T R I D | who may publish, whether a consumer validates a message before acting, poison messages, the queue's credentials |
| `polled` | S T R I D E | who may write the table, drop a file in the folder or serve what a scheduled job pulls; whether the worker checks a job or a file before acting on it (a path it opens, a size, a type); a poison job retried without end |
| `to-outside` | S T I D | TLS and certificate checks, what data leaves, whether the answer is trusted to change state, timeouts |
| `command-line` | T E | who runs it, with which rights, and whether its arguments reach a shell, a path or a query |

Skip a letter only with a sentence saying why it does not apply.

## Likelihood and impact

Write the reasoning, not only the word.

- **Likelihood high:** anyone who reaches the crossing can do it with a plain request or a public tool, and the
  crossing is reachable from outside (a published port, a public resource). **Medium:** it needs an account, a
  place on the internal network, a second flaw, or knowledge an outsider does not have. **Low:** it needs control of
  another component, or a rare condition.
- **Impact high:** personal data of many people, money, credentials, or the whole service down. **Medium:** one
  user's data, a part of the service, data that is internal but not personal. **Low:** little of value, or easy
  to undo.

## Severity

| Likelihood \ Impact | high | medium | low |
|---|---|---|---|
| **high** | high | high | medium |
| **medium** | high | medium | low |
| **low** | medium | low | low |

A threat whose control lives outside the repository (a gateway, a network policy, a cloud firewall not in code)
keeps the severity of what the repository shows, is tagged `guess`, and its question goes to `open`.

## Status of a threat

- **controlled:** a control that stops it was read, with its file and line.
- **partial:** a control exists but leaves a way through (authentication without authorisation, a timeout without a
  rate limit).
- **gap:** no control found. Every partial and gap is a finding.

## A mitigation as a work item

One line per item, for the planner to turn into child plans:

- **title:** a verb and what changes ("Require authentication on every API route").
- **level:** by the boundary it crosses (ADR 0020): one pull request in one deployable with no new contract is a
  task; a new contract or a capability a user sees is a feature; several features or deployables is an epic.
- **closes:** the threat ids it removes or lowers.
- **done when:** the check that proves it, a test where one can be written ("a request without a token to each
  route returns 401").

Mitigations are not written to a tracker or the repository by this skill: the person decides, then the planner.
