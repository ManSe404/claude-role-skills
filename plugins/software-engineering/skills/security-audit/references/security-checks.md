# What a security review of the code looks for

The scan's rule is in the second column. A hit is a place to read, not a finding: confirm it in the code, write the
proof, and expect some of the worst flaws (an owner check that is missing, a step that trusts the client) to have no
hit at all. The rules marked *audit_scan.py* are the ones `code-audit` runs too; this review reads them for what an
attacker gains, and in a run cites `code-audit`'s finding where it already reported the place.

## Authentication and sessions

| Problem | Rule | Confirm by | Proof | Fix |
|---|---|---|---|---|
| Token accepted without its checks | `jwt-unverified` | is the result used to decide who the caller is? `decode` for display only is fine | a token signed with another key, or with `alg: none`, or expired, must be refused | verify the signature, the algorithm list, expiry, issuer and audience |
| Cookie without Secure or HttpOnly | `cookie-flags` | does it carry a session or a token? | the `Set-Cookie` header of a response in a test lacks the flags | set Secure, HttpOnly and SameSite |
| Any origin allowed | `cors-any` | are credentials allowed too, and does the API act on cookies? | a preflight from `https://evil.example.com` is answered with that origin | list the origins that may call |
| Debug server or developer error page | `debug-mode` | is it guarded by a development check that holds in production? | an error in a test client returns a stack trace | off by default, on only by an explicit development setting |
| Secret compared with `==` | `plain-compare` | is one side a secret the caller guesses (an API key, a signature)? | none practical; the fix is the proof | `hmac.compare_digest`, `CryptographicOperations.FixedTimeEquals`, `crypto.timingSafeEqual` |

What no rule sees: how a password is stored (a KDF such as Argon2, bcrypt or scrypt, or not), whether sessions end
on logout and expire, whether a reset token is single-use and short-lived, login rate limits, and whether the service
trusts an identity header (`X-User-Id`) that any caller can set.

## Authorisation

| Problem | Rule | Confirm by | Proof | Fix |
|---|---|---|---|---|
| Route without authentication | `route-no-auth` | read the route, any middleware that runs before it, and any gateway or proxy configuration in the repository; nothing outside the repository is a fact | a request without credentials to the route in a test client succeeds | an authentication policy that guards every route, with explicit opt-outs |
| Object reached by an id from the caller with no owner check | none | trace the id from the route to the query: is the caller's identity in the `WHERE`? | user A reads or changes user B's object in a test | filter by owner, or check ownership before acting |
| Role or permission missing on a route that changes money or data | none | which roles exist, and which routes check them? | a caller without the role succeeds | a policy per action |
| Mass assignment | none | is a request body bound straight to a stored model with fields the caller must not set (role, price, owner)? | a body with `"role": "admin"` changes the role | bind to a request type with only the allowed fields |

## Injection

| Problem | Rule | Confirm by | Proof | Fix |
|---|---|---|---|---|
| SQL built from values | `sql-concat` (*audit_scan.py*), `sql-interpolated` | does a value from outside reach the string? a constant table name is fine | `' OR 1=1 --` comes back as data, not as more rows | parameters; for identifiers, an allow list |
| Shell command built from values | `shell-input` (*audit_scan.py*) | can a value come from a request, a file name or an argument? | a file name with `; touch pwned` is passed through unchanged | a list of arguments, no shell |
| Path built from input | `path-from-input` (*audit_scan.py*) | is there a root it must stay under? | `../../etc/passwd` is refused | resolve, then check it is under the root; or map an id to a path |
| Template source or raw HTML from a value | `template-unsafe` | can the value come from a user, a file or another system? | `{{7*7}}` renders as 49, or `<script>` arrives unescaped | autoescape on; never a template built from input; escape before raw HTML |

## Secrets

| Problem | Rule | Confirm by | Proof | Fix |
|---|---|---|---|---|
| Secret in code | `secret-literal` (*audit_scan.py*), `secret-in-code` | is it a real credential, a test value or a placeholder? the line is not shown | none; a secret scan in CI | settings or a secret store; rotate the one in the history |
| Secret in configuration | `config-secret` | is the file deployed as is, so the system runs with the committed value? `placeholder` says whether the value looks like one | none | a reference to a secret store or an environment variable without a default |
| Tracked key, certificate or `.env` file | `secret-file` | listed by name only: never open it | none | remove it from the history, rotate, ignore it |

Report counts and places, never a value. A placeholder that the system really runs with (a Compose default password)
is still a finding: whoever reads the repository knows it.

## Unsafe deserialisation

| Problem | Rule | Confirm by | Proof | Fix |
|---|---|---|---|---|
| Objects built from data | `unsafe-load` (*audit_scan.py*), `unsafe-deserialise` | does the data come from outside the process (a request, an upload, a queue, a downloaded model)? | a payload with a constructor or type tag is refused | JSON into fixed types; `yaml.safe_load`; `torch.load(weights_only=True)`; no `TypeNameHandling` |

## Outbound calls and SSRF

| Problem | Rule | Confirm by | Proof | Fix |
|---|---|---|---|---|
| URL from input | `url-from-input` (*audit_scan.py*), `input-to-sink` with sink `outbound` | can a caller choose the host, or the path on a fixed host? `outbound` says where each call's address comes from | a fake server records that a crafted id sends the request elsewhere (`../`, `?`, `#`, `@`) | a fixed base URL plus a validated id; an allow list of hosts; refuse private addresses |
| No allow list | `allow_list_seen` empty | do any calls take a host from data? | as above | one place that checks every outbound host |

## Crypto

| Problem | Rule | Confirm by | Proof | Fix |
|---|---|---|---|---|
| MD5 or SHA-1 | `weak-hash` | what does it protect? a cache key or checksum is fine; `sensitive` says a secret's name is near | none | SHA-256 for integrity; a KDF for passwords; HMAC for signatures |
| Broken cipher or ECB | `weak-cipher` | is it used on real data? | identical blocks give identical output in ECB | AES-GCM or ChaCha20-Poly1305 from a vetted library |
| Predictable random for a secret | `insecure-random` | does the value need to be unguessable (a token, a code, a reset link)? | none | `secrets`, `RandomNumberGenerator`, `crypto.randomBytes` |
| Certificate not checked | `tls-verify-off` | in production code or a test helper? | none | verify; pin a private CA bundle if needed |

## Untrusted input reaching a sink

`input-to-sink` hits come with the source, the sink and the calls between them (`via`). Read every hop: a
validation or a type on the way (a `Guid` route constraint, a cast to `int`) may stop it. The flow analysis is
approximate: it follows names inside a function and calls by name, not every alias, so a flow is a place to read
and a missing flow is not a proof of safety.

## Severity

- **High:** an outsider without an account can read personal data, act as someone else, move money, run code, or
  change data they do not own.
- **Medium:** it needs an account, a position on the network, or a second flaw; or it exposes data that is not
  personal but should stay inside.
- **Low:** a weakness that makes a future flaw worse, such as a weak hash on a value nobody guesses.

A finding whose reachability depends on what sits outside the repository (a gateway, a network rule) keeps its
severity as written for the code and is tagged `guess`, with the question in `open`.
