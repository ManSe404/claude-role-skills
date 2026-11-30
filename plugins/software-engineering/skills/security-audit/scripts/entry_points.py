#!/usr/bin/env python3
"""List the ways into a repository's code: HTTP routes with the authorisation each declares, servers that listen,
queue consumers and publishers, the tables, folders and schedules a worker polls, published ports and command lines.

Usage: python3 entry_points.py [REPO]

Routes:
  Python (read with ast)  Flask, FastAPI and Starlette decorators (`@app.route`, `@router.get`, ...), aiohttp
                          `add_get` and the like, Django `path()` in urls.py, and `do_GET` and the other methods of a
                          BaseHTTPRequestHandler, each path taken from the comparisons with `self.path`
  JavaScript, TypeScript  Express, Koa router, Fastify and Hono calls (`app.get('/x', ...)`), NestJS controllers
                          (`@Controller`, `@Get`), Next.js `app/**/route.ts` and `pages/api/`
  C#                      ASP.NET Core controllers (`[Route]`, `[HttpGet]`) and minimal APIs (`app.MapGet`), with
                          `MapGroup` groups
Each route says how it is guarded: `declared` (an attribute, decorator, dependency, guard or middleware on the route,
its class or its group names authentication), `anonymous` (it opts out on purpose), `global` (no marker of its own,
but the code sets a policy that guards every route of that language) or `none` (no sign of either). `none` is a place
to read, not a finding: a gateway, a proxy or a middleware the patterns miss may guard it.

`auth_setup` lists where authentication is configured app-wide, and whether that guards every route. `listeners`
are the servers the code starts and the address they bind; `consumers` and `publishers` the queue, topic and task
calls (a cloud function's queue trigger among them); `pollers` the input a worker pulls without a route or a broker:
a database table it takes jobs from (`table`: a SELECT from a table named like a job queue, an outbox or an inbox,
`FOR UPDATE SKIP LOCKED`, a Postgres `LISTEN`), a folder it watches or lists for dropped files (`folder`) and a job
a scheduler starts (`schedule`); `ports` the ports a Dockerfile exposes, a Compose file publishes or a Kubernetes
manifest opens; `commands` the console scripts and `__main__` modules. Every entry names its deployable when
containers.py beside this script can tell (a Compose service with a build folder, following .NET project references).

Test files are skipped, `.env` files are never opened and folders with those names are not walked. Read-only,
standard library only, JSON on stdout; the one git call has a timeout.

Single source: shared/entry_points.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tomllib
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import containers

SKIP_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", ".tox", "bin"}
SKIP_DIRS |= {"obj", "target", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".terraform", ".next"}
MAX_BYTES = 2_000_000
CODE_CHARS = 160
LANGS = {".py": "python", ".cs": "csharp", ".ts": "typescript", ".tsx": "typescript", ".mts": "typescript"}
LANGS |= {".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript"}
TEST_PATH = re.compile(
    r"(^|/)(tests?|__tests__|spec|testing)/|(^|/)test_[^/]*\.py$|_test\.py$|(^|/)conftest\.py$"
    r"|\.(test|spec)\.[cm]?[jt]sx?$|Tests?\.cs$|(^|/)[^/]*\.Tests?/"
)
VERBS = ("get", "post", "put", "patch", "delete", "head", "options")
AUTH_WORD = re.compile(
    r"(?i)auth|login_required|permission|jwt|token_required|requires?_?(user|role|scope|login)|roles?_required"
    r"|current_user|verify_?(token|key|user)|api_?key|ensure_?logged|is_?logged_?in|passport|guard|protect"
    r"|bearer|signed_?in"
)
ANON_WORD = re.compile(r"(?i)allow_?anonymous|\bpublic\b|no_?auth|skip_?auth|unauthenticated")
AUTH_HEADER = re.compile(r"(?i)authorization|x-api-key|api-key|cookie")

# ---------------------------------------------------------------------------- files


def is_secret(name: str) -> bool:
    return name == ".env" or name.startswith(".env.")


def keep(rel: str) -> bool:
    parts = rel.split("/")
    return not is_secret(parts[-1]) and not any(p in SKIP_DIRS or is_secret(p) for p in parts[:-1])


def list_files(repo: Path) -> list[str]:
    """Files git does not ignore; every file when REPO is not a git repository."""
    found: list[str] = []
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=repo, capture_output=True, text=True, timeout=60, check=True,
        ).stdout  # fmt: skip
        found = [name for name in out.split("\0") if name]
    except (OSError, subprocess.SubprocessError):
        found = []
    if not found:
        for root, dirs, names in os.walk(repo):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not is_secret(d))
            found.extend((Path(root) / name).relative_to(repo).as_posix() for name in sorted(names))
    return sorted({rel for rel in found if keep(rel) and (repo / rel).is_file()})


def read(path: Path) -> str | None:
    if is_secret(path.name):
        return None
    try:
        if path.stat().st_size > MAX_BYTES:
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def is_test(rel: str) -> bool:
    return bool(TEST_PATH.search(rel))


def snippet(line: str) -> str:
    return line.strip()[:CODE_CHARS]


# ---------------------------------------------------------------------------- Python


def dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    if isinstance(node, ast.Call):
        return dotted(node.func)
    return ""


def const(node: ast.AST | None) -> Any:
    return node.value if isinstance(node, ast.Constant) else None


def route(rel: str, line: int, lang: str, framework: str, method: str, path: str, handler: str) -> dict[str, Any]:
    return {"file": rel, "line": line, "lang": lang, "framework": framework, "method": method, "path": path,
            "handler": handler, "auth": "none", "auth_where": None}  # fmt: skip


def guard(entry: dict[str, Any], state: str, rel: str, line: int) -> None:
    entry["auth"], entry["auth_where"] = state, {"file": rel, "line": line}


def depends_on_auth(node: ast.AST) -> bool:
    """A FastAPI `Depends(x)` or `Security(x)` whose target names authentication."""
    for sub in ast.walk(node):
        if not isinstance(sub, ast.Call):
            continue
        last = dotted(sub.func).rsplit(".", 1)[-1]
        if last == "Security" or (last == "Depends" and sub.args and AUTH_WORD.search(dotted(sub.args[0]))):
            return True
    return False


def python_routes(rel: str, tree: ast.Module) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            found: list[dict[str, Any]] = []
            for deco in node.decorator_list:
                entry = decorator_route(rel, node, deco)
                if entry is None:
                    continue
                keywords = deco.keywords if isinstance(deco, ast.Call) else []
                if any(k.arg == "dependencies" and depends_on_auth(k.value) for k in keywords):
                    guard(entry, "declared", rel, deco.lineno)
                found.append(entry)
            if not found:
                continue
            marks = [d for d in node.decorator_list if AUTH_WORD.search(dotted(d))]
            anon = [d for d in node.decorator_list if ANON_WORD.search(dotted(d))]
            params = [*node.args.defaults, *[d for d in node.args.kw_defaults if d is not None]]
            for entry in found:
                if entry["auth"] != "none":
                    continue
                if marks:
                    guard(entry, "declared", rel, marks[0].lineno)
                elif any(depends_on_auth(p) for p in params):
                    guard(entry, "declared", rel, node.lineno)
                elif anon:
                    guard(entry, "anonymous", rel, anon[0].lineno)
            out += found
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            name, path = node.func.attr, const(node.args[0]) if node.args else None
            if name.startswith("add_") and name[4:] in VERBS and isinstance(path, str) and len(node.args) > 1:
                handler = dotted(node.args[1])
                out.append(route(rel, node.lineno, "python", "aiohttp", name[4:].upper(), path, handler))
        elif isinstance(node, ast.ClassDef) and any("RequestHandler" in dotted(b) for b in node.bases):
            out += handler_routes(rel, node)
    if PurePosixPath(rel).name == "urls.py":
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and dotted(node.func).rsplit(".", 1)[-1] in ("path", "re_path", "url"):
                path = const(node.args[0]) if node.args else None
                if isinstance(path, str) and len(node.args) > 1:
                    view = dotted(node.args[1])
                    entry = route(rel, node.lineno, "python", "django", "ANY", "/" + path, view)
                    if AUTH_WORD.search(view):
                        guard(entry, "declared", rel, node.lineno)
                    out.append(entry)
    return out


def decorator_route(rel: str, func: ast.FunctionDef | ast.AsyncFunctionDef, deco: ast.expr) -> dict[str, Any] | None:
    """The route a Flask, FastAPI or Starlette decorator declares, or None."""
    if not isinstance(deco, ast.Call) or not isinstance(deco.func, ast.Attribute):
        return None
    verb, path = deco.func.attr, const(deco.args[0]) if deco.args else None
    if not isinstance(path, str):
        return None
    if verb == "route":
        methods = next((k.value for k in deco.keywords if k.arg == "methods"), None)
        names = [const(e) for e in methods.elts] if isinstance(methods, ast.List | ast.Tuple) else []
        method = ",".join(str(n) for n in names if n) or "GET"
        return route(rel, func.lineno, "python", "flask", method, path, func.name)
    if verb in (*VERBS, "api_route", "websocket"):
        framework = "fastapi" if verb in ("api_route", "websocket") else "flask/fastapi"
        return route(rel, func.lineno, "python", framework, verb.upper(), path, func.name)
    return None


def handler_routes(rel: str, cls: ast.ClassDef) -> list[dict[str, Any]]:
    """The paths a BaseHTTPRequestHandler answers, from its do_X methods' comparisons with self.path."""
    out: list[dict[str, Any]] = []
    for item in cls.body:
        if not isinstance(item, ast.FunctionDef) or not item.name.startswith("do_"):
            continue
        paths: list[str] = []
        reads_auth: int | None = None
        for sub in ast.walk(item):
            if isinstance(sub, ast.Compare) and dotted(sub.left) == "self.path":
                paths += [c for c in (const(x) for x in sub.comparators) if isinstance(c, str)]
            elif isinstance(sub, ast.Call) and dotted(sub.func) == "self.path.startswith" and sub.args:
                prefix = const(sub.args[0])
                if isinstance(prefix, str):
                    paths.append(prefix + "*")
            elif isinstance(sub, ast.Subscript | ast.Call) and dotted(sub).startswith("self.headers"):
                key = const(sub.slice) if isinstance(sub, ast.Subscript) else const(sub.args[0] if sub.args else None)
                if isinstance(key, str) and AUTH_HEADER.search(key):
                    reads_auth = sub.lineno
        for path in paths or ["*"]:
            entry = route(rel, item.lineno, "python", "http.server", item.name[3:], path, f"{cls.name}.{item.name}")
            if reads_auth is not None:
                guard(entry, "declared", rel, reads_auth)
            out.append(entry)
    return out


