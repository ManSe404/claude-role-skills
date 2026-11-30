"""The skills' scripts, run the way Claude runs them, against the fixture and small made-up repos."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import load, make_repo, run_json, script

# ---------------------------------------------------------------------------- codebase-map


def test_inventory_counts_the_fixture(acme: Path) -> None:
    out = run_json(script("codebase-map", "inventory.py"), str(acme))
    assert out["git"]["commits"] == 13
    assert out["git"]["head"] == "f36ec1c"
    assert out["git"]["churn"][0] == {"path": "src/acme_orders/cli.py", "commits": 5}
    assert out["git"]["commits_per_file"]["src/acme_orders/storage.py"] == 1
    kinds = {(e["kind"], e["path"]) for e in out["entry_points"]}
    assert ("console script", "src/acme_orders/cli.py") in kinds
    assert ("python -m package", "src/acme_orders/__main__.py") in kinds
    assert ("container command", "Dockerfile") in kinds
    assert {v["name"] for v in out["env_vars"]} == {
        "ACME_DB_PATH",
        "ACME_MAIL_API_KEY",
        "ACME_MAIL_API_URL",
        "ACME_VAT_RATE",
    }
    assert out["tests"]["files"] == 2
    assert ".github/workflows/ci.yml" in out["ci"]


def test_inventory_entry_points_have_lines_and_skip_test_guards(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {
            "pyproject.toml": '[project]\nname = "w"\n[project.scripts]\nw = "w.cli:main"\n',
            "src/w/__init__.py": "",
            "src/w/cli.py": "import sys\n\n\n"
            "def main() -> int:\n    return 0\n\n\nif __name__ == '__main__':\n    main()\n",
            "tests/test_cli.py": "def test_x() -> None:\n    pass\n\n\nif __name__ == '__main__':\n    test_x()\n",
        },
    )
    out = run_json(script("codebase-map", "inventory.py"), str(repo))
    points = {(e["kind"], e["path"], e["line"]) for e in out["entry_points"]}
    assert points == {("console script", "src/w/cli.py", 4), ("python __main__ guard", "src/w/cli.py", 8)}


def test_inventory_never_reads_env_files(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {
            "app.py": "import os\nURL = os.environ['SERVICE_URL']\n",
            ".env": "SERVICE_URL=https://user:hunter2@example.com\n",
            ".env.example": "SERVICE_URL=\n",
        },
    )
    raw = json.dumps(run_json(script("codebase-map", "inventory.py"), str(repo)))
    assert "hunter2" not in raw
    out = json.loads(raw)
    assert out["env_files_not_read"] == [".env"]
    assert out["env_vars"][0]["name"] == "SERVICE_URL"


def test_inventory_reads_dotnet_hosts_and_settings_but_not_tests_or_comments(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {
            "App.Host/Program.cs": "var builder = WebApplication.CreateBuilder(args);\n"
            'var db = builder.Configuration.GetConnectionString("MainDb");\n',
            "App.Worker/Program.cs": "var builder = Host.CreateApplicationBuilder(args);\n"
            "// a BackgroundService does the work\n",
            "App.Worker/Cleanup.cs": "public sealed class Cleanup : BackgroundService\n{\n"
            '    public const string SectionName = "Cleanup";\n}\n',
            "App.Tests/HostTests.cs": "var builder = WebApplication.CreateBuilder();\n"
            'Assert.That(done, "a BackgroundService stopped");\n'
            'var key = config["TestOnly"];\n',
        },
    )
    out = run_json(script("codebase-map", "inventory.py"), str(repo))
    hints = {(e["kind"], e["path"], e["line"]) for e in out["entry_points"]}
    assert hints == {
        ("hint: ASP.NET app", "App.Host/Program.cs", 1),
        ("hint: .NET generic host", "App.Worker/Program.cs", 1),
        ("hint: .NET background service", "App.Worker/Cleanup.cs", 1),
    }
    assert [k["name"] for k in out["config_keys"]] == ["Cleanup", "MainDb"]


def test_codebase_map_ships_the_code_graph_for_the_languages_imports_does_not_read(acme: Path) -> None:
    out = run_json(script("codebase-map", "code_graph.py"), str(acme))
    assert out["modules"]


def test_imports_graph_of_the_fixture(acme: Path) -> None:
    out = run_json(script("codebase-map", "imports.py"), str(acme))["python"]
    edges = {(e["from"], e["to"]) for e in out["edges"]}
    assert ("acme_orders.cli", "acme_orders.importer") in edges
    assert ("acme_orders.importer", "acme_orders.pricing") in edges
    assert ("acme_orders.report", "acme_orders.pricing") in edges
    assert {e["package"] for e in out["external"]} == {"jinja2", "requests", "yaml"}


def test_imports_resolves_relative_python_and_js(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {
            "pkg/__init__.py": "",
            "pkg/a/__init__.py": "",
            "pkg/a/x.py": "from ..b import y\nimport numpy\n",
            "pkg/b/__init__.py": "",
            "pkg/b/y.py": "",
            "web/src/app/main.ts": "import { h } from '../lib/util';\nimport React from 'react';\n",
            "web/src/lib/util.ts": "export const h = 1;\n",
        },
    )
    out = run_json(script("codebase-map", "imports.py"), str(repo))
    assert {"from": "pkg.a", "to": "pkg.b", "imports": 1} in out["python"]["edges"]
    assert [e["package"] for e in out["python"]["external"]] == ["numpy"]
    assert {"from": "app", "to": "lib", "imports": 1} in out["javascript"]["edges"]
    assert [e["package"] for e in out["javascript"]["external"]] == ["react"]


ALIASED = {
    # tsconfig paths with comments and trailing commas, relative to the baseUrl an extended config sets
    "web/tsconfig.json": (
        '{\n  // the base config\n  "extends": "./tsconfig.base.json",\n'
        '  "compilerOptions": {"paths": {"@/*": ["src/*"], "$ui": ["src/lib/ui/index.ts"],},},\n}\n'
    ),
    "web/tsconfig.base.json": '{"compilerOptions": {"baseUrl": "."}}\n',
    "web/src/lib/ui/index.ts": "export const a = 1;\n",
    "web/src/lib/util.ts": "export const b = 1;\n",
    "web/src/routes/page.ts": (
        "import { a } from '$ui';\nimport { b } from '@/lib/util';\nimport React from 'react';\n"
        "import { gone } from '@/lib/missing';\n"
    ),
    # Vite's resolve.alias, from path.resolve and from new URL
    "app/vite.config.ts": (
        "export default defineConfig({ resolve: { alias: {\n"
        "  '@': path.resolve(__dirname, './src'),\n"
        "  '~utils': fileURLToPath(new URL('./src/utils', import.meta.url)),\n} } });\n"
    ),
    "app/src/utils/index.ts": "export const u = 1;\n",
    "app/src/components/Button.tsx": "export const v = 1;\n",
    "app/src/main.ts": "import { u } from '~utils';\nimport { v } from '@/components/Button';\n",
    # the package.json imports field
    "pkg/package.json": json.dumps(
        {"name": "pkg", "imports": {"#lib/*": "./src/lib/*.js", "#config": {"default": "./src/c.js"}}}
    ),
    "pkg/src/lib/db.ts": "export const l = 1;\n",
    "pkg/src/c.js": "export const c = 1;\n",
    "pkg/src/main.js": "import { l } from '#lib/db';\nimport c from '#config';\n",
    # SvelteKit: $lib and kit.alias
    "kit/svelte.config.js": "export default { kit: { alias: { $comp: 'src/comp' } } };\n",
    "kit/src/lib/store.ts": "export const s = 1;\n",
    "kit/src/comp/Card.svelte": "<p>card</p>\n",
    "kit/src/routes/page.svelte": (
        "<script>\nimport { s } from '$lib/store';\nimport Card from '$comp/Card.svelte';\n</script>\n"
    ),
}


def test_imports_follows_the_path_aliases_the_repository_declares(tmp_path: Path) -> None:
    """The pilot's map lost every `$lib` and `#lib/*` edge: aliases from tsconfig, package.json, Vite and SvelteKit."""
    repo = make_repo(tmp_path / "r", ALIASED)
    out = run_json(script("codebase-map", "imports.py"), str(repo))["javascript"]
    edges = {(e["from"], e["to"]): e["imports"] for e in out["edges"]}  # folders below src/
    assert edges == {
        ("routes", "lib/ui"): 1,  # $ui, an exact tsconfig path
        ("routes", "lib"): 2,  # @/lib/util through tsconfig, $lib/store through SvelteKit's own alias
        ("routes", "comp"): 1,  # $comp, kit.alias
        ("(root)", "utils"): 1,  # ~utils, Vite, from new URL
        ("(root)", "components"): 1,  # @/components, Vite, from path.resolve
        ("(root)", "lib"): 1,  # #lib/db, written .js for a .ts file
    }
    assert out["imports_through_aliases"] == 8  # the seven edges and #config, which stays inside pkg/src
    assert [e["package"] for e in out["external"]] == ["react"]  # an alias is never an outside package
    assert out["unresolved_specifiers"] == {"@/lib/missing": 1}
    declared = {(a["alias"], a["from"]) for a in out["aliases"]}
    assert {("$lib", "kit/svelte.config.js"), ("#lib/*", "pkg/package.json"), ("@", "app/vite.config.ts")} <= declared


