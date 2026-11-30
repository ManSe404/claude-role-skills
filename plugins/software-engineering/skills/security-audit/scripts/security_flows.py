"""Where untrusted input reaches a sink: the source-to-sink part of security_scan.py, imported, not run.

Python is read with ast. A value is untrusted when it comes from a request (`request.args`, `request.json`, the
`self.path`, `self.headers` and `self.rfile` of an http.server handler, ...), from `sys.argv` or `input()`, or is a
parameter of a route handler or of a function an untrusted value is passed to (up to three calls deep, by name, inside
the repository). It stays untrusted through assignments, f-strings, joins and calls. A sink is a call whose dangerous
argument holds it: the query of an `execute` (not its parameters), a shell command, a file path, a template, a loader,
the URL of an outbound call, a redirect target, or the attribute name of `getattr`.

JavaScript, TypeScript and C# are read line by line inside each function body: request objects (`req.query`,
`Request.Form`, ...), and the parameters of a controller action or a NestJS handler, are untrusted; assignments carry
it; the same sinks are matched by shape, with string literals blanked first so a name inside a query text is not a
use. One call deep into a function of the same language, by name. Both are approximations: a flow is a place to read.

Standard library only.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

MAX_DEPTH = 3
PY_SOURCES = (
    "request.args", "request.form", "request.values", "request.json", "request.get_json", "request.data",
    "request.files", "request.cookies", "request.headers", "request.GET", "request.POST", "request.body",
    "request.query_params", "request.path_params", "request.match_info", "request.query", "request.stream",
    "self.path", "self.headers", "self.rfile", "sys.argv",
)  # fmt: skip
NOT_INPUT_PARAMS = {"self", "cls", "request", "req", "db", "session", "response", "background_tasks", "settings"}
PY_SINKS: dict[str, tuple[str, tuple[int, ...], tuple[str, ...]]] = {
    # last name or dotted name -> (kind, argument positions that matter, keyword names that matter)
    "execute": ("sql", (0,), ("sql", "statement", "query")),
    "executemany": ("sql", (0,), ("sql",)),
    "executescript": ("sql", (0,), ("sql_script",)),
    "text": ("sql", (0,), ()),
    "raw": ("sql", (0,), ("raw_query",)),
    "os.system": ("shell", (0,), ("command",)),
    "os.popen": ("shell", (0,), ("cmd",)),
    "open": ("path", (0,), ("file",)),
    "send_file": ("path", (0,), ("path_or_file",)),
    "send_from_directory": ("path", (1,), ("path", "filename")),
    "FileResponse": ("path", (0,), ("path",)),
    "os.remove": ("path", (0,), ("path",)),
    "os.unlink": ("path", (0,), ("path",)),
    "shutil.rmtree": ("path", (0,), ("path",)),
    "render_template_string": ("template", (0,), ("source",)),
    "Template": ("template", (0,), ("source",)),
    "Markup": ("template", (0,), ()),
    "mark_safe": ("template", (0,), ()),
    "pickle.loads": ("deserialise", (0,), ()),
    "pickle.load": ("deserialise", (0,), ()),
    "yaml.load": ("deserialise", (0,), ("stream",)),
    "yaml.unsafe_load": ("deserialise", (0,), ("stream",)),
    "eval": ("deserialise", (0,), ()),
    "exec": ("deserialise", (0,), ()),
    "redirect": ("redirect", (0,), ("location",)),
    "RedirectResponse": ("redirect", (0,), ("url",)),
    "HttpResponseRedirect": ("redirect", (0,), ("redirect_to",)),
    "getattr": ("reflection", (1,), ()),
    "setattr": ("reflection", (1,), ()),
    "__import__": ("reflection", (0,), ()),
    "importlib.import_module": ("reflection", (0,), ("name",)),
}
# a sink matched by its last name whatever the receiver (cursor.execute, sqlalchemy.text, flask.redirect); the others
# only by their full name, so `zipfile.open` or `self.eval` is not one
ANY_RECEIVER = {
    "execute", "executemany", "executescript", "text", "raw", "send_file", "send_from_directory", "FileResponse",
    "render_template_string", "Template", "Markup", "mark_safe", "redirect", "RedirectResponse", "HttpResponseRedirect",
}  # fmt: skip
SHELL_CALLS = {"run", "call", "check_call", "check_output", "Popen", "getoutput", "getstatusoutput"}
HTTP_CLIENTS = ("requests", "httpx", "urllib.request", "session", "client", "aiohttp")
HTTP_VERBS = {"get", "post", "put", "patch", "delete", "head", "options", "request", "stream", "urlopen"}
WHY = {
    "sql": "the query text itself holds the input; pass it as a parameter instead",
    "shell": "the command is parsed by a shell; pass a list of arguments without a shell",
    "path": "the input chooses the file; resolve it and check it stays under its root",
    "template": "the input becomes template source or unescaped markup",
    "deserialise": "the input is loaded or run as code or objects",
    "outbound": "the input chooses where the request goes (host or path); check it against an allow list",
    "redirect": "the input chooses where the user is sent; allow only local paths or listed hosts",
    "reflection": "the input chooses which attribute or module is reached",
}


def dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    if isinstance(node, ast.Call):
        return dotted(node.func)
    if isinstance(node, ast.Subscript):
        return dotted(node.value)
    return ""


@dataclass
class Taint:
    """What is untrusted inside one function, and where each name became so."""

    names: dict[str, tuple[int, str]] = field(default_factory=dict)  # name -> (line, what it came from)

    def source_in(self, node: ast.AST) -> tuple[int, str] | None:
        for sub in ast.walk(node):
            name = dotted(sub) if isinstance(sub, ast.Attribute | ast.Call | ast.Subscript) else ""
            if any(name == s or name.startswith(s + ".") for s in PY_SOURCES):
                return getattr(sub, "lineno", 0), name
            if isinstance(sub, ast.Call) and dotted(sub.func) == "input":
                return sub.lineno, "input()"
            if isinstance(sub, ast.Name) and sub.id in self.names:
                return self.names[sub.id]
        return None


def target_names(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, ast.Tuple | ast.List):
        return [n for e in node.elts for n in target_names(e)]
    if isinstance(node, ast.Starred):
        return target_names(node.value)
    return []


def statements(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements of a function in source order, nested blocks included, nested functions left out."""
    for stmt in body:
        if isinstance(stmt, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            continue
        yield stmt
        for name in ("body", "orelse", "finalbody", "handlers"):
            inner = getattr(stmt, name, None)
            if isinstance(inner, list):
                yield from statements([s for s in inner if isinstance(s, ast.stmt)] + [
                    s for h in inner if isinstance(h, ast.ExceptHandler) for s in h.body
                ])  # fmt: skip


def sink_of(call: ast.Call) -> tuple[str, list[ast.AST]] | None:
    """The sink kind of a call and the arguments that matter, or None."""
    full = dotted(call.func)
    last = full.rsplit(".", 1)[-1]
    spec = PY_SINKS.get(full) or (PY_SINKS[last] if last in ANY_RECEIVER else None)
    if spec is None and last in SHELL_CALLS and full.startswith("subprocess"):
        shell = any(k.arg == "shell" and getattr(k.value, "value", None) is True for k in call.keywords)
        first = call.args[0] if call.args else None
        if shell or (first is not None and not isinstance(first, ast.List | ast.Tuple)):
            spec = ("shell", (0,), ("args",))
    if spec is None and last in HTTP_VERBS and (full.startswith(HTTP_CLIENTS) or last == "urlopen"):
        spec = ("outbound", (1,) if last == "request" else (0,), ("url",))
    if spec is None:
        return None
    kind, positions, keywords = spec
    args: list[ast.AST] = [call.args[i] for i in positions if i < len(call.args)]
    args += [k.value for k in call.keywords if k.arg in keywords]
    return kind, args


def header(stmt: ast.stmt) -> list[ast.AST]:
    """What a statement evaluates itself: the whole of a simple one, only the head of a compound one."""
    if isinstance(stmt, ast.If | ast.While):
        return [stmt.test]
    if isinstance(stmt, ast.For | ast.AsyncFor):
        return [stmt.iter]
    if isinstance(stmt, ast.With | ast.AsyncWith):
        return [item.context_expr for item in stmt.items]
    if isinstance(stmt, ast.Try | ast.TryStar | ast.Match):
        return []
    return [stmt]


@dataclass
class Function:
    rel: str
    node: ast.FunctionDef | ast.AsyncFunctionDef
    lines: list[str]


def python_flows(functions: dict[str, list[Function]], handlers: set[tuple[str, int]]) -> list[dict[str, Any]]:
    """Every source-to-sink flow in the Python functions; HANDLERS are the (file, line) of route handlers."""
    flows: list[dict[str, Any]] = []
    seen: set[tuple[str, int, frozenset[int]]] = set()
    work: list[tuple[Function, dict[int, tuple[int, str]], list[dict[str, Any]], int]] = []
    for group in functions.values():
        for func in group:
            start: dict[int, tuple[int, str]] = {}
            if (func.rel, func.node.lineno) in handlers:
                for i, arg in enumerate(func.node.args.args):
                    if arg.arg not in NOT_INPUT_PARAMS:
                        start[i] = (func.node.lineno, f"route parameter {arg.arg}")
            work.append((func, start, [], 0))
    while work:
        func, tainted_params, via, depth = work.pop(0)
        key = (func.rel, func.node.lineno, frozenset(tainted_params))
        if key in seen:
            continue
        seen.add(key)
        taint = Taint()
        params = func.node.args.args
        for i, origin in tainted_params.items():
            if i < len(params):
                taint.names[params[i].arg] = origin
        for stmt in statements(func.node.body):
            value = getattr(stmt, "value", None) if not isinstance(stmt, ast.For) else stmt.iter
            targets: list[str] = []
            if isinstance(stmt, ast.Assign):
                targets = [n for t in stmt.targets for n in target_names(t)]
            elif isinstance(stmt, ast.AnnAssign | ast.AugAssign | ast.For):
                targets = target_names(stmt.target)
            elif isinstance(stmt, ast.With | ast.AsyncWith):
                for item in stmt.items:
                    found = taint.source_in(item.context_expr)
                    if found and item.optional_vars is not None:
                        for name in target_names(item.optional_vars):
                            taint.names[name] = found
            if value is not None and targets and (found := taint.source_in(value)):
                for name in targets:
                    taint.names.setdefault(name, found)
            for call in (n for part in header(stmt) for n in ast.walk(part) if isinstance(n, ast.Call)):
                sink = sink_of(call)
                if sink:
                    kind, args = sink
                    hit = next((o for a in args if (o := taint.source_in(a))), None)
                    if hit:
                        flows.append(flow(func, call, kind, hit, via))
                        continue
                if depth >= MAX_DEPTH:
                    continue
                callee = dotted(call.func).rsplit(".", 1)[-1]
                for target in functions.get(callee, [])[:3]:
                    passed = {i: o for i, a in enumerate(call.args) if (o := taint.source_in(a))}
                    if passed and target.node is not func.node:
                        shift = 1 if target.node.args.args and target.node.args.args[0].arg in ("self", "cls") else 0
                        step = {"file": func.rel, "line": call.lineno, "function": func.node.name}
                        work.append((target, {i + shift: o for i, o in passed.items()}, [*via, step], depth + 1))
    return dedupe(flows)


def flow(
    func: Function, call: ast.Call, kind: str, origin: tuple[int, str], via: list[dict[str, Any]]
) -> dict[str, Any]:
    code = func.lines[call.lineno - 1].strip() if 0 < call.lineno <= len(func.lines) else ""
    return {
        "rule": "input-to-sink", "file": func.rel, "line": call.lineno, "code": code, "sink": kind,
        "source": {"file": via[0]["file"] if via else func.rel, "line": origin[0], "what": origin[1]},
        "via": via, "why": f"untrusted input reaches a {kind} sink: {WHY[kind]}",
    }  # fmt: skip


def dedupe(flows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: dict[tuple[str, int], dict[str, Any]] = {}
    for item in flows:
        key = (item["file"], item["line"])
        if key not in out or len(item["via"]) < len(out[key]["via"]):
            out[key] = item
    return sorted(out.values(), key=lambda f: (f["file"], f["line"]))


# ---------------------------------------------------------------------------- JavaScript, TypeScript and C#

SHALLOW_SOURCE = re.compile(
    r"\breq(?:uest)?\.(?:query|params|body|headers|cookies|url|originalUrl|path|files)\b"
    r"|\bctx\.(?:request|query|params)\b|\bevent\.(?:body|queryStringParameters|pathParameters|headers)\b"
    r"|\b(?:window\.)?location\.(?:search|hash|href)\b|\bdocument\.cookie\b"
    r"|\bRequest\.(?:Query|Form|Headers|Cookies|Body|Path|QueryString|RouteValues)\b|\bHttpContext\.Request\b"
)
SHALLOW_SINKS: list[tuple[str, re.Pattern[str], bool]] = [
    # kind, the call's shape, whether only its first argument matters
    ("sql", re.compile(r"\.(?:query|execute|raw|exec|Query\w*|Execute\w*|FromSqlRaw|ExecuteSqlRaw\w*|SqlQuery\w*)"
                       r"\s*(?:<[^>()]*>)?\s*\(|\bnew\s+(?:Sql|Npgsql|MySql)Command\s*\("), True),
    ("shell", re.compile(r"\b(?:exec|execSync|spawn|spawnSync|execFile)\s*\(|\bProcess\.Start\s*\("
                         r"|\bnew\s+ProcessStartInfo\s*\("), True),
    ("path", re.compile(r"\bfs\.\w+\s*\(|\bres\.(?:sendFile|download)\s*\(|\bFile\.\w+\s*\(|\bDirectory\.\w+\s*\("
                        r"|\bPhysicalFile\s*\(|\bnew\s+FileStream\s*\("), True),
    ("outbound", re.compile(r"\bfetch\s*\(|\baxios(?:\.\w+)?\s*\(|\bgot(?:\.\w+)?\s*\(|\bhttps?\.(?:get|request)\s*\("
                            r"|\b_?(?:http|client|api|rest)\w*\.(?:Get|Post|Put|Delete|Patch|Send|Get(?:String|Stream|ByteArray))Async\s*\("
                            r"|\b_?(?:http|client|api|rest)\w*\.(?:(?:Post|Put)AsJson|GetFromJson)Async\w*\s*\(|\bWebRequest\.Create\s*\("),
     True),
    ("template", re.compile(r"\.(?:innerHTML|outerHTML)\s*=|\binsertAdjacentHTML\s*\(|\bdocument\.write\s*\("
                            r"|\bHtml\.Raw\s*\(|\bnew\s+(?:HtmlString|MarkupString)\s*\("), False),
    ("redirect", re.compile(r"\bres\.redirect\s*\(|\bRedirect(?:Permanent)?\s*\(|\blocation\.assign\s*\("), True),
    ("deserialise", re.compile(r"\beval\s*\(|\bnew\s+Function\s*\(|\bvm\.run\w*\s*\(|\bType\.GetType\s*\("
                               r"|\bActivator\.CreateInstance\s*\("), True),
]  # fmt: skip
FUNC_START = {
    "csharp": re.compile(
        r"^\s*(?:\[[^\]]*\]\s*)*(?:(?:public|private|protected|internal|static|async|override|virtual|sealed)\s+)+"
        r"(?!(?:record|class|struct|interface|enum)\b)[\w<>\[\],.? ]+?\s+(\w+)\s*\(([^)]*)\)?"
    ),
    "js": re.compile(
        r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*(\w*)\s*\(([^)]*)\)"
        r"|^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\(?([^)=]*)\)?\s*=>"
        r"|^\s*(?:public\s+|private\s+|protected\s+|static\s+|async\s+)*(\w+)\s*\(([^)]*)\)\s*(?::\s*[^{]+)?\{"
    ),
}
KEYWORDS = {"if", "for", "while", "switch", "catch", "return", "function", "using", "lock", "foreach", "new", "else"}
ASSIGN = re.compile(r"(?:\b(?:const|let|var)\s+|\b[\w<>\[\]?]+\s+)?(\w+)\s*=(?!=)\s*(.+)")
DESTRUCTURE = re.compile(r"\b(?:const|let|var)\s*\{([^}]*)\}\s*=\s*(.+)")
WORD = re.compile(r"[A-Za-z_]\w*")
NEST_PARAM = re.compile(r"@(?:Param|Query|Body|Headers|Req)\([^)]*\)\s*(\w+)")


@dataclass
class Body:
    rel: str
    lang: str
    name: str
    params: list[str]
    start: int
    lines: list[tuple[int, str]]
    action: bool = False


def blank_strings(text: str) -> str:
    """The code with string contents removed, but the interpolations of `$"..{x}.."` and template literals kept."""
    out: list[str] = []
    i, quote, interp = 0, "", False
    while i < len(text):
        ch = text[i]
        if not quote:
            if ch in "\"'`":
                quote, interp = ch, ch == "`" or (i > 0 and text[i - 1] == "$")
                out.append(ch)
            elif text.startswith("//", i):
                break
            else:
                out.append(ch)
        elif ch == "\\":
            i += 1
        elif ch == quote:
            quote = ""
            out.append(ch)
        elif interp and ch == "{":
            end = text.find("}", i)
            if end < 0:
                break
            out.append(" " + text[i + 1 : end].lstrip("{") + " ")
            i = end
        i += 1
    return "".join(out)


def split_args(text: str) -> list[str]:
    """The arguments of the call that opens at the start of TEXT (after its parenthesis), split at top-level commas."""
    args: list[str] = []
    current: list[str] = []
    depth = 0
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                break
            depth -= 1
        elif ch == "," and depth == 0:
            args.append("".join(current))
            current = []
            continue
        current.append(ch)
    args.append("".join(current))
    return [a.strip() for a in args]


def param_names(text: str, lang: str) -> list[str]:
    names = []
    for part in split_args(text):
        part = re.sub(r"=.*$", "", part).strip()
        found = NEST_PARAM.search(part)
        if found:
            names.append(found.group(1))
            continue
        words = WORD.findall(re.sub(r"\[[^\]]*\]|:.*$" if lang == "js" else r"\[[^\]]*\]", "", part))
        if words:
            names.append(words[-1] if lang == "csharp" else words[0])
    return names


def bodies(rel: str, text: str, lang: str, actions: set[int]) -> list[Body]:
    """Each function of a file with its parameters and lines, cut at the next function start (an approximation)."""
    pattern = FUNC_START["csharp" if lang == "csharp" else "js"]
    lines = text.splitlines()
    starts: list[tuple[int, str, list[str], bool]] = []
    for number, raw in enumerate(lines, 1):
        found = pattern.match(raw)
        if not found:
            continue
        groups = [g for g in found.groups()]
        name = next((g for g in groups[0::2] if g is not None), "") or ""
        if name in KEYWORDS:
            continue
        params_text = next((g for g in groups[1::2] if g is not None), "") or ""
        nest = any("@Param(" in raw or "@Body(" in raw or "@Query(" in raw for raw in lines[number - 1 : number])
        starts.append((number, name, param_names(params_text, "csharp" if lang == "csharp" else "js"), nest))
    if not starts or starts[0][0] > 1:  # the code before the first function, such as `app.get('/x', (req, res) => ...)`
        starts.insert(0, (0, "<module>", [], False))
    out = []
    for i, (number, name, params, nest) in enumerate(starts):
        end = starts[i + 1][0] - 1 if i + 1 < len(starts) else len(lines)
        body = [(n, lines[n - 1]) for n in range(max(number, 1), end + 1)]
        if number == 0:
            body.insert(0, (0, ""))  # a function's first line is its signature, which the scan skips
        out.append(Body(rel, lang, name, params, number, body, action=number in actions or nest))
    return out


def shallow_flows(all_bodies: list[Body]) -> list[dict[str, Any]]:
    by_name: dict[tuple[str, str], list[Body]] = {}
    for body in all_bodies:
        by_name.setdefault(("cs" if body.lang == "csharp" else "js", body.name), []).append(body)
    flows: list[dict[str, Any]] = []
    seen: set[tuple[str, int, frozenset[int]]] = set()
    work: list[tuple[Body, dict[int, str], list[dict[str, Any]]]] = []
    for body in all_bodies:
        start = {i: f"action parameter {p}" for i, p in enumerate(body.params)} if body.action else {}
        work.append((body, start, []))
    while work:
        body, tainted_params, via = work.pop(0)
        key = (body.rel, body.start, frozenset(tainted_params))
        if key in seen:
            continue
        seen.add(key)
        names: dict[str, tuple[int, str]] = {
            body.params[i]: (body.start, what) for i, what in tainted_params.items() if i < len(body.params)
        }

        def origin_in(text: str, number: int, names: dict[str, tuple[int, str]] = names) -> tuple[int, str] | None:
            found = SHALLOW_SOURCE.search(text)
            if found:
                return number, found.group(0)
            return next((names[w] for w in WORD.findall(text) if w in names), None)

        for number, raw in body.lines[1:] if body.lines else []:
            code = blank_strings(raw)
            if found := DESTRUCTURE.search(code):
                origin = origin_in(found.group(2), number)
                if origin:
                    for name in WORD.findall(found.group(1)):
                        names.setdefault(name, origin)
            elif (found := ASSIGN.search(code)) and not re.match(r"\s*(?:if|return|while)\b", code):
                origin = origin_in(found.group(2), number)
                if origin:
                    names.setdefault(found.group(1), origin)
            for kind, pattern, first_only in SHALLOW_SINKS:
                match = pattern.search(code)
                if not match:
                    continue
                rest = code[match.end() :]
                checked = split_args(rest)[:1] if first_only else [rest]
                origin = next((o for a in checked if (o := origin_in(a, number))), None)
                if origin:
                    flows.append({
                        "rule": "input-to-sink", "file": body.rel, "line": number, "code": raw.strip(), "sink": kind,
                        "source": {"file": via[0]["file"] if via else body.rel, "line": origin[0],
                                   "what": origin[1]},
                        "via": via, "why": f"untrusted input reaches a {kind} sink: {WHY[kind]}",
                    })  # fmt: skip
            if via:
                continue
            for call in re.finditer(r"\.?(\w+)\s*(?:<[^>()]*>)?\s*\(", code):
                targets = by_name.get(("cs" if body.lang == "csharp" else "js", call.group(1)), [])
                if not targets or len(targets) > 3:
                    continue
                passed = {i: o[1] for i, a in enumerate(split_args(code[call.end() :])) if (o := origin_in(a, number))}
                for target in targets:
                    if passed and target is not body:
                        step = {"file": body.rel, "line": number, "function": body.name}
                        work.append((target, passed, [step]))
    return dedupe(flows)