def python_setup(rel: str, tree: ast.Module) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            last = name.rsplit(".", 1)[-1]
            if last in ("FastAPI", "APIRouter") and any(
                k.arg == "dependencies" and depends_on_auth(k.value) for k in node.keywords
            ):
                out.append(setup(rel, node.lineno, "python", f"{last}(dependencies=...) with authentication", True))
            elif last == "add_middleware" and node.args and AUTH_WORD.search(dotted(node.args[0])):
                out.append(setup(rel, node.lineno, "python", f"middleware {dotted(node.args[0])}", True))
            elif last in (
                "LoginManager",
                "OAuth2PasswordBearer",
                "HTTPBearer",
                "HTTPBasic",
                "APIKeyHeader",
                "JWTManager",
            ):
                out.append(setup(rel, node.lineno, "python", last, False))
        elif isinstance(node, ast.FunctionDef):
            for deco in node.decorator_list:
                if dotted(deco).endswith("before_request") and any(
                    AUTH_HEADER.search(c) or AUTH_WORD.search(c)
                    for c in (str(const(s)) for s in ast.walk(node) if isinstance(s, ast.Constant))
                ):
                    out.append(setup(rel, node.lineno, "python", f"before_request {node.name}", True))
    return out


def setup(rel: str, line: int, lang: str, what: str, guards_all: bool) -> dict[str, Any]:
    return {"file": rel, "line": line, "lang": lang, "what": what, "guards_every_route": guards_all}


