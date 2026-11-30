#!/usr/bin/env python3
"""Find the places in a repository where a security review of the code should read first.

Usage: python3 security_scan.py REPO [--path SUBDIR] [--max-per-rule N]

A hit is a place to read, not a finding. The categories and their rules:

  auth             jwt-unverified (a token decoded without checking its signature, expiry or algorithm),
                   cookie-flags (a cookie set without Secure or HttpOnly), cors-any (any origin allowed),
                   debug-mode (a debug server or developer error page outside a development check),
                   plain-compare (a secret compared with == instead of a constant-time compare; not inside a
                   LINQ query lambda, which the database runs)
  injection        sql-concat, shell-input, path-from-input (audit_scan.py's rules, the same ones code-audit
                   runs), sql-interpolated (C# and JavaScript queries built by interpolation from a variable),
                   template-unsafe (template source from a value, autoescape off, raw HTML from a value)
  secrets          secret-literal (audit_scan.py), secret-in-code (C# and JavaScript literals under a secret's
                   name), config-secret (a literal under a secret's name, a password in a connection string or
                   credentials in a URL, in configuration, Compose and Dockerfiles; not the opening of a nested
                   section, not a name that points at a secret (`...Name`, `...Uri`, `...Ref`), not a connection
                   string with no credential in it), secret-file (a tracked key,
                   certificate, credentials or .env file, listed by name and never opened)
  deserialisation  unsafe-load (audit_scan.py), unsafe-deserialise (torch, joblib, numpy and pandas pickles,
                   Json.NET TypeNameHandling, the .NET formatters, node-serialize, vm)
  outbound         url-from-input (audit_scan.py); `outbound` lists every outbound HTTP call with whether its
                   address is a literal, a setting or built, and `allow_list_seen` where a host allow list appears
  crypto           weak-hash (MD5, SHA-1), weak-cipher (DES, 3DES, RC4, Blowfish, ECB), insecure-random (a
                   non-cryptographic random next to a token, password, key or code), tls-verify-off
  authorisation    route-no-auth: each route of entry_points.py with no sign of authentication
  input-to-sink    each flow of security_flows.py from untrusted input to a sink

A secret's value is never printed: secret hits show the name and the line, never the line itself, and every other
line shown has anything shaped like a credential replaced. Test files are counted, not scanned. `.env` files are never
opened. Read-only, standard library only, JSON on stdout; the git calls have a timeout.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_scan as audit
import entry_points
import security_flows as flows

FROM_AUDIT = {
    "sql-concat": "injection", "shell-input": "injection", "path-from-input": "injection",
    "secret-literal": "secrets", "unsafe-load": "deserialisation", "url-from-input": "outbound",
}  # fmt: skip
RULES = {
    "jwt-unverified": "auth", "cookie-flags": "auth", "cors-any": "auth", "debug-mode": "auth", "plain-compare": "auth",
    "sql-concat": "injection", "shell-input": "injection", "path-from-input": "injection",
    "sql-interpolated": "injection", "template-unsafe": "injection",
    "secret-literal": "secrets", "secret-in-code": "secrets", "config-secret": "secrets", "secret-file": "secrets",
    "unsafe-load": "deserialisation", "unsafe-deserialise": "deserialisation",
    "url-from-input": "outbound",
    "weak-hash": "crypto", "weak-cipher": "crypto", "insecure-random": "crypto", "tls-verify-off": "crypto",
    "route-no-auth": "authorisation",
    "input-to-sink": "input-to-sink",
}  # fmt: skip
CATEGORIES = ("auth", "injection", "secrets", "deserialisation", "outbound", "crypto", "authorisation", "input-to-sink")
SECRET_RULES = {"secret-literal", "secret-in-code", "config-secret", "secret-file"}
NOT_SHOWN = "(line not shown)"
SENSITIVE = re.compile(r"(?i)token|secret|passw|otp|nonce|salt|session|reset|api_?key|signing|pin\b|invite|voucher")
SECRET_KEY = re.compile(
    r"(?i)password|passwd|pwd|(?:^|[_.-])pass(?:$|[_.-])|secret|token|api[_-]?key|access[_-]?key|private[_-]?key"
    r"|client[_-]?secret|credential|conn(?:ection)?[_-]?str"
)
REFERENCE = re.compile(r"^(?:\$\{|\$\(|\{\{|<|%\(|env:|secretKeyRef|!Ref|!Sub|vault:|@Microsoft\.KeyVault)", re.I)
CONFIG_SUFFIXES = {".yml", ".yaml", ".json", ".toml", ".ini", ".cfg", ".conf", ".properties", ".xml", ".config"}
CONFIG_PAIR = re.compile(r"""^\s*-?\s*["']?([\w.-]+)["']?\s*[:=]\s*["']?([^"'#\n]*?)["']?\s*,?\s*$""")
# A key that names where a secret is or what it is called, not the secret itself.
SECRET_POINTER = re.compile(r"(?i)(?:name|names|ref|reference|uri|url|path|file|id|header|endpoint|variable)$")
CONN_KEY = re.compile(r"(?i)conn(?:ection)?[_-]?str")
CONN_CREDENTIAL = re.compile(
    r"(?i)\b(?:password|pwd|accountkey|sharedaccesskey|sharedaccesssignature|secret|token)\s*="
)
LINQ_LAMBDA = re.compile(r"\.(?:Where|Any|All|Count|First\w*|Single\w*|Last\w*|Exists)\s*\(\s*\(?\s*\w+\s*\)?\s*=>")
CONN_PASSWORD = re.compile(r"(?i)\b(password|pwd)\s*=\s*([^;\"'\s]+)")
URL_CREDENTIALS = re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@\"']+:([^@/\s\"']+)@", re.I)
SECRET_FILE = re.compile(
    r"(?i)(^|/)(\.env(\.[\w.-]+)?|id_(rsa|dsa|ecdsa|ed25519)|\.npmrc|\.pypirc|\.netrc|\.htpasswd|credentials(\.json)?"
    r"|service[-_]?account[\w.-]*\.json)$|\.(pem|key|p12|pfx|jks|keystore|ppk|tfstate)$"
)
TEMPLATE_FILES = {".html", ".htm", ".jinja", ".jinja2", ".j2", ".njk", ".hbs", ".ejs", ".cshtml", ".razor", ".vue"}
HTTP_CALL = re.compile(
    r"\bfetch\s*\(|\baxios(?:\.(?:get|post|put|patch|delete|request))?\s*\(|\bgot(?:\.\w+)?\s*\("
    r"|\b_?(?:http|client|api|rest)\w*\.(?:Get|Post|Put|Delete|Patch|Send|Get(?:String|Stream|ByteArray))Async\s*\("
    r"|\b_?(?:http|client|api|rest)\w*\.(?:(?:Post|Put)AsJson|GetFromJson)Async\w*\s*\(|\bWebRequest\.Create\s*\("
)
ALLOW_LIST = re.compile(r"(?i)allow(?:ed)?[_-]?(?:hosts?|list|domains|origins|urls)|allowlist|whitelist")
LITERAL_HOST = re.compile(r"""["'`]https?://([\w.-]+)""")
SETTING = re.compile(
    r"process\.env|Configuration\[|GetEnvironmentVariable|_options\.|Options\.|os\.environ|getenv|\b[A-Z][A-Z0-9_]{2,}\b"
)


def rx(*alternatives: str, flags: int = 0) -> re.Pattern[str]:
    """One pattern from alternatives, so each stays readable."""
    return re.compile("|".join(alternatives), flags)


# (rule, pattern, why) for C#, JavaScript and TypeScript lines
SHALLOW_RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("jwt-unverified",
     rx(r"\bjwt\.decode\s*\(", r"algorithms\s*:\s*\[[^\]]*['\"]none['\"]", r"ignoreExpiration\s*:\s*true",
        r"Validate(?:IssuerSigningKey|Lifetime|Issuer|Audience)\s*=\s*false", r"RequireSignedTokens\s*=\s*false"),
     "a token accepted without checking its signature, expiry, issuer or audience"),
    ("cookie-flags", rx(r"(?:secure|httpOnly|HttpOnly|Secure)\s*[:=]\s*false"),
     "a cookie that travels over plain HTTP or that page scripts can read"),
    ("cors-any",
     rx(r"\bcors\(\s*\)", r"origin\s*:\s*(?:['\"]\*['\"]|true)\b", r"AllowAnyOrigin\s*\(",
        r"SetIsOriginAllowed\s*\(\s*\w*\s*=>\s*true", r"Access-Control-Allow-Origin['\"]\s*,\s*['\"]\*"),
     "any site may call this API from a browser, with the user's cookies when credentials are allowed"),
    ("debug-mode", rx(r"\bUseDeveloperExceptionPage\s*\("),
     "stack traces and internals shown to whoever triggers an error, unless only in development"),
    ("plain-compare",
     rx(r"\b\w*(?:password|secret|token|signature|hmac|digest|apiKey|api_key)\w*\s*(?:===?|!==?)\s*"
        r"(?!null\b|undefined\b|''|\"\")\w", flags=re.I),
     "a secret compared with ==: the time it takes leaks how much matched; use a constant-time compare"),
    ("sql-interpolated",
     rx(r"\.(?:query|execute|raw|Query\w*|Execute\w*|FromSql\w*|SqlQuery\w*)\s*(?:<[^>()]*>)?\s*\(\s*"
        r"(?:\$@?\"[^\"]*\{[^}]+\}|`[^`]*\$\{|\"[^\"]*\"\s*\+\s*[a-z_]\w*)"),
     "SQL built from a variable: whatever it holds becomes part of the query; pass it as a parameter"),
    ("template-unsafe",
     rx(r"\.(?:innerHTML|outerHTML)\s*=\s*(?![\"'`][^\"'`$]*[\"'`]\s*;?$)", r"\binsertAdjacentHTML\s*\(",
        r"\bdocument\.write\s*\(", r"dangerouslySetInnerHTML", r"\bv-html=", r"\[innerHTML\]=",
        r"bypassSecurityTrust\w*\s*\(", r"\bHtml\.Raw\s*\(\s*(?![\"@])",
        r"\bnew\s+(?:HtmlString|MarkupString)\s*\(\s*(?![\"@])"),
     "markup from a value inserted without escaping: script in it runs in the user's browser"),
    ("unsafe-deserialise",
     rx(r"TypeNameHandling\.(?:All|Auto|Objects|Arrays)", r"\bNetDataContractSerializer\b", r"\bSoapFormatter\b",
        r"\bLosFormatter\b", r"\bObjectStateFormatter\b",
        r"new\s+JavaScriptSerializer\s*\(\s*new\s+SimpleTypeResolver",
        r"\bunserialize\s*\(", r"\bvm\.run(?:InNewContext|InThisContext|InContext)\s*\("),
     "objects or code built from data: a crafted payload runs code; use plain JSON into fixed types"),
    ("weak-hash",
     rx(r"createHash\(\s*['\"](?:md5|sha1)['\"]", r"\b(?:MD5|SHA1)\.Create\s*\(",
        r"new\s+(?:MD5|SHA1)CryptoServiceProvider",
        r"HashAlgorithm\.Create\(\s*\"(?:MD5|SHA1)\""),
     "MD5 and SHA-1 collide; fine for a checksum, never for passwords, signatures or tokens"),
    ("weak-cipher",
     rx(r"\bcreateCipher\s*\(", r"createCipheriv\(\s*['\"](?:des|des3|des-ede3|rc4|bf|aes-\d+-ecb)",
        r"\b(?:DES|TripleDES|RC2)\.Create\s*\(", r"new\s+(?:DES|TripleDES|RC2)CryptoServiceProvider",
        r"CipherMode\.ECB", flags=re.I),
     "a broken cipher or mode: the data can be read or changed without the key"),
    ("tls-verify-off",
     rx(r"rejectUnauthorized\s*:\s*false", r"NODE_TLS_REJECT_UNAUTHORIZED",
        r"ServerCertificateCustomValidationCallback\s*=",
        r"ServerCertificateValidationCallback\s*\+?=", r"DangerousAcceptAnyServerCertificateValidator"),
     "TLS without checking the certificate: anyone on the path can read and change the traffic"),
]  # fmt: skip
SHALLOW_SECRET = re.compile(
    r"""\b(\w*(?:password|passwd|secret|token|api_?key|apikey|private_?key|client_?secret)\w*)\s*[:=]\s*"""
    r"""["'`]([^"'`\s]{8,})["'`]""",
    re.I,
)
SHALLOW_RANDOM = re.compile(r"\bMath\.random\s*\(|\bnew\s+Random\s*\(|\bRandom\.Shared\b")
TEMPLATE_RAW = re.compile(r"\|\s*safe\b|\{%-?\s*autoescape\s+(?:false|off)|\{\{\{|<%-|@Html\.Raw\(")
DEV_CHECK = re.compile(r"IsDevelopment\s*\(")


