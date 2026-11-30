#!/usr/bin/env python3
"""List what a threat model of a repository starts from: the entry points, the trust boundaries the code and its
configuration show, and the assets behind them.

Usage: python3 threat_surface.py REPO

- `deployables`: what runs, from containers.py (Compose services, their ports and what they depend on).
- `entry_points`: routes with the authentication each declares, servers that listen, queue consumers and publishers,
  the tables, folders and schedules a worker polls, published ports and command lines, from entry_points.py.
- `boundaries`: each candidate crossing of a trust boundary, with its kind and the places that show it:
    ingress            from outside to a deployable that publishes a port or answers routes
    cloud-ingress      from the internet to a public cloud resource, when the repository has infrastructure code
                       (cloud_inventory.py's exposure; nothing when it has none)
    service-to-service one deployable calling another by its service name
    to-store           a deployable using a database, cache, broker or object store
    to-queue, from-queue  publishing to a broker, consuming from one
    polled             a worker taking its input from a table it polls, a folder it watches or a schedule that starts it
    to-outside         a call to a host outside the repository
    command-line       a console script or `__main__` module the operator runs
- `assets`: the stores, the settings named like secrets (names only, never values) and the field names that look
  like personal data (names only), each with where.

A boundary is a place to read, not a finding: the threat model decides which crossings matter and what guards them.
Settings, `.env` files, `*.tfvars` and state files are never opened; no value is printed. Read-only, standard library
only, JSON on stdout. It never calls a cloud or the network.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import containers
import entry_points

IAC = re.compile(r"\.(tf|bicep)$|(^|/)azuredeploy[\w.-]*\.json$|cloudformation[\w.-]*\.ya?ml$|(^|/)template\.ya?ml$")
URL_HOST = re.compile(r"""["'`=]\s*https?://([A-Za-z][\w.-]*)(?::\d+)?""")
LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "www.w3.org", "schemas.microsoft.com", "json-schema.org"}
SECRET_NAME = re.compile(
    r"(?i)password|passwd|pwd|(?:^|_)pass(?:$|_)|secret|token|api_?key|access_?key|private_?key|client_?secret"
    r"|credential|conn(?:ection)?_?str|database_url|_dsn$|queue_url|amqp|redis_url"
)
PERSONAL = re.compile(
    r"\b(e_?mail|phone|mobile|address|recipient|sender|first_?name|last_?name|full_?name|birth_?date|date_?of_?birth"
    r"|iban|ssn|jmbg|passport|national_?id|tax_?id)\b",
    re.IGNORECASE,
)
CODE = {".py", ".cs", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".java", ".go", ".sql"}
MAX_PLACES = 3
ENTRY_KINDS = ("routes", "listeners", "consumers", "publishers", "pollers", "ports", "commands", "auth_setup")
POLLED = {
    "table": "takes its jobs from a table it polls",
    "folder": "reads the files dropped in a folder it watches",
    "schedule": "a scheduler starts it to pull its input",
}


def first_project(projects: list[dict[str, Any]]) -> str | None:
    """The project an unowned ingress most likely belongs to: a web project first; a .NET one has a path, no name."""
    if not projects:
        return None
    project = next((p for p in projects if p.get("kind") == "web"), projects[0])
    return str(project.get("name") or PurePosixPath(str(project.get("path", ""))).stem) or None


def where(item: dict[str, Any]) -> dict[str, Any]:
    return {"file": item["file"], "line": item["line"]}


def boundary(
    kind: str, source: str, target: str, how: str, evidence: list[dict[str, Any]], **extra: Any
) -> dict[str, Any]:
    return {"kind": kind, "from": source, "to": target, "how": how, "evidence": evidence[:MAX_PLACES], **extra}


def group_pollers(pollers: list[dict[str, Any]]) -> dict[tuple[str, str], list[dict[str, Any]]]:
    """The pollers by the deployable that runs them and the kind of input they take."""
    out: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for item in pollers:
        out[(str(item["deployable"]), str(item["kind"]))].append(item)
    return out