def python_listeners(rel: str, tree: ast.Module) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = dotted(node.func)
        last = name.rsplit(".", 1)[-1]
        host: Any = None
        port: Any = None
        if last.endswith("Server") and node.args and isinstance(node.args[0], ast.Tuple):
            host, port = (unparse(e) for e in node.args[0].elts[:2]) if len(node.args[0].elts) > 1 else (None, None)
        elif last == "bind" and node.args and isinstance(node.args[0], ast.Tuple) and len(node.args[0].elts) > 1:
            host, port = unparse(node.args[0].elts[0]), unparse(node.args[0].elts[1])
        elif name in ("app.run", "uvicorn.run", "web.run_app", "serve", "waitress.serve") or last == "start_server":
            kws = {k.arg: unparse(k.value) for k in node.keywords if k.arg}
            host, port = kws.get("host"), kws.get("port")
        else:
            continue
        out.append({"file": rel, "line": node.lineno, "lang": "python", "call": name, "host": host, "port": port})
    return out


def unparse(node: ast.AST) -> str:
    value = const(node)
    return str(value) if value is not None else ast.unparse(node)[:60]


def python_commands(rel: str, tree: ast.Module) -> list[dict[str, Any]]:
    for node in tree.body:
        if isinstance(node, ast.If) and "__name__" in ast.unparse(node.test) and "__main__" in ast.unparse(node.test):
            return [{"file": rel, "line": node.lineno, "kind": "__main__", "name": rel}]
    return []