# ---------------------------------------------------------------------------- helpers


def safe(line: str) -> str:
    """A line with anything shaped like a credential replaced, cut to the length audit_scan shows."""
    text = audit.SECRET_VALUE.sub("<hidden>", line.strip())
    text = URL_CREDENTIALS.sub(lambda m: m.group(0).replace(m.group(1), "<hidden>"), text)
    text = CONN_PASSWORD.sub(lambda m: f"{m.group(1)}=<hidden>", text)
    text = SHALLOW_SECRET.sub(lambda m: m.group(0).replace(m.group(2), "<hidden>"), text)
    return text[: audit.CODE_CHARS]


def hit(rule: str, rel: str, line: int, code: str, why: str, **extra: Any) -> dict[str, Any]:
    shown = NOT_SHOWN if rule in SECRET_RULES else safe(code)
    return {"rule": rule, "category": RULES[rule], "file": rel, "line": line, "code": shown, "why": why, **extra}


def placeholder(value: str) -> bool:
    return bool(audit.PLACEHOLDER.match(value.strip()))


def enclosing(lines: list[str], number: int, pattern: re.Pattern[str]) -> bool:
    """Whether a function signature above line NUMBER (within 40 lines) matches PATTERN."""
    for raw in reversed(lines[max(0, number - 40) : number]):
        if re.search(r"\b(?:def|function|void|Task|string|int|public|private|async)\b.*\(", raw):
            return bool(pattern.search(raw))
    return False