def test_an_alias_applies_only_under_the_folder_that_declares_it(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {
            "a/tsconfig.json": '{"compilerOptions": {"paths": {"@/*": ["./src/*"]}}}',
            "a/src/x.ts": "export const x = 1;\n",
            "a/src/y.ts": "import { x } from '@/x';\n",
            "b/src/y.ts": "import { x } from '@/x';\n",
        },
    )
    out = run_json(script("codebase-map", "imports.py"), str(repo), "--depth", "1")["javascript"]
    assert out["imports_through_aliases"] == 1 and out["edges"] == []  # a/src/y -> a/src/x stays in module a
    assert out["external"] == [{"package": "@/x", "files": 1}]  # b has no alias: it reads as a package


# ---------------------------------------------------------------------------- impact


def test_refs_classifies_and_finds_the_dynamic_call(acme: Path) -> None:
    out = run_json(script("impact", "refs.py"), "order_total", "--repo", str(acme), "--dynamic")
    matches = out["names"]["order_total"]["matches"]
    definition = [m for m in matches if m["kind"] == "definition"]
    assert [(m["path"], m["line"]) for m in definition] == [("src/acme_orders/pricing.py", 35)]
    code_uses = {(m["path"], m["enclosing"]) for m in matches if m["area"] == "code" and m["kind"] == "use"}
    assert ("src/acme_orders/importer.py", "import_file") in code_uses
    assert ("src/acme_orders/cli.py", "main") in code_uses
    related = [s for s in out["dynamic_sites"] if "order_total" in s["related_to"]]
    assert [(s["path"], s["line"]) for s in related] == [("src/acme_orders/report.py", 34)]