# ---------------------------------------------------------------------------- JavaScript and TypeScript

JS_ROUTE = re.compile(
    r"\b(\w+)\.(get|post|put|patch|delete|all|head|options)\(\s*(['\"`])([^'\"`]*)\3\s*(,.*)?$", re.IGNORECASE
)
JS_ROUTERS = {"app", "router", "server", "api", "fastify", "routes", "route", "r", "hono", "koa", "admin", "v1"}
NEST_CLASS = re.compile(r"@Controller\(\s*(?:['\"`]([^'\"`]*)['\"`])?")
NEST_ROUTE = re.compile(r"@(Get|Post|Put|Patch|Delete|All|Head|Options)\(\s*(?:['\"`]([^'\"`]*)['\"`])?")
NEXT_EXPORT = re.compile(r"export\s+(?:async\s+)?(?:function|const)\s+(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\b")
JS_LISTEN = re.compile(r"\.listen\(\s*([^,)]*)(?:,\s*['\"]?([\w.:]+)['\"]?)?")
JS_USE_AUTH = re.compile(r"\b(?:app|router|server)\.use\(([^)]*)")


def js_entries(rel: str, text: str, lang: str) -> dict[str, list[dict[str, Any]]]:
    routes: list[dict[str, Any]] = []
    listeners: list[dict[str, Any]] = []
    auth: list[dict[str, Any]] = []
    prefix: str | None = None
    class_guard: int | None = None
    pending_guard: int | None = None
    pending_public: int | None = None
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith(("//", "*", "/*")):
            continue
        if found := NEST_CLASS.search(line):
            prefix, class_guard = (found.group(1) or "").strip("/"), pending_guard
            pending_guard = None
            continue
        if "@UseGuards(" in line:
            pending_guard = number
        if re.search(r"@Public\(|@AllowAnonymous\(", line):
            pending_public = number
        if (found := NEST_ROUTE.search(line)) and prefix is not None:
            path = "/" + "/".join(p for p in (prefix, (found.group(2) or "").strip("/")) if p)
            entry = route(rel, number, lang, "nestjs", found.group(1).upper(), path, "")
            if pending_public:
                guard(entry, "anonymous", rel, pending_public)
            elif pending_guard or class_guard:
                guard(entry, "declared", rel, pending_guard or class_guard or number)
            routes.append(entry)
            pending_guard = pending_public = None
            continue
        if (found := JS_ROUTE.search(line)) and found.group(1) in JS_ROUTERS:
            path = found.group(4)
            if path.startswith("/") or path == "":
                entry = route(rel, number, lang, "express-like", found.group(2).upper(), path or "/", "")
                if AUTH_WORD.search(found.group(5) or ""):
                    guard(entry, "declared", rel, number)
                routes.append(entry)
            continue
        if found := NEXT_EXPORT.search(line):
            next_route = next_path(rel)
            if next_route:
                routes.append(route(rel, number, lang, "next.js", found.group(1), next_route, found.group(1)))
        if (found := JS_LISTEN.search(line)) and re.search(r"\b(app|server|http|https|fastify|koa)\b", line):
            listeners.append({"file": rel, "line": number, "lang": lang, "call": snippet(line),
                              "host": found.group(2), "port": found.group(1).strip() or None})  # fmt: skip
        if (found := JS_USE_AUTH.search(line)) and AUTH_WORD.search(found.group(1)):
            auth.append(setup(rel, number, lang, snippet(line), True))
        elif re.search(r"passport\.use\(|express-session|cookie-session|\bsession\(\{", line):
            auth.append(setup(rel, number, lang, snippet(line), False))
    if re.search(r"(^|/)pages/api/", rel) and re.search(r"export\s+default", text):
        routes.append(route(rel, 1, lang, "next.js", "ANY", next_path(rel) or "/api", "default"))
    return {"routes": routes, "listeners": listeners, "auth_setup": auth}


def next_path(rel: str) -> str | None:
    parts = PurePosixPath(rel).with_suffix("").parts
    if "api" in parts and "pages" in parts:
        tail = parts[parts.index("pages") + 1 :]
        return "/" + "/".join(p for p in tail if p != "index")
    if parts and parts[-1] == "route" and "app" in parts:
        tail = parts[parts.index("app") + 1 : -1]
        return "/" + "/".join(p for p in tail if not p.startswith("("))
    return None


# ---------------------------------------------------------------------------- C#