# ---------------------------------------------------------------------------- Python


def python_rules(rel: str, text: str, tree: ast.Module) -> list[dict[str, Any]]:
    lines = text.splitlines()
    out: list[dict[str, Any]] = []
    jinja = "jinja2" in text
    for node in ast.walk(tree):
        found: tuple[str, str] | None = None
        if isinstance(node, ast.Call):
            found = call_rule(node, jinja, "jwt" in text)
            if found and found[0] in ("weak-hash", "insecure-random"):
                if found[0] == "insecure-random" and not (
                    SENSITIVE.search(lines[node.lineno - 1]) or enclosing(lines, node.lineno, SENSITIVE)
                ):
                    continue
                out.append(sensitive_hit(found[0], rel, lines, node.lineno, found[1]))
                continue
        elif isinstance(node, ast.Assign):
            found = assign_rule(node)
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.Eq | ast.NotEq):
            sides = [node.left, *node.comparators]
            named = [flows.dotted(x) for x in sides if isinstance(x, ast.Name | ast.Attribute)]
            if any(
                re.search(r"(?i)password|secret|token|signature|digest|hmac|api_?key", n) for n in named
            ) and not any(isinstance(x, ast.Constant) for x in sides):
                found = ("plain-compare", "a secret compared with ==: use hmac.compare_digest")
        if found:
            number = getattr(node, "lineno", 0)
            out.append(hit(found[0], rel, number, lines[number - 1] if 0 < number <= len(lines) else "", found[1]))
    return out