def test_refs_kinds() -> None:
    refs = load(script("impact", "refs.py"))
    assert refs.kind_of("def order_total(order):", "order_total") == "definition"
    assert refs.kind_of("export async function load() {", "load") == "definition"
    assert refs.kind_of("    public decimal Total(Order o) {", "Total") == "definition"
    assert refs.kind_of("from acme import order_total", "order_total") == "import"
    assert refs.kind_of('x = registry["order_total"]', "order_total") == "string"
    assert refs.kind_of("y = order_total(o)", "order_total") == "use"


# ---------------------------------------------------------------------------- bug-hunt


def test_suspects_maps_the_deployed_trace_and_blames_the_commit(acme: Path) -> None:
    out = run_json(script("bug-hunt", "suspects.py"), str(acme / "logs" / "acme-orders.log"), "--repo", str(acme))
    assert out["tracebacks_in_input"] == 2
    assert out["error"] == "decimal.InvalidOperation: [<class 'decimal.ConversionSyntax'>]"
    inner = out["innermost_in_repo"]
    assert (inner["repo_path"], inner["line"], inner["code_moved"]) == ("src/acme_orders/importer.py", 28, False)
    assert inner["last_change_of_line"]["commit"] == "49bc16d"
    assert inner["last_change_of_line"]["summary"] == "importer: simplify amount parsing"
    assert [f["in_repo"] for f in out["frames"][:2]] == [False, False]  # <frozen runpy>