def outside_hosts(repo: Path, files: list[str], services: set[str]) -> dict[str, list[dict[str, Any]]]:
    """Hosts named in URLs in the code and the Compose files, other than the deployables' own names."""
    found: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rel in files:
        name = PurePosixPath(rel).name.lower()
        if PurePosixPath(rel).suffix.lower() not in CODE and not name.startswith(("docker-compose", "compose")):
            continue
        if entry_points.is_test(rel):
            continue
        text = entry_points.read(repo / rel) or ""
        for number, line in enumerate(text.splitlines(), 1):
            for match in URL_HOST.finditer(line):
                host = match.group(1).lower()
                if host not in services and host not in LOCAL_HOSTS and "." in host:
                    found[host].append({"file": rel, "line": number})
    return dict(sorted(found.items()))


def compose_line(repo: Path, compose_files: list[str], service: str, dep: str) -> list[dict[str, Any]]:
    """Where a Compose service lists DEP under depends_on."""
    for rel in compose_files:
        lines = (entry_points.read(repo / rel) or "").splitlines()
        start = next((i for i, raw in enumerate(lines) if raw.strip() == f"{service}:"), None)
        if start is None:
            continue
        for number in range(start + 1, len(lines)):
            raw = lines[number]
            if raw.strip() and len(raw) - len(raw.lstrip()) <= len(lines[start]) - len(lines[start].lstrip()):
                break
            if re.search(rf"(?:^-\s*|[\[,]\s*)['\"]?{re.escape(dep)}['\"]?\s*(?::|,|\]|$)", raw.strip()):
                return [{"file": rel, "line": number + 1}]
    return []