CS_ATTR_LINE = re.compile(r"^\s*\[(.+)\]\s*$")
CS_ATTR = re.compile(r"(\w+)(?:\s*\(([^)]*)\))?")
CS_CLASS = re.compile(r"\bclass\s+(\w+)(?:\s*(?:\([^)]*\))?\s*:\s*([\w.<>, ]+))?")
CS_METHOD = re.compile(r"^\s*(?:public|internal)\s+[\w<>\[\],.? ]+\s+(\w+)\s*\(")
CS_MAP = re.compile(r"\b(\w+)\.Map(Get|Post|Put|Patch|Delete|Methods)\(\s*\"([^\"]*)\"")
CS_GROUP = re.compile(r"\b(?:var\s+)?(\w+)\s*=\s*\w+\.MapGroup\(\s*\"([^\"]*)\"")
CS_STRING = re.compile(r"\"([^\"]*)\"")
CS_SETUP = (
    (re.compile(r"\bAddAuthentication\("), "AddAuthentication", False),
    (re.compile(r"\bAddJwtBearer\(|\bAddCookie\(|\bAddOpenIdConnect\(|\bAddMicrosoftIdentityWebApi\("), "", False),
    (re.compile(r"FallbackPolicy\s*="), "authorization FallbackPolicy", True),
    (re.compile(r"\bMapControllers\(\)\s*\.RequireAuthorization\("), "MapControllers().RequireAuthorization()", True),
    (re.compile(r"Filters\.Add\(\s*new\s+AuthorizeFilter"), "a global AuthorizeFilter", True),
    (re.compile(r"\bUseAuthentication\(\)"), "UseAuthentication()", False),
    (re.compile(r"\bUseAuthorization\(\)"), "UseAuthorization()", False),
)


def cs_attrs(text: str) -> list[tuple[str, str]]:
    return [(m.group(1), m.group(2) or "") for m in CS_ATTR.finditer(text)]


def cs_entries(rel: str, text: str) -> dict[str, list[dict[str, Any]]]:
    routes: list[dict[str, Any]] = []
    listeners: list[dict[str, Any]] = []
    auth: list[dict[str, Any]] = []
    pending: list[tuple[str, str, int]] = []
    cls: dict[str, Any] | None = None
    groups: dict[str, tuple[str, int | None]] = {}
    lines = text.splitlines()
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if found := CS_ATTR_LINE.match(raw):
            pending += [(n, a, number) for n, a in cs_attrs(found.group(1))]
            continue
        if found := CS_CLASS.search(line):
            names = {n for n, _, _ in pending}
            base = found.group(2) or ""
            route_arg = next((a for n, a, _ in pending if n == "Route"), "")
            authorize = next((ln for n, _, ln in pending if n == "Authorize"), None)
            anon = next((ln for n, _, ln in pending if n == "AllowAnonymous"), None)
            is_controller = "ApiController" in names or "Controller" in base or found.group(1).endswith("Controller")
            template = first_string(route_arg).replace("[controller]", found.group(1).removesuffix("Controller"))
            cls = {"name": found.group(1), "route": template, "controller": is_controller, "authorize": authorize,
                   "anonymous": anon}  # fmt: skip
            pending = []
            continue
        if (found := CS_METHOD.match(raw)) and cls and cls["controller"]:
            verbs = [(n[4:].upper(), a, ln) for n, a, ln in pending if n.startswith("Http") and len(n) > 4]
            own_route = next((a for n, a, _ in pending if n == "Route"), None)
            if not verbs and own_route is not None:
                verbs = [("ANY", own_route, number)]
            for verb, arg, _ in verbs:
                tail = first_string(arg).replace("[action]", found.group(1))
                path = tail if tail.startswith("/") else "/" + "/".join(p for p in (cls["route"], tail) if p)
                entry = route(rel, number, "csharp", "aspnetcore", verb, path, f"{cls['name']}.{found.group(1)}")
                own_auth = next((ln for n, _, ln in pending if n == "Authorize"), None)
                own_anon = next((ln for n, _, ln in pending if n == "AllowAnonymous"), None)
                if own_anon or (cls["anonymous"] and not own_auth):
                    guard(entry, "anonymous", rel, own_anon or cls["anonymous"])
                elif own_auth or cls["authorize"]:
                    guard(entry, "declared", rel, own_auth or cls["authorize"])
                routes.append(entry)
            pending = []
            continue
        pending = []
        if found := CS_GROUP.search(line):
            groups[found.group(1)] = (
                found.group(2),
                number if "RequireAuthorization(" in statement(lines, number) else None,
            )
        for found in CS_MAP.finditer(line):
            receiver, verb, path = found.group(1), found.group(2).upper(), found.group(3)
            group_path, group_auth = groups.get(receiver, ("", None))
            full = "/" + "/".join(p.strip("/") for p in (group_path, path) if p.strip("/"))
            entry = route(rel, number, "csharp", "minimal-api", "ANY" if verb == "METHODS" else verb, full, "")
            whole = statement(lines, number)
            if ".AllowAnonymous(" in whole:
                guard(entry, "anonymous", rel, number)
            elif ".RequireAuthorization(" in whole or group_auth:
                guard(entry, "declared", rel, number if ".RequireAuthorization(" in whole else group_auth or number)
            routes.append(entry)
        for pattern, what, guards_all in CS_SETUP:
            if pattern.search(line):
                auth.append(setup(rel, number, "csharp", what or snippet(line), guards_all))
        if re.search(r"\b(app|host)\.Run(Async)?\(", line) or re.search(
            r"\.UseUrls\(|\bListen(AnyIP|Localhost)?\(", line
        ):
            listeners.append({"file": rel, "line": number, "lang": "csharp", "call": snippet(line),
                              "host": None, "port": first_string(line) or None})  # fmt: skip
    return {"routes": routes, "listeners": listeners, "auth_setup": auth}