def test_suspects_reads_other_trace_styles(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {"src/api/orders.ts": "a\nb\nc\n", "src/Shop/Cart.cs": "x\ny\n", "a/util.py": "1\n", "b/util.py": "2\n"},
    )
    trace = (
        "TypeError: x is undefined\n"
        "    at handler (/app/src/api/orders.ts:2:13)\n"
        "   at Shop.Cart.Total() in C:\\build\\src\\Shop\\Cart.cs:line 1\n"
        '  File "/srv/util.py", line 1, in f\n'
    )
    out = run_json(script("bug-hunt", "suspects.py"), "-", "--repo", str(repo), stdin=trace)
    by_style = {f["style"]: f for f in out["frames"]}
    assert by_style["node"]["repo_path"] == "src/api/orders.ts"
    assert by_style["node"]["code_now"] == "b"
    assert by_style["python"]["repo_path"] is None
    assert sorted(by_style["python"]["ambiguous"]) == ["a/util.py", "b/util.py"]
    assert "dotnet" in by_style


def test_suspects_refuses_a_folder_that_is_not_a_git_working_tree(tmp_path: Path) -> None:
    export = tmp_path / "export"  # a copy without .git, as git archive makes it: no frame could be matched
    (export / "src").mkdir(parents=True)
    (export / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    trace = 'Traceback (most recent call last):\n  File "src/app.py", line 1, in <module>\nValueError: x\n'
    done = subprocess.run(
        [sys.executable, str(script("bug-hunt", "suspects.py")), "-", "--repo", str(export)],
        input=trace,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 2
    assert "is not a git working tree" in json.loads(done.stdout)["error"]


# ---------------------------------------------------------------------------- test-gap


def test_gaps_ranks_the_fixture(acme: Path) -> None:
    out = run_json(script("test-gap", "gaps.py"), str(acme))
    assert out["coverage_source"] is None
    by_path = {r["path"]: r for r in out["ranked"]}
    assert by_path["src/acme_orders/storage.py"]["named_by_tests"] == []
    assert "tests/test_importer.py" in by_path["src/acme_orders/importer.py"]["named_by_tests"]
    assert by_path["src/acme_orders/storage.py"]["gap"] == 1.0 and by_path["src/acme_orders/importer.py"]["gap"] == 0.4
    assert "sql" in by_path["src/acme_orders/storage.py"]["risk_families"]
    assert "parsing" not in by_path["src/acme_orders/cli.py"]["risk_families"]  # parse_args is not parsing
    assert out["tests"] == {"tests": 7, "no_assert": [], "skipped": []}


def test_gaps_reads_coverage_and_judges_tests(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {
            "src/app/money.py": "def total(a):\n    return a\n",
            "src/app/other.py": "def f():\n    return 1\n",
            "tests/test_money.py": (
                "import pytest\nfrom app import money\n\n"
                "def test_nothing():\n    money.total(1)\n\n"
                "@pytest.mark.skip\ndef test_later():\n    assert False\n"
            ),
            "lcov.info": "SF:/ci/build/src/app/money.py\nLF:10\nLH:4\nend_of_record\n",
        },
    )
    out = run_json(script("test-gap", "gaps.py"), str(repo))
    by_path = {r["path"]: r for r in out["ranked"]}
    assert out["coverage_source"] == "lcov.info"
    assert by_path["src/app/money.py"]["covered"] == 0.4 and by_path["src/app/money.py"]["gap"] == 0.6
    assert out["tests"]["no_assert"] == ["tests/test_money.py:4 test_nothing"]
    assert out["tests"]["skipped"] == ["tests/test_money.py:8 test_later"]


def test_gaps_counts_a_weak_risk_word_only_near_its_context(tmp_path: Path) -> None:
    """The pilot's false positives: transcript sessions, LLM tokens, ARIA roles, a CSS class and a row total."""
    repo = make_repo(
        tmp_path / "r",
        {
            "src/app/ingest.py": (
                "def ingest(session_file):\n"
                "    session = load(session_file)\n"
                "    total = len(session['lines'])\n"
                "    return total\n"
            ),
            "src/app/answers.py": "def stream(parts):\n    for p in parts:\n        yield {'type': 'token', 'p': p}\n",
            "web/src/Row.svelte": (
                '<script>\n  const rows = await fetch("/api/rows");\n</script>\n'
                '<div role="button" class="truncate">{rows.length}</div>\n'
            ),
            "src/app/login.py": (
                "def check(request):\n"
                "    token = request.headers.get('Authorization')\n"
                "    if not verify(token):\n"
                "        raise PermissionError('bad token')\n"
            ),
            "src/app/me.py": "@app.get('/me')\ndef me(session=Depends(get_session)):\n    return session.user\n",
            "src/app/cart.py": "def checkout(items):\n    total = sum(i.price for i in items)\n    return total\n",
        },
    )
    rows = {r["path"]: r for r in run_json(script("test-gap", "gaps.py"), str(repo))["ranked"]}
    ingest = rows["src/app/ingest.py"]
    assert "auth" not in ingest["risk_families"] and "money" not in ingest["risk_families"]
    assert ingest["risk_words_without_context"] == {"auth": 2, "money": 2}  # session_file is one word
    assert "auth" not in rows["src/app/answers.py"]["risk_families"]  # an LLM token is not a credential
    page = rows["web/src/Row.svelte"]
    assert {"auth", "deletion", "concurrency"}.isdisjoint(page["risk_families"])
    assert page["risk_words_without_context"] == {"auth": 1, "deletion": 1, "concurrency": 1}
    assert rows["src/app/login.py"]["risk_hits"]["auth"] == 4  # Authorization, and three tokens beside the check
    assert "auth" in rows["src/app/me.py"]["risk_families"]  # a session beside a route
    assert rows["src/app/cart.py"]["risk_hits"]["money"] == 3  # price, and the totals beside it


def test_gaps_knows_the_dotnet_risks_and_nunit_cases(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {
            "App/Catalog.cs": (
                "public sealed class Catalog\n{\n"
                "    public async Task Save(Item item)\n    {\n"
                "        item.UpdatedAt = DateTimeOffset.UtcNow;\n"
                "        try { await db.SaveChangesAsync(); }\n"
                "        catch (DbUpdateConcurrencyException) { throw; }\n"
                "        var n = int.Parse(item.Code);\n"
                "        await db.Items.Where(i => i.Gone).ExecuteDeleteAsync();\n    }\n}\n"
            ),
            "App.Tests/CatalogTests.cs": (
                "public class CatalogTests\n{\n"
                "    [Test]\n    public void A() { Assert.That(1, Is.EqualTo(1)); }\n"
                "    [TestCase(1)]\n    [TestCase(2)]\n    public void B(int x) { Assert.That(x, Is.Positive); }\n"
                "    [TestCaseSource(nameof(Cases))]\n    public void C(int x) { Assert.That(x, Is.Positive); }\n"
                "    [Test, Explicit]\n    public void D() { Assert.Pass(); }\n}\n"
            ),
        },
    )
    out = run_json(script("test-gap", "gaps.py"), str(repo))
    (row,) = [r for r in out["ranked"] if r["path"] == "App/Catalog.cs"]
    assert {"concurrency", "time", "parsing", "deletion"} <= set(row["risk_families"])
    assert out["tests"]["tests"] == 5 and out["tests"]["skipped"] == ["App.Tests/CatalogTests.cs:10"]


# ---------------------------------------------------------------------------- dependency-audit


def test_deps_direct_npm_packages_stay_direct_when_the_lock_sorts_first(tmp_path: Path) -> None:
    lock = {
        "lockfileVersion": 3,
        "packages": {
            "": {"dependencies": {"left-pad": "^1.3.0"}},
            "node_modules/left-pad": {"version": "1.3.0"},
            "node_modules/tiny-dep": {"version": "2.0.0"},
        },
    }
    repo = make_repo(
        tmp_path / "r",
        {
            "web/package.json": json.dumps({"name": "w", "devDependencies": {"left-pad": "^1.3.0"}}),
            "web/package-lock.json": json.dumps(lock),
            "web/src/a.ts": "import pad from 'left-pad';\n",
        },
    )
    deps = {d["name"]: d for d in run_json(script("dependency-audit", "deps.py"), str(repo))["dependencies"]}
    assert deps["left-pad"]["direct"] is True and deps["left-pad"]["imported_in"] == ["web/src/a.ts"]
    assert deps["tiny-dep"]["direct"] is False


def test_deps_offline_on_the_fixture(acme: Path) -> None:
    out = run_json(script("dependency-audit", "deps.py"), str(acme))
    deps = {d["name"]: d for d in out["dependencies"]}
    assert deps["requests"]["version"] == "2.19.1"
    assert deps["requests"]["imported_in"] == ["src/acme_orders/notify.py"]
    assert deps["PyYAML"]["imported_in"] == ["src/acme_orders/config.py"]
    assert deps["python-dateutil"]["imported_in"] == []
    assert deps["Jinja2"]["lookup"] == {"version": "2.10", "basis": "lowest version the range allows"}
    kinds = {f["kind"] for f in out["offline_findings"]}
    assert {"no lock file", "no version constraint"} <= kinds
    assert out["online"] == {"done": False}


def test_deps_reads_npm_nuget_and_locks(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {
            "web/package.json": json.dumps(
                {"dependencies": {"left-pad": "^1.3.0"}, "devDependencies": {"vite": "5.4.0"}}
            ),
            "web/package-lock.json": json.dumps(
                {
                    "lockfileVersion": 3,
                    "packages": {
                        "": {},
                        "node_modules/left-pad": {"version": "1.3.0"},
                        "node_modules/vite": {"version": "5.4.0"},
                        "node_modules/vite/node_modules/esbuild": {"version": "0.21.5"},
                    },
                }
            ),
            "Directory.Packages.props": (
                '<Project><ItemGroup><PackageVersion Include="Serilog" Version="3.1.1" /></ItemGroup></Project>'
            ),
            "src/Api/Api.csproj": '<Project><ItemGroup><PackageReference Include="Serilog" /></ItemGroup></Project>',
            "pyproject.toml": '[project]\nname="x"\ndependencies=["httpx>=0.27"]\n',
            "uv.lock": (
                '[[package]]\nname = "x"\nversion = "0.1.0"\nsource = { virtual = "." }\n\n'
                '[[package]]\nname = "httpx"\nversion = "0.28.1"\n\n[[package]]\nname = "anyio"\nversion = "4.6.0"\n'
            ),
        },
    )
    out = run_json(script("dependency-audit", "deps.py"), str(repo))
    deps = {(d["ecosystem"], d["name"]): d for d in out["dependencies"]}
    assert deps[("npm", "left-pad")]["locked"] == "1.3.0"
    assert deps[("npm", "esbuild")]["direct"] is False
    assert deps[("nuget", "Serilog")]["version"] == "3.1.1"
    assert deps[("python", "httpx")]["version"] == "0.28.1"
    assert deps[("python", "anyio")]["direct"] is False
    assert ("python", "x") not in deps
    assert not any(f["kind"] == "no lock file" for f in out["offline_findings"])


def test_deps_nuget_scopes_pins_tools_and_usings(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "r",
        {
            "Directory.Packages.props": (
                "<Project><PropertyGroup><CentralPackageTransitivePinningEnabled>true"
                "</CentralPackageTransitivePinningEnabled></PropertyGroup><ItemGroup>"
                '<PackageVersion Include="Example.Http" Version="2.0.0" />'
                '<PackageVersion Include="Example.Analyzers" Version="1.0.0" />'
                '<PackageVersion Include="Example.Test.Kit" Version="3.0.0" />'
                '<PackageVersion Include="Example.Pinned" Version="4.0.1" /></ItemGroup></Project>'
            ),
            "src/Api/Api.csproj": (
                '<Project><ItemGroup><PackageReference Include="Example.Http" />'
                '<PackageReference Include="Example.Analyzers"><PrivateAssets>all</PrivateAssets>'
                "</PackageReference></ItemGroup></Project>"
            ),
            "src/Api/Client.cs": "using Example.Http.Retry;\nusing System;\nnamespace Api;\n",
            "src/Api.Tests/Api.Tests.csproj": (
                '<Project><ItemGroup><PackageReference Include="Example.Test.Kit" /></ItemGroup></Project>'
            ),
            ".config/dotnet-tools.json": json.dumps({"version": 1, "tools": {"example-gen": {"version": "5.1.0"}}}),
        },
    )
    out = run_json(script("dependency-audit", "deps.py"), str(repo))
    deps = {d["name"]: d for d in out["dependencies"]}
    assert deps["Example.Http"]["scopes"] == ["main"]
    assert deps["Example.Http"]["imported_in"] == ["src/Api/Client.cs"]
    assert deps["Example.Analyzers"]["scopes"] == ["dev"] and deps["Example.Analyzers"]["imported_in"] == []
    assert deps["Example.Test.Kit"]["scopes"] == ["dev"]
    assert deps["example-gen"]["scopes"] == ["tool"] and deps["example-gen"]["version"] == "5.1.0"
    pinned = deps["Example.Pinned"]
    assert pinned["direct"] is False and pinned["scopes"] == ["transitive pin"] and pinned["version"] == "4.0.1"
    assert out["counts"] == {"direct": 4, "transitive": 1}


def test_deps_online_merges_advisories_and_finds_the_fix(acme: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    deps = load(script("dependency-audit", "deps.py"))
    result = deps.inventory(acme)

    def fake(url: str, timeout: float, body: Any = None) -> Any:
        assert timeout == 5
        if url.endswith("/querybatch"):
            return {
                "results": [
                    {"vulns": [{"id": "GHSA-a"}, {"id": "PYSEC-a"}]} if q["package"]["name"] == "PyYAML" else {}
                    for q in body["queries"]
                ]
            }
        if "/vulns/" in url:
            vid = url.rsplit("/", 1)[1]
            return {
                "id": vid,
                "aliases": ["CVE-2020-14343"],
                "summary": "FullLoader runs code" if vid.startswith("GHSA") else "",
                "database_specific": {"severity": "CRITICAL"} if vid.startswith("GHSA") else {},
                "affected": [
                    {
                        "package": {"ecosystem": "PyPI", "name": "pyyaml"},
                        "ranges": [{"events": [{"introduced": "0"}, {"fixed": "5.4"}]}],
                    }
                ],
            }
        if "pypi.org" in url:
            return {"info": {"version": "6.0.3", "license": "MIT"}, "releases": {}}
        raise AssertionError(url)

    monkeypatch.setattr(deps, "http_json", fake)
    deps.go_online(result, 5)
    yaml = next(d for d in result["dependencies"] if d["name"] == "PyYAML")
    assert len(yaml["vulns"]) == 1
    vuln = yaml["vulns"][0]
    assert (vuln["cve"], vuln["severity"], vuln["fixed_in"]) == ("CVE-2020-14343", "critical", "5.4")
    assert sorted(vuln["ids"]) == ["GHSA-a", "PYSEC-a"]
    assert yaml["major_behind"] == 1
    assert result["online"]["errors"] == []


def test_version_order() -> None:
    deps = load(script("dependency-audit", "deps.py"))
    ordered = ["1.0.0rc1", "1.0.0", "1.0.1", "1.2", "1.10", "2.0.0-beta.2", "2.0.0"]
    assert sorted(reversed(ordered), key=deps.vkey) == ordered
    assert deps.exact("python", "==2.19.1") == "2.19.1"
    assert deps.exact("python", ">=2.10,<3") is None
    assert deps.exact("npm", "^1.3.0") is None
    assert deps.lowest_allowed("npm", "^1.3.0") == "1.3.0"
    assert deps.lowest_allowed("python", "~=3.1") == "3.1"
