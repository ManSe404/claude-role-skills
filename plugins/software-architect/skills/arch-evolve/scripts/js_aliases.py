#!/usr/bin/env python3
"""Resolve the path aliases of a JavaScript or TypeScript repository, so an import graph follows them.

Usage: python3 js_aliases.py [REPO]               # the aliases found, as JSON
       import js_aliases; aliases = js_aliases.load(repo, files); aliases.resolve(spec, importer, file_set)

Read from the places they are declared, each for the files under its folder:
- `tsconfig*.json` and `jsconfig.json`: `compilerOptions.paths` (relative to `baseUrl`, else to the file that sets
  them, following a relative `extends`) and a bare `baseUrl`, which makes `components/x` mean `<baseUrl>/components/x`;
- `package.json`: the `imports` field (`#lib/*`), taking the first plain target of a conditions object;
- `vite.config.*` and `vitest.config.*`: `resolve.alias` as an object or a list of `{find, replacement}`, with the
  path read from the replacement's string (`path.resolve(__dirname, './src')`, `fileURLToPath(new URL('./src', ...))`,
  `'/src'` from the project root);
- `svelte.config.*` of SvelteKit: `$lib` (`src/lib`) and `kit.alias`.

The configs are read with patterns and a tolerant JSON reader (comments and trailing commas), not run, so an alias
built in code (a loop, a variable, a regular expression) is missed and the graph says which specifiers stayed
unresolved. Read-only, standard library only, JSON on stdout.

Single source: shared/js_aliases.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

JS_EXT = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".svelte", ".vue")
SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", "bin", "obj", ".svelte-kit",
    ".next", ".nuxt", ".output",
}  # fmt: skip
TSCONFIG = re.compile(r"(?:^|/)(?:tsconfig[\w.-]*|jsconfig)\.json$")
VITE = re.compile(r"(?:^|/)(?:vite|vitest)\.config\.[cm]?[jt]s$")
SVELTE = re.compile(r"(?:^|/)svelte\.config\.[cm]?js$")
MAX_EXTENDS = 5
PATH_STRING = re.compile(r"""["'`]([\w$@~#./*-]*)["'`]""")
LINE_COMMENT = re.compile(r"(?m)^\s*//.*$")


@dataclass
class Rule:
    """One alias: `pattern` is the key, `kind` how it matches, `targets` folder-relative paths in the repository."""

    scope: str  # the folder whose files the rule applies to ("" for the root)
    pattern: str
    targets: list[str]
    kind: str  # exact, prefix (the key or key/...) or wildcard (one * in the key)
    source: str  # the file that declared it

    def match(self, spec: str) -> list[str] | None:
        if self.kind == "exact":
            return self.targets if spec == self.pattern else None
        if self.kind == "prefix":
            if spec == self.pattern or spec.startswith(self.pattern.rstrip("/") + "/"):
                rest = spec[len(self.pattern.rstrip("/")) :]
                return [t.rstrip("/") + rest for t in self.targets]
            return None
        head, _, tail = self.pattern.partition("*")
        if spec.startswith(head) and spec.endswith(tail) and len(spec) >= len(head) + len(tail):
            middle = spec[len(head) : len(spec) - len(tail)]
            return [t.replace("*", middle, 1) for t in self.targets]
        return None

    def weight(self) -> tuple[int, int]:
        """Deeper scope first, then the longest literal prefix, as TypeScript picks among its paths."""
        return (self.scope.count("/") + bool(self.scope), len(self.pattern.partition("*")[0]))


@dataclass
class Aliases:
    rules: list[Rule] = field(default_factory=list)
    base_urls: list[tuple[str, str, str]] = field(default_factory=list)  # (scope, folder, source)

    def resolve(self, spec: str, importer: str, files: set[str]) -> tuple[bool, str | None]:
        """(an alias or baseUrl matched the specifier, the repository file it points to or None)."""
        folder = PurePosixPath(importer).parent.as_posix()
        folder = "" if folder == "." else folder
        rules = sorted((r for r in self.rules if _within(folder, r.scope)), key=Rule.weight, reverse=True)
        matched = False
        for rule in rules:
            targets = rule.match(spec)
            if targets is None:
                continue
            matched = True
            for target in targets:
                found = find_file(target, files)
                if found:
                    return True, found
        if matched or spec.startswith((".", "/")):
            return matched, None
        for scope, base, _ in sorted(self.base_urls, key=lambda b: b[0].count("/") + bool(b[0]), reverse=True):
            if _within(folder, scope):
                found = find_file(_join(base, spec), files)
                if found:
                    return True, found
        return False, None

    def describe(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = [
            {"alias": r.pattern, "targets": r.targets, "kind": r.kind, "scope": r.scope or ".", "from": r.source}
            for r in self.rules
        ]
        out += [{"alias": "(baseUrl)", "targets": [b], "kind": "base", "scope": s or ".", "from": f}
                for s, b, f in self.base_urls]  # fmt: skip
        return out


def _within(folder: str, scope: str) -> bool:
    return not scope or folder == scope or folder.startswith(scope + "/")


def _join(folder: str, path: str) -> str:
    """A path inside the repository, from a folder and a path relative to it ("" for the root)."""
    joined = os.path.normpath(os.path.join(folder or ".", path)).replace(os.sep, "/")
    return "" if joined == "." else joined


def find_file(path: str, files: set[str]) -> str | None:
    """The repository file an import path names: itself, with a JS extension, its index, or .js written for .ts."""
    norm = os.path.normpath(path).replace(os.sep, "/") if path else path
    if not norm or norm.startswith(".."):
        return None
    candidates = [norm, *(norm + e for e in JS_EXT), *(f"{norm}/index{e}" for e in JS_EXT)]
    stem, dot, ext = norm.rpartition(".")
    if dot and ext in ("js", "jsx", "mjs", "cjs"):
        candidates += [f"{stem}.ts", f"{stem}.tsx", f"{stem}.mts", f"{stem}.cts"]
    return next((c for c in candidates if c in files), None)


def loose_json(text: str) -> Any:
    """JSON with // and /* */ comments and trailing commas, as tsconfig allows; None when it still does not parse."""
    out: list[str] = []
    i, n, in_string = 0, len(text), False
    while i < n:
        ch = text[i]
        if in_string:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 1
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
            out.append(ch)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            continue
        else:
            out.append(ch)
        i += 1
    cleaned = re.sub(r",(\s*[}\]])", r"\1", "".join(out))
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return None


def _tsconfig(repo: Path, rel: str, files: set[str]) -> tuple[dict[str, list[str]], str, str | None]:
    """(paths, the folder they are relative to, baseUrl folder) of a tsconfig, following relative extends."""
    chain: list[tuple[str, dict[str, Any]]] = []
    current: str | None = rel
    while current and len(chain) < MAX_EXTENDS:
        try:
            data = loose_json((repo / current).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            break
        if not isinstance(data, dict):
            break
        chain.append((current, data))
        parent = data.get("extends")
        parent = parent[0] if isinstance(parent, list) and parent else parent
        if not isinstance(parent, str) or not parent.startswith("."):
            break  # a package's config (@tsconfig/...) lies in node_modules
        target = _join(PurePosixPath(current).parent.as_posix(), parent)
        target = target if target.endswith(".json") else target + ".json"
        current = target if target in files else None
    paths: dict[str, list[str]] = {}
    paths_dir = ""
    base: str | None = None
    for path, data in reversed(chain):  # the base first, so the leaf overrides
        options = data.get("compilerOptions")
        if not isinstance(options, dict):
            continue
        folder = PurePosixPath(path).parent.as_posix()
        folder = "" if folder == "." else folder
        if isinstance(options.get("baseUrl"), str):
            base = _join(folder, options["baseUrl"])
        if isinstance(options.get("paths"), dict):
            paths = {
                k: [v for v in vs if isinstance(v, str)] for k, vs in options["paths"].items() if isinstance(vs, list)
            }
            paths_dir = folder
    return paths, base if base is not None else paths_dir, base


def _first_target(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in ("import", "default", "node", "require", *value):
            found = _first_target(value.get(key))
            if found:
                return found
    if isinstance(value, list):
        return next((t for t in map(_first_target, value) if t), None)
    return None


def _replacement(value: str) -> str | None:
    """The path a Vite or SvelteKit alias value names: its strings joined (`resolve(__dirname, 'src', 'lib')`)."""
    strings = [s for s in PATH_STRING.findall(value) if s and not s.startswith(("node:", "http"))]
    if not strings:
        return None
    head = strings[0]
    return "/".join([head, *(s.strip("./") for s in strings[1:])]) if len(strings) > 1 else head


def _split(block: str, sep: str) -> list[str]:
    """The parts of a JavaScript object or list body split at `sep` outside strings and brackets."""
    parts: list[str] = []
    depth, quote, start = 0, "", 0
    for i, ch in enumerate(block):
        if quote:
            if ch == quote and block[i - 1] != "\\":
                quote = ""
        elif ch in "'\"`":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == sep and depth == 0:
            parts.append(block[start:i])
            start = i + 1
            if sep == ":":
                break
    parts.append(block[start:])
    return [part.strip() for part in parts if part.strip()]


def _pairs(body: str) -> dict[str, str]:
    """key -> value text of a JavaScript object body, keys unquoted."""
    out: dict[str, str] = {}
    for entry in _split(body, ","):
        key_value = _split(entry, ":")
        if len(key_value) == 2:
            out[key_value[0].strip("'\"` ")] = key_value[1]
    return out


def _block(text: str, key: str) -> tuple[str, str]:
    """The bracket and the text of the object or list that follows `key:` (alias: { ... } or alias: [ ... ])."""
    found = re.search(rf"\b{key}\s*:\s*([{{\[])", text)
    if not found:
        return "", ""
    opening = found.group(1)
    closing = "}" if opening == "{" else "]"
    depth, start = 0, found.end() - 1
    for i in range(start, len(text)):
        if text[i] == opening:
            depth += 1
        elif text[i] == closing:
            depth -= 1
            if depth == 0:
                return opening, text[start + 1 : i]
    return opening, text[start + 1 :]


def _config_rules(text: str, folder: str, source: str, key: str) -> list[Rule]:
    """The aliases of a Vite or SvelteKit config: an object of alias -> path, or a list of {find, replacement}."""
    opening, body = _block(LINE_COMMENT.sub("", text), key)
    entries: list[tuple[str, str]] = []
    if opening == "[":
        for item in _split(body, ","):
            pairs = _pairs(item.strip("{} \n"))
            find = pairs.get("find", "")
            if find[:1] in "'\"`" and "replacement" in pairs:  # a regular expression in find is not followed
                entries.append((find.strip("'\"`"), pairs["replacement"]))
    else:
        entries = list(_pairs(body).items())
    rules: list[Rule] = []
    for alias, value in entries:
        target = _replacement(value)
        if alias and target is not None:
            kind = "wildcard" if "*" in alias else "prefix"
            rules.append(Rule(folder, alias, [_join(folder, target.lstrip("/"))], kind, source))
    return rules


def load(repo: Path, files: list[str]) -> Aliases:
    """Every alias the repository declares, each scoped to the folder of the file that declares it."""
    known = set(files)
    aliases = Aliases()
    for rel in files:
        if any(part in SKIP_DIRS for part in PurePosixPath(rel).parts):
            continue
        folder = PurePosixPath(rel).parent.as_posix()
        folder = "" if folder == "." else folder
        if TSCONFIG.search(rel):
            paths, root, base = _tsconfig(repo, rel, known)
            for pattern, targets in paths.items():
                kind = "wildcard" if "*" in pattern else "exact"
                aliases.rules.append(Rule(folder, pattern, [_join(root, t) for t in targets], kind, rel))
            if base is not None:
                aliases.base_urls.append((folder, base, rel))
            continue
        if not (rel.endswith("package.json") or VITE.search(rel) or SVELTE.search(rel)):
            continue
        try:
            text = (repo / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if rel.endswith("package.json"):
            data = loose_json(text)
            imports = data.get("imports") if isinstance(data, dict) else None
            for pattern, value in (imports or {}).items() if isinstance(imports, dict) else []:
                target = _first_target(value)
                if isinstance(pattern, str) and pattern.startswith("#") and target:
                    kind = "wildcard" if "*" in pattern else "exact"
                    aliases.rules.append(Rule(folder, pattern, [_join(folder, target)], kind, rel))
        elif VITE.search(rel):
            aliases.rules += _config_rules(text, folder, rel, "alias")
        else:
            if "@sveltejs/kit" in text or "kit:" in text:
                aliases.rules.append(Rule(folder, "$lib", [_join(folder, "src/lib")], "prefix", rel))
            aliases.rules += _config_rules(text, folder, rel, "alias")
    unique: dict[tuple[str, str], Rule] = {}
    for rule in aliases.rules:
        unique.setdefault((rule.scope, rule.pattern), rule)
    aliases.rules = list(unique.values())
    aliases.base_urls = list({(scope, base): (scope, base, rel) for scope, base, rel in aliases.base_urls}.values())
    return aliases


def list_files(repo: Path) -> list[str]:
    found: list[str] = []
    for root, dirs, names in os.walk(repo):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        found.extend((Path(root) / n).relative_to(repo).as_posix() for n in sorted(names))
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repo", nargs="?", default=".", type=Path)
    args = parser.parse_args(argv)
    if not args.repo.is_dir():
        print(f"{args.repo}: not a folder", file=sys.stderr)
        return 2
    repo = args.repo.resolve()
    json.dump({"aliases": load(repo, list_files(repo)).describe()}, sys.stdout, indent=1)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
