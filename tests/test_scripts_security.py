"""The entry-point finder, the security scan and the threat surface, on the fixtures and on planted repositories."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import build_fixture
import pytest
from conftest import ROOT, SKILLS, load, make_repo, run_json

ENTRY = ROOT / "shared" / "entry_points.py"
SCAN = SKILLS / "security-audit" / "scripts" / "security_scan.py"
SURFACE = SKILLS / "threat-model" / "scripts" / "threat_surface.py"
scan = load(SCAN)

PLANTED = {
    "app/views.py": """import hashlib
import pickle
import random
import subprocess

import jwt
import requests
from flask import Flask, redirect, render_template_string, request

app = Flask(__name__)
API_TOKEN = "s3cr3tvalue12345"


@app.route("/search")
def search():
    term = request.args.get("q")
    db.execute(f"SELECT * FROM items WHERE name = '{term}'")
    return render_template_string(term)


@app.post("/run")
@login_required
def run():
    cmd = request.json["cmd"]
    subprocess.run(cmd, shell=True)
    return redirect(request.args["next"])


@app.get("/fetch")
def fetch():
    url = request.args["url"]
    return requests.get(url, verify=False, timeout=5).text


def reset_token():
    return str(random.randint(100000, 999999))


def digest(password):
    return hashlib.md5(password.encode()).hexdigest()


def check(token, expected_token):
    return token == expected_token


def load(blob):
    return pickle.loads(blob)


def decode(raw):
    return jwt.decode(raw, options={"verify_signature": False})


app.run(debug=True)
""",
    "web/server.js": """const express = require('express');
const app = express();
app.use(cors());
app.get('/users', (req, res) => {
  db.query(`SELECT * FROM users WHERE id = ${req.query.id}`);
});
app.post('/admin', requireAuth, (req, res) => {
  res.redirect(req.body.next);
});
const apiKey = "abcd1234efgh5678";
const h = crypto.createHash('md5');
https.request({ host: 'x', rejectUnauthorized: false });
app.listen(3000);
""",
    "Api/Controllers/OrdersController.cs": """using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class OrdersController : ControllerBase
{
    [HttpGet("{id}")]
    public IActionResult Get(string id)
    {
        var rows = _db.Query<Order>($"SELECT * FROM orders WHERE id = '{id}'");
        return Ok(rows);
    }

    [AllowAnonymous]
    [HttpPost("import")]
    public IActionResult Import(string payload)
    {
        var settings = new JsonSerializerSettings { TypeNameHandling = TypeNameHandling.All };
        return Ok();
    }
}

public class PingController : ControllerBase
{
    [HttpGet("/ping")]
    public IActionResult Ping()
    {
        var md5 = MD5.Create();
        return Ok();
    }
}
""",
    "Api/Program.cs": """var app = builder.Build();