def call_rule(node: ast.Call, jinja: bool, jwt: bool) -> tuple[str, str] | None:
    """The rule a Python call breaks, with why, or None."""
    full = flows.dotted(node.func)
    last = full.rsplit(".", 1)[-1]
    kw = {k.arg: k.value for k in node.keywords if k.arg}
    literal = bool(node.args) and isinstance(node.args[0], ast.Constant)
    if full.endswith("jwt.decode") or (full == "decode" and jwt):
        opts = kw.get("options")
        off = isinstance(opts, ast.Dict) and any(isinstance(v, ast.Constant) and v.value is False for v in opts.values)
        none_alg = "algorithms" in kw and "none" in ast.unparse(kw["algorithms"]).lower()
        if off or none_alg or is_false(kw.get("verify")):
            return "jwt-unverified", "a token decoded without checking its signature or expiry"
    if last == "set_cookie":
        missing = [f for f in ("secure", "httponly", "samesite") if not truthy(kw.get(f))]
        return ("cookie-flags", f"a cookie set without {', '.join(missing)}") if missing else None
    if last == "CORS" and not ({"origins", "resources"} & set(kw)):
        return "cors-any", "CORS(app) with no origins allows every origin"
    cors = last == "add_middleware" and node.args and "CORS" in flows.dotted(node.args[0])
    if cors and "allow_origins" in kw and "'*'" in ast.unparse(kw["allow_origins"]):
        return "cors-any", "allow_origins=['*']: any site may call this API from a browser"
    if last == "run" and truthy(kw.get("debug")):
        return "debug-mode", "a debug server: an error page that runs code for whoever reaches it"
    if full == "render_template_string" and not literal:
        return "template-unsafe", "template source built from a value: it can run template code"
    if last in ("Markup", "mark_safe") and node.args and not literal:
        return "template-unsafe", f"{last}() of a value marks it safe HTML: it is not escaped"
    if jinja and last in ("Template", "Environment") and not truthy(kw.get("autoescape")):
        return "template-unsafe", f"jinja2 {last} with autoescape off: values reach the HTML unescaped"
    return crypto_or_load_rule(node, full, last, kw, literal)