def first_string(text: str) -> str:
    found = CS_STRING.search(text)
    return found.group(1) if found else ""


def statement(lines: list[str], number: int, limit: int = 8) -> str:
    """The C# statement that starts on line NUMBER, up to its semicolon, at most LIMIT lines."""
    out = []
    for raw in lines[number - 1 : number - 1 + limit]:
        out.append(raw)
        if raw.rstrip().endswith(";"):
            break
    return " ".join(out)


# ---------------------------------------------------------------------------- queues, ports, commands

CONSUMER = re.compile(
    r"\bbasic_consume\(|\b(?:channel|ch|chan)\.consume\(|\bBasicConsume\(|EventingBasicConsumer|\bKafkaConsumer\("
    r"|\bconsumer\.subscribe\(|\breceive_messages?\(|\breceiveMessage\(|ReceiveMessageAsync\(|ServiceBusProcessor"
    r"|CreateProcessor\(|get_(?:queue|subscription)_receiver\(|IConsumer<|@(?:app|celery)\.task|@shared_task"
    r"|\bpubsub\.p?subscribe\(|\bsubscriber\.subscribe\(|EventProcessorClient|EventHubConsumerClient"
    r"|\b(?:Queue|ServiceBus|EventHub|EventGrid|Kafka|RabbitMQ)Trigger\b"
    r"|\b(?:queue|service_bus_queue|service_bus_topic|event_hub_message|event_grid)_trigger\("
)
PUBLISHER = re.compile(
    r"\bbasic_publish\(|\bBasicPublish\(|\bsendToQueue\(|\bproducer\.(?:send|produce)\(|\bsend_messages?\("
    r"|SendMessageAsync\(|\bsendMessage\(|PublishAsync\(|\.publish\(|\.Publish\("
)
LITERAL = re.compile(r"""["'`]([\w.:/*#-]{2,})["'`]""")
# Input a worker pulls without a route or a broker. A table is a job queue when its name says so (job, queue, outbox,
# inbox) or the claim skips locked rows; a folder is a drop folder when a watcher reads it or its name says so.
POLLERS = (
    (
        "table",
        re.compile(
            r"(?i:\bselect\b.*?\bfrom\s+)[\"'`\[]?(?P<name>\w*(?i:job|queue|outbox|inbox)\w*)"
            r"|(?i:\bfor\s+update\s+skip\s+locked\b)|\bskip_locked\s*=\s*True\b"
            r"|[\"'`]\s*LISTEN\s+(?P<channel>\w+)|\.notifies\b"
        ),
    ),
    (
        "folder",
        re.compile(
            r"\bFileSystemWatcher\b|\bFileSystemEventHandler\b"
            r"|\b(?:from|import)\s+(?:watchdog|watchfiles|pyinotify|inotify\w*)\b|\bchokidar\b"
            r"|\bfs\.(?:promises\.)?watch(?:File)?\(|\bawatch\(|\bINotify\(|\bBlobTrigger\b|\bblob_trigger\("
            r"|^(?=.*\b(?:listdir|scandir|iterdir|glob|readdirSync|readdir|GetFiles|EnumerateFiles)\()"
            r"(?=.*(?i:inbox|incoming|drop_?zone|drop_?dir|drop_?folder|hot_?folder|spool)).*"
        ),
    ),
    (
        "schedule",
        re.compile(
            r"\bschedule\.every\(|\b(?:Background|Blocking|AsyncIO|Twisted|Gevent|Tornado|Qt)Scheduler\("
            r"|\b\w*sched\w*\.(?:add_job|scheduled_job)\(|@(?:\w+\.)?periodic_task\b|\bbeat_schedule\b"
            r"|\bcron\.schedule\(|\bnew\s+CronJob\(|\bscheduleJob\(|@Cron\(|\bRecurringJob\.AddOrUpdate"
            r"|\bWithCronSchedule\(|\bTimerTrigger\b|\btimer_trigger\("
        ),
    ),
)
EXPOSE = re.compile(r"^\s*EXPOSE\s+(.+)$", re.IGNORECASE)
URL_PORT = re.compile(r"ASPNETCORE_URLS\s*[=:]\s*\"?([^\"\s]+)")
K8S_KIND = re.compile(r"^\s*kind:\s*(Service|Ingress)\b", re.MULTILINE)
K8S_TYPE = re.compile(r"^\s*type:\s*(LoadBalancer|NodePort)\b", re.MULTILINE)