def cloud_exposure(repo: Path, files: list[str]) -> dict[str, Any] | None:
    """The public resources and the paths from the internet, when the repository holds infrastructure code."""
    if not any(IAC.search(rel) for rel in files):
        return None
    try:
        import cloud_inventory

        inv = cloud_inventory.run(repo, None, None, False)
    except (ImportError, SystemExit, Exception) as exc:
        return {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    exposure = inv["exposure"]
    return {
        "providers": inv["providers"],
        "resources": inv["summary"]["resources"],
        "public": exposure["public"],
        "restricted": len(exposure["restricted"]),
        "stops": exposure["stops"],
        "permissive_rules": exposure["permissive_rules"],
        "reach": exposure["reach"][:20],
    }


def personal_fields(repo: Path, files: list[str]) -> list[dict[str, Any]]:
    seen: dict[str, list[str]] = defaultdict(list)
    for rel in files:
        if PurePosixPath(rel).suffix.lower() not in CODE or entry_points.is_test(rel):
            continue
        text = entry_points.read(repo / rel) or ""
        for match in PERSONAL.finditer(text):
            name = match.group(1).lower().replace("_", "")
            if rel not in seen[name]:
                seen[name].append(rel)
    return [{"name": name, "files": rels[:MAX_PLACES], "file_count": len(rels)} for name, rels in sorted(seen.items())]


def surface(repo: Path) -> dict[str, Any]:
    repo = repo.resolve()
    inv = containers.inventory(repo)
    ep = entry_points.find(repo, inventory=inv)
    files = entry_points.list_files(repo)
    deployables = inv["deployables"]
    names = {d["name"] for d in deployables}
    stores = {d["name"]: d["kind"] for d in deployables if d["kind"] not in ("built here", "image")}
    boundaries: list[dict[str, Any]] = []

    owners = sorted({str(e["deployable"]) for k in ("routes", "listeners") for e in ep[k]})
    for name in owners:
        routes = [r for r in ep["routes"] if str(r["deployable"]) == name]
        ports = [p for p in ep["ports"] if str(p["deployable"]) == name and p["published"]]
        listeners = [x for x in ep["listeners"] if str(x["deployable"]) == name]
        auth = {s: sum(1 for r in routes if r["auth"] == s) for s in ("declared", "global", "anonymous", "none")}
        how = ", ".join(filter(None, [
            f"{len(routes)} routes" if routes else "",
            "published ports " + " ".join(str(p["port"]) for p in ports) if ports else "",
            "binds " + ", ".join(f"{x['host']}:{x['port']}" for x in listeners if x.get("host")) if any(
                x.get("host") for x in listeners) else "",
        ]))  # fmt: skip
        target = name if name != "None" else first_project(inv["projects"]) or repo.name
        evidence = [where(e) for e in [*ports, *listeners, *routes]]
        boundaries.append(boundary("ingress", "outside", target or repo.name, how, evidence, routes_by_auth=auth))
    for service in deployables:
        published = [p for p in service["ports"] if ":" in str(p)]
        if published and service["name"] not in owners:
            evidence = [where(p) for p in ep["ports"] if p["deployable"] == service["name"] and p["published"]]
            boundaries.append(boundary("ingress", "outside", service["name"], "published ports " + " ".join(published),
                                       evidence, routes_by_auth=None))  # fmt: skip
    for service in deployables:
        for dep in service["depends_on"]:
            if dep in stores:
                evidence = compose_line(repo, inv["compose_files"], service["name"], dep)
                boundaries.append(boundary("to-store", service["name"], dep, stores[dep], evidence))
    for call in inv["calls_between_services"]:
        boundaries.append(
            boundary("service-to-service", call["from"], call["to"], "HTTP by service name", call["where"])
        )
    brokers = [n for n, k in stores.items() if k == "broker"]
    for kind, key, arrow in (("to-queue", "publishers", "publishes"), ("from-queue", "consumers", "consumes")):
        by_owner: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in ep[key]:
            by_owner[str(item["deployable"])].append(item)
        for owner, items in sorted(by_owner.items()):
            broker = brokers[0] if len(brokers) == 1 else "broker"
            topics = sorted({str(i["name"]) for i in items if i.get("name")})
            how = f"{arrow} {', '.join(topics)}" if topics else arrow
            pair = (owner, broker) if kind == "to-queue" else (broker, owner)
            boundaries.append(boundary(kind, pair[0], pair[1], how, [where(i) for i in items]))
    for (owner, kind), items in sorted(group_pollers(ep["pollers"]).items()):
        polled = sorted({str(i["name"]) for i in items if i.get("name")})
        source = f"{kind} {', '.join(polled)}" if polled else kind
        target = owner if owner != "None" else repo.name
        boundaries.append(boundary("polled", source, target, POLLED[kind], [where(i) for i in items]))
    hosts = outside_hosts(repo, files, names)
    folders = containers.owners({d["name"]: {"build": d["build"]} for d in deployables}, inv["projects"])
    for host, places in hosts.items():
        owner = next((o for p in places if (o := containers.owner_of(p["file"], folders))), repo.name)
        boundaries.append(boundary("to-outside", owner, host, "outbound call", places))
    for command in ep["commands"]:
        boundaries.append(boundary("command-line", "operator", str(command["deployable"] or repo.name),
                                   f"{command['kind']} {command['name']}", [where(command)]))  # fmt: skip
    cloud = cloud_exposure(repo, files)
    for res in (cloud or {}).get("public", []):
        boundaries.append(boundary("cloud-ingress", "internet", res["name"] or res["id"], res["why"],
                                   [where(res)], anonymous=res["anonymous"]))  # fmt: skip
    for number, item in enumerate(boundaries, 1):
        item["id"] = f"B{number}"
    secrets = sorted(n for n in inv["settings_read"] if SECRET_NAME.search(n))
    secrets += sorted({s for d in deployables for s in d["settings"] if SECRET_NAME.search(s)} - set(secrets))
    return {
        "repo": repo.name,
        "deployables": deployables,
        "entry_points": {k: ep[k] for k in ENTRY_KINDS},
        "boundaries": boundaries,
        "outside_systems": [{"host": h, "places": p[:MAX_PLACES]} for h, p in hosts.items()],
        "assets": {
            "stores": [{"name": n, "kind": k} for n, k in sorted(stores.items())],
            "secrets_by_name": secrets,
            "personal_fields": personal_fields(repo, files),
        },
        "cloud": cloud,
        "counts": {
            **ep["counts"],
            "deployables": len(deployables),
            "boundaries": len(boundaries),
            "boundaries_by_kind": dict(sorted(Counter(b["kind"] for b in boundaries).items())),
            "outside_systems": len(hosts),
        },
        "note": "A boundary is a place to read, not a finding. Read the code at each one before you name a threat; a "
        "guard the patterns miss (a gateway, a proxy, a network rule outside the repository) is an open question, not "
        "a gap.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List the entry points, trust boundaries and assets of a repository.")
    parser.add_argument("repo", nargs="?", default=".", type=Path)
    args = parser.parse_args(argv)
    if not args.repo.is_dir():
        print(f"{args.repo} is not a directory", file=sys.stderr)
        return 2
    json.dump(surface(args.repo), sys.stdout, indent=1, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