def crypto_or_load_rule(
    node: ast.Call, full: str, last: str, kw: dict[str, ast.expr], literal: bool
) -> tuple[str, str] | None:
    if full == "torch.load" and not truthy(kw.get("weights_only")):
        return "unsafe-deserialise", "torch.load without weights_only=True unpickles: a model file runs code"
    if full in ("joblib.load", "pandas.read_pickle", "pd.read_pickle", "yaml.unsafe_load", "yaml.full_load"):
        return "unsafe-deserialise", f"{full} builds objects from the file: a crafted file runs code"
    if full in ("numpy.load", "np.load") and truthy(kw.get("allow_pickle")):
        return "unsafe-deserialise", f"{full}(allow_pickle=True) unpickles: a crafted file runs code"
    name = str(getattr(node.args[0], "value", "")).lower() if literal else ""
    if (
        full in ("hashlib.md5", "hashlib.sha1") or (full == "hashlib.new" and name in ("md5", "sha1"))
    ) and not is_false(kw.get("usedforsecurity")):
        return "weak-hash", "MD5 and SHA-1 collide; never for passwords, signatures or tokens"
    cipher = full.split(".")[0] in ("DES", "DES3", "ARC4", "Blowfish") and last == "new"
    if (
        cipher
        or last in ("TripleDES", "ARC4", "Blowfish", "ECB")
        or any(isinstance(a, ast.Attribute) and a.attr == "MODE_ECB" for a in node.args)
    ):
        return "weak-cipher", "a broken cipher or mode: the data can be read or changed without the key"
    if full.startswith("random.") and last in ("random", "randint", "randrange", "choice", "choices", "getrandbits"):
        return "insecure-random", "random is predictable; use secrets for tokens, codes and keys"
    if is_false(kw.get("verify")) and last in flows.HTTP_VERBS:
        return "tls-verify-off", "verify=False: TLS without checking the certificate"
    if full in ("ssl._create_unverified_context", "urllib3.disable_warnings"):
        return "tls-verify-off", f"{full}: certificates are not checked, or their warnings are hidden"
    return None


def assign_rule(node: ast.Assign) -> tuple[str, str] | None:
    names = [flows.dotted(t) for t in node.targets]
    if any(n.rsplit(".", 1)[-1] == "DEBUG" for n in names) and truthy(node.value):
        return "debug-mode", "DEBUG = True: error pages show settings and code to whoever triggers them"
    off = is_false(node.value) or "CERT_NONE" in ast.unparse(node.value)
    if off and any(n.endswith(("check_hostname", "verify_mode")) for n in names):
        return "tls-verify-off", "certificate checks switched off"
    if off and any(n.endswith("SESSION_COOKIE_SECURE") for n in names):
        return "cookie-flags", "the session cookie may travel over plain HTTP"
    return None