def queue_calls(
    rel: str, text: str, lang: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """The queue consumers, the publishers and the pollers on each line of a code file."""
    consumers: list[dict[str, Any]] = []
    publishers: list[dict[str, Any]] = []
    pollers: list[dict[str, Any]] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith(("#", "//", "*")):
            continue
        literal = LITERAL.search(line)
        name = literal.group(1) if literal else None
        if found := CONSUMER.search(line):
            consumers.append({"file": rel, "line": number, "lang": lang, "call": found.group(0).strip("(."),
                              "name": name})  # fmt: skip
        elif found := PUBLISHER.search(line):
            publishers.append({"file": rel, "line": number, "lang": lang, "call": found.group(0).strip("(."),
                               "name": name})  # fmt: skip
        elif poller := poll(line):
            kind, found = poller
            named = found.groupdict()
            pollers.append({"file": rel, "line": number, "lang": lang, "kind": kind, "call": snippet(found.group(0)),
                            "name": named.get("name") or named.get("channel") or name})  # fmt: skip
    return consumers, publishers, pollers


def poll(line: str) -> tuple[str, re.Match[str]] | None:
    """The kind of input a line pulls (a table, a folder, a schedule) and the match, or None."""
    for kind, pattern in POLLERS:
        if found := pattern.search(line):
            return kind, found
    return None


def config_ports(rel: str, text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    name = PurePosixPath(rel).name.lower()
    if name.startswith("dockerfile"):
        for number, raw in enumerate(text.splitlines(), 1):
            if found := EXPOSE.match(raw):
                for port in found.group(1).split():
                    out.append({"file": rel, "line": number, "kind": "dockerfile EXPOSE", "port": port,
                                "published": False, "service": None})  # fmt: skip
    for number, raw in enumerate(text.splitlines(), 1):
        if found := URL_PORT.search(raw):
            port = found.group(1).rsplit(":", 1)[-1].strip("/")
            out.append({"file": rel, "line": number, "kind": "ASPNETCORE_URLS", "port": port, "published": False,
                        "service": None})  # fmt: skip
    if PurePosixPath(rel).suffix.lower() in (".yaml", ".yml") and K8S_KIND.search(text):
        for found in K8S_KIND.finditer(text):
            kind = found.group(1)
            line = text.count("\n", 0, found.start()) + 1
            if kind == "Ingress":
                out.append({"file": rel, "line": line, "kind": "kubernetes Ingress", "port": None, "published": True,
                            "service": None})  # fmt: skip
        for found in K8S_TYPE.finditer(text):
            line = text.count("\n", 0, found.start()) + 1
            out.append({"file": rel, "line": line, "kind": f"kubernetes Service {found.group(1)}", "port": None,
                        "published": True, "service": None})  # fmt: skip
    return out


def compose_ports(repo: Path, compose_files: list[str]) -> list[dict[str, Any]]:
    """The ports each Compose service publishes, with their line."""
    out: list[dict[str, Any]] = []
    for rel in compose_files:
        text = read(repo / rel) or ""
        services = containers.read_compose(text)
        lines = text.splitlines()
        for service, spec in services.items():
            for port in spec["ports"]:
                number = next((i for i, raw in enumerate(lines, 1) if port in raw and raw.strip().startswith("-")), 0)
                out.append({"file": rel, "line": number, "kind": "compose ports", "port": port, "published": True,
                            "service": service})  # fmt: skip
    return out


def manifest_commands(repo: Path, rel: str) -> list[dict[str, Any]]:
    name = PurePosixPath(rel).name
    text = read(repo / rel) or ""
    out: list[dict[str, Any]] = []
    if name == "pyproject.toml":
        try:
            scripts = tomllib.loads(text).get("project", {}).get("scripts", {})
        except tomllib.TOMLDecodeError:
            scripts = {}
        for script, target in sorted(scripts.items()):
            line = next((i for i, raw in enumerate(text.splitlines(), 1) if raw.strip().startswith(script)), 0)
            out.append({"file": rel, "line": line, "kind": "console script", "name": f"{script} = {target}"})
    elif name == "package.json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = {}
        bins = data.get("bin", {})
        for script in sorted(bins if isinstance(bins, dict) else {data.get("name", "bin"): bins}):
            out.append({"file": rel, "line": 0, "kind": "package bin", "name": script})
    return out


# ---------------------------------------------------------------------------- the whole repository


def find(repo: Path, inventory: dict[str, Any] | None = None) -> dict[str, Any]:
    """Every entry point of REPO as a JSON-ready dict; INVENTORY is containers.py's, when the caller has it."""
    repo = repo.resolve()
    inv = inventory if inventory is not None else containers.inventory(repo)
    services = {d["name"]: {"build": d["build"]} for d in inv["deployables"]}
    folders = containers.owners(services, inv["projects"])
    files = list_files(repo)
    result: dict[str, list[dict[str, Any]]] = {
        k: [] for k in ("routes", "listeners", "consumers", "publishers", "pollers", "ports", "commands", "auth_setup")
    }
    unparsed: list[str] = []
    for rel in files:
        lang = LANGS.get(PurePosixPath(rel).suffix.lower())
        text = read(repo / rel)
        if text is None:
            continue
        if lang is None:
            result["ports"] += config_ports(rel, text)
            if PurePosixPath(rel).name in ("pyproject.toml", "package.json"):
                result["commands"] += manifest_commands(repo, rel)
            continue
        if is_test(rel):
            continue
        if lang == "python":
            try:
                tree = ast.parse(text, filename=rel)
            except (SyntaxError, ValueError):
                unparsed.append(rel)
                continue
            result["routes"] += python_routes(rel, tree)
            result["auth_setup"] += python_setup(rel, tree)
            result["listeners"] += python_listeners(rel, tree)
            result["commands"] += python_commands(rel, tree)
        else:
            found = cs_entries(rel, text) if lang == "csharp" else js_entries(rel, text, lang)
            for key, items in found.items():
                result[key] += items
        consumers, publishers, pollers = queue_calls(rel, text, lang)
        result["consumers"] += consumers
        result["publishers"] += publishers
        result["pollers"] += pollers
    result["ports"] += compose_ports(repo, inv["compose_files"])
    for items in result.values():
        for item in items:
            if item.get("service"):
                item["deployable"] = item.pop("service")
            else:
                item.pop("service", None)
                item["deployable"] = containers.owner_of(item["file"], folders)
    resolve_global(result["routes"], result["auth_setup"])
    by_auth = Counter(r["auth"] for r in result["routes"])
    return {
        "repo": repo.name,
        **result,
        "counts": {
            **{key: len(items) for key, items in result.items()},
            "routes_by_auth": {state: by_auth[state] for state in ("declared", "global", "anonymous", "none")},
            "published_ports": sum(1 for p in result["ports"] if p["published"]),
        },
        "unparsed": unparsed,
        "note": "An entry point is a place to read, not a finding. A route marked none showed no sign of "
        "authentication in the code: a gateway, a proxy or a middleware the patterns miss may still guard it.",
    }


def resolve_global(routes: list[dict[str, Any]], auth: list[dict[str, Any]]) -> None:
    """A route with no marker of its own is `global` when a setup of its language and deployable guards every route."""
    for entry in routes:
        if entry["auth"] != "none":
            continue
        for item in auth:
            if (
                item["guards_every_route"]
                and item["lang"] == entry["lang"]
                and item["deployable"] == entry["deployable"]
            ):
                guard(entry, "global", item["file"], item["line"])
                break


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List the ways into a repository's code.")
    parser.add_argument("repo", nargs="?", default=".", type=Path)
    args = parser.parse_args(argv)
    if not args.repo.is_dir():
        print(f"{args.repo} is not a directory", file=sys.stderr)
        return 2
    json.dump(find(args.repo), sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