app.MapGet("/health", () => "ok");
app.MapGet("/me", () => "me").RequireAuthorization();
app.Run();
""",
    "Api/appsettings.json": '{"ConnectionStrings": {"Db": "Server=x;Database=y;User Id=sa;Password=Sup3rS3cret!;"}}\n',
    "templates/page.html": "<p>{{ body | safe }}</p>\n",
    "certs/server.key": "not a key\n",
}
SECRETS = ("s3cr3tvalue12345", "abcd1234efgh5678", "Sup3rS3cret!", "change-me")


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> Path:
    repo = make_repo(tmp_path_factory.mktemp("planted") / "shop", PLANTED)
    (repo / ".env").write_text("SECRET_VALUE=hunter2hunter2\n", encoding="utf-8")
    import subprocess

    subprocess.run(["git", "add", "-f", ".env"], cwd=repo, check=True)
    return repo


@pytest.fixture(scope="module")
def planted_scan(planted: Path) -> dict[str, Any]:
    result: dict[str, Any] = run_json(SCAN, str(planted))
    return result


def places(result: dict[str, Any], rule: str) -> list[tuple[str, int]]:
    return [(h["file"], h["line"]) for h in result["hits"] if h["rule"] == rule]


# ---------------------------------------------------------------------------- entry_points.py


def test_entry_points_of_the_logistics_fixture(logistics_repo: Path) -> None:
    out = run_json(ENTRY, str(logistics_repo))
    routes = {(r["deployable"], r["method"], r["path"]): r for r in out["routes"]}
    assert len(routes) == 11 and out["counts"]["routes_by_auth"]["none"] == 11
    assert routes[("api", "POST", "/api/invoices/{number}/credit")]["handler"] == "InvoicesController.Credit"
    assert routes[("api", "POST", "/api/invoices/{number}/credit")]["line"] == 32
    assert routes[("worker", "POST", "/track")]["framework"] == "http.server"
    published = {p["deployable"]: p["port"] for p in out["ports"] if p["published"]}
    assert published == {"api": "8080:8080", "web": "4200:4200", "worker": "8081:8081"}
    assert [(c["deployable"], c["call"]) for c in out["consumers"]] == [("worker", "basic_consume")]
    assert {p["name"] for p in out["publishers"]} >= {"shipment.booked", "shipment.delivered"}
    worker = next(x for x in out["listeners"] if x["deployable"] == "worker")
    assert (worker["host"], worker["port"]) == ("0.0.0.0", "PORT")
    assert out["auth_setup"] == []


def test_entry_points_of_an_http_server_handler(acme: Path) -> None:
    out = run_json(ENTRY, str(acme))
    assert [(r["method"], r["path"]) for r in out["routes"]] == [("GET", "/health"), ("GET", "/orders/*")]
    assert [c["kind"] for c in out["commands"]] == ["console script"]


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        ({"app.py": "@app.get('/a')\n@login_required\ndef a(): ...\n"}, {"/a": "declared"}),
        ({"api.py": "@router.get('/me')\ndef me(user=Depends(get_current_user)): ...\n"}, {"/me": "declared"}),
        (
            {"api.py": "app = FastAPI(dependencies=[Depends(verify_token)])\n@app.get('/x')\ndef x(): ...\n"},
            {"/x": "global"},
        ),
        ({"h.py": "class H(BaseHTTPRequestHandler):\n    def do_GET(self):\n"
                  "        self.headers.get('Authorization')\n"}, {"*": "declared"}),
        ({"server.ts": "app.use(authenticate);\napp.get('/open', handler);\n"}, {"/open": "global"}),
        (
            {"orders.controller.ts": "@UseGuards(AuthGuard)\n@Controller('orders')\nexport class O {\n"
             "  @Get(':id')\n  one() {}\n  @Public()\n  @Get()\n  all() {}\n}\n"},
            {"/orders/:id": "declared", "/orders": "anonymous"},
        ),
        ({"app/api/items/route.ts": "export async function GET() {}\n"}, {"/api/items": "none"}),
        (
            {"Program.cs": "builder.Services.AddAuthorization(o => o.FallbackPolicy = policy);\n"
             "app.MapGet(\"/a\", () => 1);\napp.MapGet(\"/b\", () => 2).AllowAnonymous();\n"},
            {"/a": "global", "/b": "anonymous"},
        ),
        (
            {"Program.cs": "var api = app.MapGroup(\"/api\").RequireAuthorization();\napi.MapGet(\"/x\", () => 1);\n"},
            {"/api/x": "declared"},
        ),
    ],
)  # fmt: skip
def test_routes_say_how_they_are_guarded(tmp_path: Path, files: dict[str, str], expected: dict[str, str]) -> None:
    out = run_json(ENTRY, str(make_repo(tmp_path / "repo", files)))
    assert {r["path"]: r["auth"] for r in out["routes"]} == expected


def test_kubernetes_and_dockerfile_ports(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {
        "k8s/ingress.yaml": "apiVersion: networking.k8s.io/v1\nkind: Ingress\nmetadata:\n  name: web\n",
        "k8s/svc.yaml": "apiVersion: v1\nkind: Service\nspec:\n  type: LoadBalancer\n",
        "Dockerfile": "FROM python:3.12\nEXPOSE 8000 9000\n",
        "tests/test_app.py": "@app.get('/not-an-entry')\ndef t(): ...\n",
    })  # fmt: skip
    out = run_json(ENTRY, str(repo))
    kinds = sorted((p["kind"], p["published"]) for p in out["ports"])
    assert kinds == [("dockerfile EXPOSE", False), ("dockerfile EXPOSE", False), ("kubernetes Ingress", True),
                     ("kubernetes Service LoadBalancer", True)]  # fmt: skip
    assert out["routes"] == []  # test files are no entry points


def test_the_pollers_say_what_input_a_worker_pulls(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {
        "worker.py": 'row = conn.execute("SELECT id, payload FROM job_queue ORDER BY id LIMIT 1").fetchone()\n',
        "listen.py": 'cur.execute("LISTEN new_orders")\n',
        "intake.py": "for path in Path(settings.inbox).iterdir():\n    handle(path)\n",
        "pull.py": "schedule.every(10).minutes.do(pull_rates)\n",
        "store.py": "from jobs import run\nrows = db.execute('SELECT * FROM chunks')\n# SELECT id FROM jobs\n",
        "tests/test_worker.py": 'conn.execute("SELECT id FROM jobs")\n',
    })  # fmt: skip
    out = run_json(ENTRY, str(repo))
    assert [(p["file"], p["line"], p["kind"], p["name"]) for p in out["pollers"]] == [
        ("intake.py", 1, "folder", None),
        ("listen.py", 1, "table", "new_orders"),
        ("pull.py", 1, "schedule", None),
        ("worker.py", 1, "table", "job_queue"),
    ]
    assert out["counts"]["pollers"] == 4 and out["consumers"] == [] and out["routes"] == []


def test_the_surface_draws_the_table_a_worker_polls(tmp_path: Path) -> None:
    """acme-index takes no request and consumes no broker, but its worker takes its jobs from a table of the tenant's
    SQLite file: whoever can write that file decides which path the worker parses."""
    build_fixture.build("acme-index", tmp_path / "acme-index")
    out = run_json(SURFACE, str(tmp_path / "acme-index"))
    [polled] = [b for b in out["boundaries"] if b["kind"] == "polled"]
    assert (polled["from"], polled["to"]) == ("table jobs", "acme-index")
    assert polled["evidence"] == [{"file": "src/acme_index/worker.py", "line": 71}]
    assert out["entry_points"]["pollers"][0]["name"] == "jobs"


# ---------------------------------------------------------------------------- security_scan.py


def test_every_category_finds_its_planted_problem(planted_scan: dict[str, Any]) -> None:
    hits = planted_scan
    assert places(hits, "jwt-unverified") == [("app/views.py", 52)]
    assert places(hits, "cors-any") == [("web/server.js", 3)]
    assert places(hits, "debug-mode") == [("app/views.py", 55)]
    assert places(hits, "plain-compare") == [("app/views.py", 44)]
    assert places(hits, "sql-interpolated") == [("Api/Controllers/OrdersController.cs", 11)]
    assert set(places(hits, "template-unsafe")) == {("app/views.py", 18), ("templates/page.html", 1)}
    assert places(hits, "unsafe-deserialise") == [("Api/Controllers/OrdersController.cs", 19)]
    assert len(places(hits, "weak-hash")) == 3 and places(hits, "insecure-random") == [("app/views.py", 36)]
    assert set(places(hits, "tls-verify-off")) == {("app/views.py", 32), ("web/server.js", 12)}
    assert places(hits, "secret-in-code") == [("web/server.js", 10)]
    assert places(hits, "config-secret") == [("Api/appsettings.json", 1)]
    assert set(places(hits, "secret-file")) == {(".env", 0), ("certs/server.key", 0)}
    md5 = next(h for h in hits["hits"] if h["rule"] == "weak-hash" and h["file"] == "app/views.py")
    assert md5["sensitive"] is True  # a password's name is next to it


def test_code_audit_s_rules_are_imported_and_marked(planted_scan: dict[str, Any]) -> None:
    from_audit = {h["rule"] for h in planted_scan["hits"] if h.get("from") == "audit_scan.py"}
    assert from_audit == {"sql-concat", "shell-input", "secret-literal", "unsafe-load"}
    assert all(scan.RULES[rule] == category for rule, category in scan.FROM_AUDIT.items())


def test_routes_without_authentication_and_the_flows(planted_scan: dict[str, Any]) -> None:
    assert planted_scan["routes"] == {"total": 10, "declared": 4, "global": 0, "anonymous": 1, "none": 5}
    unguarded = {h["route"] for h in planted_scan["hits"] if h["rule"] == "route-no-auth"}
    assert unguarded == {"GET /ping", "GET /health", "GET /search", "GET /fetch", "GET /users"}
    flows = {(h["file"], h["line"]): (h["sink"], h["source"]["what"]) for h in planted_scan["hits"]
             if h["rule"] == "input-to-sink"}  # fmt: skip
    assert flows == {
        ("Api/Controllers/OrdersController.cs", 11): ("sql", "action parameter id"),
        ("app/views.py", 17): ("sql", "request.args.get"),
        ("app/views.py", 18): ("template", "request.args.get"),
        ("app/views.py", 25): ("shell", "request.json"),
        ("app/views.py", 26): ("redirect", "request.args"),
        ("app/views.py", 32): ("outbound", "request.args"),
        ("web/server.js", 5): ("sql", "req.query"),
        ("web/server.js", 8): ("redirect", "req.body"),
    }


def test_no_secret_value_is_printed_and_no_env_file_is_read(planted_scan: dict[str, Any]) -> None:
    text = json.dumps(planted_scan)
    assert not any(value in text for value in (*SECRETS, "hunter2hunter2"))
    assert all(h["code"] == "(line not shown)" for h in planted_scan["hits"] if h["category"] == "secrets")
    assert planted_scan["secrets"]["count"] == 5 and planted_scan["secrets"]["placeholders"] == 0


def test_a_flow_follows_calls_across_functions(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "repo", {
        "svc/handler.py": "from svc.store import save\n\n@app.post('/notes')\ndef create(title):\n    save(title)\n",
        "svc/store.py": "def save(name):\n    query = 'INSERT INTO notes VALUES (' + name + ')'\n"
                        "    cursor.execute(query)\n",
        "svc/safe.py": "def keep(name):\n    cursor.execute('INSERT INTO notes VALUES (?)', (name,))\n",
    })  # fmt: skip
    out = run_json(SCAN, str(repo))
    (flow,) = [h for h in out["hits"] if h["rule"] == "input-to-sink"]
    assert (flow["file"], flow["line"], flow["sink"]) == ("svc/store.py", 3, "sql")
    assert flow["source"] == {"file": "svc/handler.py", "line": 4, "what": "route parameter title"}
    assert flow["via"] == [{"file": "svc/handler.py", "line": 5, "function": "create"}]


def test_the_scan_of_the_logistics_fixture_is_the_example_s(logistics_repo: Path) -> None:
    out = run_json(SCAN, str(logistics_repo))
    record = json.loads((SKILLS / "security-audit" / "references" / "example-record.json").read_text("utf-8"))
    assert sum(out["counts"].values()) == record["facts"]["hits"] == 21
    assert out["categories"] == record["facts"]["hits_by_category"]
    assert {k: out["routes"][k] for k in record["facts"]["routes"]} == record["facts"]["routes"]
    assert (out["secrets"]["count"], out["secrets"]["placeholders"]) == (6, 6)
    assert [h["line"] for h in out["hits"] if h["rule"] == "config-secret"] == [7, 8, 25, 26, 37, 43]
    assert len(out["outbound"]) == record["facts"]["outbound_calls"] and out["allow_list_seen"] == []
    assert "change-me" not in json.dumps(out)


def test_a_line_shown_has_its_credentials_hidden() -> None:
    assert scan.safe('url = "amqp://acme:hunter2@queue:5672/"') == 'url = "amqp://acme:<hidden>@queue:5672/"'
    assert "Pw0rd" not in scan.safe('cs = "Server=x;Password=Pw0rd;"')
    assert "ghp_" not in scan.safe("token = 'ghp_" + "a" * 36 + "'")


# ---------------------------------------------------------------------------- threat_surface.py


def test_an_ingress_no_deployable_owns_is_named_after_the_web_project(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {
        "Lib/Lib.csproj": '<Project Sdk="Microsoft.NET.Sdk"></Project>\n',
        "Web/Web.csproj": '<Project Sdk="Microsoft.NET.Sdk.Web"></Project>\n',
        "Web/Program.cs": 'var app = builder.Build();\napp.MapGet("/ping", () => "ok");\n',
        "Tools/Program.cs": 'var app = WebApplication.Create();\napp.MapGet("/tool", () => "ok");\n',
    })  # fmt: skip
    out = run_json(SURFACE, str(repo))
    assert {b["to"] for b in out["boundaries"] if b["kind"] == "ingress"} == {"Web"}


def test_the_surface_of_the_logistics_fixture_is_the_example_s(logistics_repo: Path) -> None:
    out = run_json(SURFACE, str(logistics_repo))
    record = json.loads((SKILLS / "threat-model" / "references" / "example-record.json").read_text("utf-8"))
    assert len(out["boundaries"]) == record["facts"]["crossings"] == 15
    assert out["counts"]["boundaries_by_kind"] == record["facts"]["crossings_by_kind"]
    by_id = {b["id"]: b for b in out["boundaries"]}
    assert (by_id["B1"]["kind"], by_id["B1"]["to"], by_id["B1"]["routes_by_auth"]["none"]) == ("ingress", "api", 10)
    assert (by_id["B2"]["to"], by_id["B2"]["evidence"][0]) == ("worker", {"file": "docker-compose.yml", "line": 23})
    assert {(b["from"], b["to"]) for b in out["boundaries"] if b["kind"] == "to-store"} == {
        ("api", "db"), ("api", "queue"), ("worker", "db"), ("worker", "queue")
    }  # fmt: skip
    assert {b["to"] for b in out["boundaries"] if b["kind"] == "to-outside"} == {"carrier.example.com",
                                                                                 "notify.example.com"}  # fmt: skip
    assert out["assets"]["secrets_by_name"] == ["ACME_DATABASE_URL", "ACME_QUEUE_URL", "POSTGRES_PASSWORD",
                                                "RABBITMQ_DEFAULT_PASS"]  # fmt: skip
    assert {f["name"] for f in out["assets"]["personal_fields"]} == {"address", "recipient", "sender"}
    assert out["cloud"] is None and "change-me" not in json.dumps(out)


def test_the_surface_takes_cloud_ingress_from_the_infrastructure_code(cloud_repo: Path) -> None:
    out = run_json(SURFACE, str(cloud_repo))
    ingress = [b for b in out["boundaries"] if b["kind"] == "cloud-ingress"]
    assert out["cloud"]["providers"] == ["azure"] and len(ingress) == len(out["cloud"]["public"]) == 5
    assert any(b["anonymous"] for b in ingress)  # the storage account with anonymous blob access