def truthy(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant) and node.value is not None and bool(node.value)


def is_false(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant) and node.value is False


def sensitive_hit(rule: str, rel: str, lines: list[str], number: int, why: str) -> dict[str, Any]:
    near = bool(SENSITIVE.search(lines[number - 1])) or enclosing(lines, number, SENSITIVE)
    return hit(rule, rel, number, lines[number - 1], why, sensitive=near)


def python_outbound(rel: str, tree: ast.Module) -> list[dict[str, Any]]:
    """Every outbound HTTP call, with whether its address is a literal, a setting or built."""
    settings: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and re.search(r"environ|getenv", ast.unparse(node.value)):
            settings |= {t.id for t in node.targets if isinstance(t, ast.Name)}
    out = []
    for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
        sink = flows.sink_of(call)
        if not sink or sink[0] != "outbound" or not sink[1]:
            continue
        url = sink[1][0]
        first = url.values[0] if isinstance(url, ast.JoinedStr) and url.values else url
        literal = audit.const_str(first)
        host = LITERAL_HOST.search(repr(literal)) if literal else None
        if isinstance(url, ast.Constant):
            target = "literal"
        elif any(isinstance(n, ast.Name) and n.id in settings for n in ast.walk(url)) or re.search(
            r"(?i)\b(?:settings|config|conf|cfg|options|env)\.", ast.unparse(url)
        ):
            target = "setting"
        else:
            target = "literal base" if host else "built"
        out.append({"file": rel, "line": call.lineno, "lang": "python", "target": target,
                    "host": host.group(1) if host else None, "url": safe(ast.unparse(url))})  # fmt: skip
    return out


# ---------------------------------------------------------------------------- C#, JavaScript, TypeScript, templates


def shallow_rules(rel: str, text: str, lang: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    lines = text.splitlines()
    out: list[dict[str, Any]] = []
    outbound: list[dict[str, Any]] = []
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if line.startswith(("//", "*", "/*")):
            continue
        for rule, pattern, why in SHALLOW_RULES:
            if not pattern.search(line):
                continue
            if rule == "debug-mode" and any(DEV_CHECK.search(x) for x in lines[max(0, number - 4) : number]):
                continue
            if rule == "plain-compare" and LINQ_LAMBDA.search(line):
                continue  # a query the database runs, not a compare in this process
            if rule in ("weak-hash", "weak-cipher"):
                out.append(sensitive_hit(rule, rel, lines, number, why))
            else:
                out.append(hit(rule, rel, number, raw, why))
        if (found := SHALLOW_SECRET.search(line)) and not placeholder(found.group(2)):
            out.append(hit("secret-in-code", rel, number, raw, f"a literal under the name {found.group(1)}",
                           name=found.group(1)))  # fmt: skip
        if SHALLOW_RANDOM.search(line) and (SENSITIVE.search(line) or enclosing(lines, number, SENSITIVE)):
            out.append(
                hit("insecure-random", rel, number, raw, "a predictable random for a value that must not be guessed")
            )
        if found := HTTP_CALL.search(line):
            arg = flows.split_args(line[found.end() :])[0] if line[found.end() :] else ""
            host = LITERAL_HOST.search(arg)
            target = "literal" if re.match(r"""^["'`@$]*["'`][^"'`{$]*["'`]$""", arg) else (
                "literal base" if host else "setting" if SETTING.search(arg) else "built")  # fmt: skip
            outbound.append({"file": rel, "line": number, "lang": lang, "target": target,
                             "host": host.group(1) if host else None, "url": safe(arg)})  # fmt: skip
    return out, outbound


def template_rules(rel: str, text: str) -> list[dict[str, Any]]:
    return [
        hit("template-unsafe", rel, n, raw, "a value rendered without escaping")
        for n, raw in enumerate(text.splitlines(), 1)
        if TEMPLATE_RAW.search(raw)
    ]


def config_secrets(rel: str, text: str) -> list[dict[str, Any]]:
    out = []
    docker = PurePosixPath(rel).name.lower().startswith("dockerfile")
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", "//", ";")):
            continue
        found_any = False
        for found in URL_CREDENTIALS.finditer(line):
            out.append(hit("config-secret", rel, number, raw, "credentials inside a URL", name="URL credentials",
                           placeholder=placeholder(found.group(1))))  # fmt: skip
            found_any = True
        for found in CONN_PASSWORD.finditer(line):
            out.append(hit("config-secret", rel, number, raw, "a password inside a connection string",
                           name=found.group(1), placeholder=placeholder(found.group(2))))  # fmt: skip
            found_any = True
        if found_any:
            continue
        body = re.sub(r"^(?:ENV|ARG)\s+", "", line) if docker else line
        pair = CONFIG_PAIR.match(body.replace("=", ": ", 1) if docker and "=" in body and ":" not in body else body)
        if not pair:
            continue
        key, value = pair.group(1), pair.group(2).strip()
        if value in ("{", "[", "{}", "[]") or SECRET_POINTER.search(key):
            continue  # a nested section opens, or the key names where the secret is
        if CONN_KEY.search(key) and not CONN_CREDENTIAL.search(value):
            continue  # a connection string with no credential in it
        if SECRET_KEY.search(key) and value and not REFERENCE.match(value) and value.lower() not in ("true", "false"):
            out.append(hit("config-secret", rel, number, raw, f"a literal value under the name {key}", name=key,
                           placeholder=placeholder(value)))  # fmt: skip
    return out


def secret_files(repo: Path) -> list[dict[str, Any]]:
    """Tracked files named like keys, certificates, credentials or .env files: names only, never opened."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"], cwd=repo, capture_output=True, text=True, timeout=60, check=True
        )
        names = [n for n in out.stdout.split("\0") if n]
    except (OSError, subprocess.SubprocessError):
        names = []
    return [
        hit(
            "secret-file",
            rel,
            0,
            "",
            "a file named like a key, certificate, credentials or .env file is tracked by git",
        )
        for rel in names
        if SECRET_FILE.search(rel) and not audit.is_test(rel)
    ]


# ---------------------------------------------------------------------------- the scan


def scan(repo: Path, path: str | None = None, max_per_rule: int = 50) -> dict[str, Any]:
    repo = repo.resolve()
    base = audit.scan(repo, path, max_per_rule=10_000)
    scope = "" if base["scope"] == "." else base["scope"]
    files = [rel for rel in audit.list_files(repo) if audit.in_scope(rel, scope)]
    code = [rel for rel in files if audit.language(rel) in ("python", "csharp", "typescript", "javascript")]
    tests = [rel for rel in code if audit.is_test(rel)]
    hits: list[dict[str, Any]] = [
        {**h, "category": FROM_AUDIT[h["rule"]], "from": "audit_scan.py"}
        for h in base["hits"]
        if h["rule"] in FROM_AUDIT
    ]
    outbound: list[dict[str, Any]] = []
    allow: list[dict[str, Any]] = []
    functions: dict[str, list[flows.Function]] = {}
    bodies: list[flows.Body] = []
    entries = entry_points.find(repo)
    routes = [r for r in entries["routes"] if audit.in_scope(r["file"], scope)]
    handler_lines = {(r["file"], r["line"]) for r in routes}
    for rel in files:
        suffix = PurePosixPath(rel).suffix.lower()
        text = audit.read_text(repo / rel)
        if text is None:
            continue
        if suffix in CONFIG_SUFFIXES or PurePosixPath(rel).name.lower().startswith(("dockerfile", "docker-compose")):
            if not audit.is_test(rel):
                hits += config_secrets(rel, text)
            continue
        if suffix in TEMPLATE_FILES:
            hits += template_rules(rel, text)
            continue
        if rel not in code or rel in tests:
            continue
        lang = audit.language(rel)
        allow += [{"file": rel, "line": n} for n, raw in enumerate(text.splitlines(), 1) if ALLOW_LIST.search(raw)]
        if lang == "python":
            try:
                tree = ast.parse(text, filename=rel)
            except (SyntaxError, ValueError):
                continue
            lines = text.splitlines()
            hits += python_rules(rel, text, tree)
            outbound += python_outbound(rel, tree)
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                    functions.setdefault(node.name, []).append(flows.Function(rel, node, lines))
        else:
            found, calls = shallow_rules(rel, text, lang)
            hits += found
            outbound += calls
            actions = {r["line"] for r in routes if r["file"] == rel}
            bodies += flows.bodies(rel, text, lang, actions)
    hits += secret_files(repo) if not scope else []
    for entry in routes:
        if entry["auth"] == "none":
            what = f"{entry['method']} {entry['path']}"
            hits.append(hit("route-no-auth", entry["file"], entry["line"], "", f"{what}: no sign of authentication on "
                            "the route, its class or group, and no app-wide policy that guards every route",
                            route=what, deployable=entry["deployable"]))  # fmt: skip
            hits[-1]["code"] = f"{what} ({entry['framework']})"
    py_handlers = {(r["file"], r["line"]) for r in routes if r["lang"] == "python"} & handler_lines
    hits += flows.python_flows(functions, py_handlers) + flows.shallow_flows(bodies)
    for item in hits:
        item.setdefault("category", RULES[item["rule"]])
        if item["rule"] == "input-to-sink":
            item["code"] = safe(item["code"])
    hits = dedupe(hits)
    counts = {rule: 0 for rule in RULES}
    kept: list[dict[str, Any]] = []
    order = list(RULES)
    hits.sort(key=lambda h: (order.index(h["rule"]), not h.get("sensitive", True), h["file"], h["line"]))
    for item in hits:
        counts[item["rule"]] += 1
        if counts[item["rule"]] <= max_per_rule:
            kept.append(item)
    secrets = [h for h in hits if h["category"] == "secrets"]
    by_auth = Counter(r["auth"] for r in routes)
    return {
        "repo": repo.name,
        "scope": scope or ".",
        "files": base["files"],
        "test_files_skipped": len(tests),
        "counts": counts,
        "categories": {c: sum(n for r, n in counts.items() if RULES[r] == c) for c in CATEGORIES},
        "hits": kept,
        "routes": {
            "total": len(routes),
            **{state: by_auth[state] for state in ("declared", "global", "anonymous", "none")},
        },
        "auth_setup": [a for a in entries["auth_setup"] if audit.in_scope(a["file"], scope)],
        "secrets": {
            "count": len(secrets),
            "placeholders": sum(1 for h in secrets if h.get("placeholder")),
            "places": [
                {"file": h["file"], "line": h["line"], "rule": h["rule"], "name": h.get("name")} for h in secrets
            ],
        },
        "outbound": sorted(outbound, key=lambda o: (o["file"], o["line"])),
        "allow_list_seen": allow[:20],
        "note": "A hit is a place to read, not a finding: read the code around each one, keep what you can show, and "
        "tag what you could not prove. The audit_scan.py hits are the rules code-audit runs too. No secret value is "
        "printed: secret hits name the place, never the line.",
    }


def dedupe(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One hit per place and category: an audit_scan.py hit wins over this script's own of the same category."""
    out: dict[tuple[str, int, str], dict[str, Any]] = {}
    for item in hits:
        key = (item["file"], item["line"], item["category"] + item.get("route", ""))
        if key in out and (
            out[key].get("from") or (item["rule"] == "input-to-sink" and out[key]["rule"] != "input-to-sink")
        ):
            continue
        out[key] = item if key not in out or item.get("from") else out[key]
    return list(out.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List the places a security review of the code reads first.")
    parser.add_argument("repo", nargs="?", default=".", type=Path)
    parser.add_argument("--path", help="a folder or file inside REPO")
    parser.add_argument("--max-per-rule", type=int, default=50, help="hits kept per rule (counts keep the total)")
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    if not repo.is_dir():
        print(f"{args.repo} is not a directory", file=sys.stderr)
        return 2
    if args.path:
        target = (repo / args.path).resolve()
        if not target.is_relative_to(repo) or not target.exists():
            print(f"{args.path} is not inside {args.repo}", file=sys.stderr)
            return 2
    json.dump(scan(repo, args.path, max(args.max_per_rule, 0)), sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
