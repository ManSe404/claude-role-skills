"""The repository overview uses only the Markdown sources and opts into automatic updates by its marker."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ROOT, load

SCRIPT = ROOT / "shared/docs_page.py"
PACK = ROOT / "plugins/software-engineering"
GEN = load(SCRIPT)
RENDER = load(SCRIPT.with_name("render_page.py"))


def put(repo: Path, name: str, text: str) -> Path:
    path = repo / "docs" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def cli(*args: object, stdin: str = "", script: Path = SCRIPT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *map(str, args)],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=9,
        check=False,
    )


def hook(cwd: Path) -> None:
    done = cli("--hook", stdin=json.dumps({"cwd": str(cwd)}))
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


def test_sections_links_data_and_determinism(tmp_path: Path) -> None:
    put(tmp_path, "guides/red & blue.md", "# <script>alert(8)</script>\n")
    page = GEN.page_model(tmp_path)
    assert [s["title"] for s in page["sections"]] == ["Guides"]
    assert RENDER.validate(page) == []

    put(
        tmp_path,
        "README.md",
        "# Loom\nThread and spool.\n\n| # | Document | Status | Last checked |\n"
        "|---|---|---|---|\n| 1 | [Colour](guides/red%20%26%20blue.md) | current | 2030-01-02 |\n",
    )
    put(tmp_path, "product/features/README.md", "| Feature | Doc |\n|---|---|\n| Fit | [Fit](fit.md#limits) |\n")
    put(tmp_path, "architecture/overview.md", "# Shape\n\nTension around the [spool](#spool).\n\nSecond paragraph.")
    put(
        tmp_path,
        "adr/0003-colour.md",
        "# 0003. Pick a colour\n\nDate: 2029-12-31, owner decision.\n"
        "\n## Status\n\nSuperseded by [0004](0004-tone.md).\n\n## Context\n\nA later choice.\n",
    )
    put(
        tmp_path,
        "reference/codebase.md",
        "| Area | Link |\n|---|---|\n| API | [Run](../guides/run.md) |\n\n| Other |\n|---|\n| Second table |\n",
    )
    put(tmp_path, "roadmap.md", "# Roadmap\n\n1. Ship [colour](product/features/fit.md).\n   Then weave.\n2. Finish.\n")
    model = GEN.page_model(tmp_path)
    assert [s["title"] for s in model["sections"]] == [
        "Reading order",
        "What it offers",
        "Architecture",
        "Decisions",
        "Code map",
        "Roadmap",
        "Guides",
    ]
    assert model["title"] == "Loom" and model["subtitle"] == "Thread and spool."
    assert (
        RENDER.check_page(model)[0] == [] and RENDER.schema_problems(model, RENDER._reference("page-schema.json")) == []
    )
    output = GEN.content(tmp_path)
    html = output.decode()
    assert GEN.content(tmp_path) == output
    assert "data:font/" not in html and str(tmp_path) not in html
    assert "<script>alert(8)" not in html and "&lt;script&gt;alert(8)&lt;/script&gt;" in html
    for href in (
        "guides/red%20%26%20blue.md",
        "product/features/fit.md#limits",
        "architecture/overview.md#spool",
        "adr/0003-colour.md",
        "adr/0004-tone.md",
        "guides/run.md",
        "product/features/fit.md",
    ):
        assert f'href="{href}"' in html
    assert "<strong>Superseded</strong>" in html and "2029-12-31" in html and "2030-01-02" in html
    assert "Second table" not in html and "Second paragraph" not in html and "Then weave" in html


def test_mermaid_drawings_and_source_fallback_in_order(tmp_path: Path) -> None:
    diagram = (
        'flowchart TD\nsubgraph zone["Mill"]\nsubgraph inner["Spinning"]\n'
        'svc_wheel["Wheel<br/>Motor"] -->|"feeds, belt"| db_yarn[("Yarn")]\nend\nend\n'
        "classDef partial fill:orange\nclass svc_wheel partial\n"
    )
    unknown = "sequenceDiagram\n  A->>B: <unsafe>\n"
    for name in ("flow-b", "container", "flow-a", "context"):
        text = diagram if name == "context" else unknown
        put(tmp_path, f"diagrams/{name}.md", f"# {name}\n\n```mermaid\n{text}```\n")
    with (tmp_path / "docs/diagrams/context.md").open("a", encoding="utf-8") as file:
        file.write(f"\n### A second view\n\n```mermaid\n{unknown}```\n")
    page = GEN.page_model(tmp_path)
    blocks = page["sections"][0]["blocks"]
    assert RENDER.check_page(page)[0] == []
    assert [b["type"] for b in blocks] == ["nested", "code", "code", "code", "code"]
    assert [b["title"].split("(")[-1] for b in blocks] == [
        "diagrams/context.md)",
        "diagrams/context.md)",
        "diagrams/container.md)",
        "diagrams/flow-a.md)",
        "diagrams/flow-b.md)",
    ]
    assert blocks[1]["code"] == unknown
    boxes = {box["id"]: box for box in blocks[0]["boxes"]}
    assert boxes["inner"]["parent"] == "zone" and boxes["svc_wheel"]["parent"] == "inner"
    assert (boxes["svc_wheel"]["tech"], boxes["svc_wheel"]["note"]) == ("Motor", "partial")
    assert boxes["db_yarn"]["kind"] == "store"
    assert blocks[0]["links"] == [{"from": "svc_wheel", "to": "db_yarn", "label": "feeds, belt"}]
    html = GEN.content(tmp_path)
    assert b"<svg" in html and b"&lt;unsafe&gt;" in html
    partial = 'flowchart LR\nsvc_a["Known"]\nunrecognised syntax here'
    assert GEN.mermaid(partial) == {"type": "code", "code": partial}


def test_the_page_is_named_after_the_project_not_its_folder(tmp_path: Path) -> None:
    put(tmp_path, "README.md", "# Documentation\n")
    folder = tmp_path.resolve().name
    assert GEN.page_model(tmp_path)["title"] == folder
    (tmp_path / "README.md").write_text("# Loom\n\nA worktree is called after its run.\n", encoding="utf-8")
    assert GEN.page_model(tmp_path)["title"] == "Loom"


def test_cli_installed_copy_and_freshness(tmp_path: Path) -> None:
    put(tmp_path, "README.md", "# Loom\n\nSpinning thread.\n")
    page = tmp_path / "docs/index.html"
    missing = cli(tmp_path, "--check")
    assert missing.returncode == 1 and "missing" in json.loads(missing.stdout)["reason"] and not page.exists()
    assert json.loads(cli(tmp_path).stdout) == {"path": str(page), "changed": True}
    original = page.read_bytes()
    mtime = page.stat().st_mtime_ns
    version = json.loads((PACK / ".claude-plugin/plugin.json").read_text())["version"]
    assert original.splitlines()[0].decode() == GEN.MARKER.format(version=version, digest=GEN.sources_digest(tmp_path))
    for script in (SCRIPT, PACK / "skills/write-docs/scripts/docs_page.py"):
        check = cli(tmp_path, "--check", script=script)
        assert check.returncode == 0 and json.loads(check.stdout)["ok"]
        assert not json.loads(cli(tmp_path, script=script).stdout)["changed"]
    assert page.stat().st_mtime_ns == mtime
    put(tmp_path, "roadmap.md", "| Item | State |\n|---|---|\n| Weave | Next |\n")
    stale = cli(tmp_path, "--check")
    assert stale.returncode == 1 and "stale" in json.loads(stale.stdout)["reason"]
    assert page.read_bytes() == original and page.stat().st_mtime_ns == mtime
    assert json.loads(cli(tmp_path).stdout)["changed"] and b"Weave" in page.read_bytes()


def test_hook_opt_in_and_read_only(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", tmp_path], check=True, timeout=5)
    source = put(tmp_path, "guides/work.md", "# First\n")
    docs = source.parent.parent
    page = docs / "index.html"
    hook(source.parent)
    assert not page.exists()
    page.write_text("<!doctype html>my page")
    hook(source.parent)
    assert page.read_text() == "<!doctype html>my page"
    page.write_text(GEN.MARKER.format(version="0.0.9", digest="0" * 64) + "\nstale\n")
    hook(source.parent)
    current = page.read_bytes()
    stamp = page.stat().st_mtime_ns
    assert b"First" in current and cli(tmp_path, "--check").returncode == 0
    hook(source.parent)
    assert page.stat().st_mtime_ns == stamp
    source.write_text("# Second\n")
    docs.chmod(0o555)
    try:
        hook(source.parent)
        if not os.access(docs, os.W_OK):  # a privileged test process may still have write access
            assert page.read_bytes() == current
    finally:
        docs.chmod(0o755)
    hook(source.parent)
    assert b"Second" in page.read_bytes() and cli(tmp_path, "--check").returncode == 0
    assert sorted(p.relative_to(docs).as_posix() for p in docs.rglob("*")) == ["guides", "guides/work.md", "index.html"]


@pytest.mark.parametrize("payload", ["{", "[]", "{}", '{"cwd":null}'])
def test_hook_is_silent_on_bad_input(payload: str) -> None:
    done = cli("--hook", stdin=payload)
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


def test_pack_stop_command_and_unmarked_targets(tmp_path: Path) -> None:
    command = json.loads((PACK / "hooks/hooks.json").read_text())["hooks"]["Stop"][0]["hooks"][0]
    assert command["timeout"] == 10
    subprocess.run(["git", "init", "-q", tmp_path], check=True, timeout=5)
    doc = put(tmp_path, "guides/shuttle.md", "# Shuttle\n")
    target = tmp_path / "docs/index.html"
    other = tmp_path / "manual.html"
    before = GEN.MARKER.format(version="0.0.0", digest="0" * 64) + "\nold\n"
    other.write_text(before)
    target.symlink_to(other)
    for root in (tmp_path / "absent plugin", PACK):
        done = subprocess.run(
            ["sh", "-c", command["command"]],
            input=json.dumps({"cwd": str(doc.parent)}),
            capture_output=True,
            text=True,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(root)},
            timeout=9,
        )
        assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
    assert target.is_symlink() and other.read_text() == before
    target.unlink()
    target.write_text(before)
    done = subprocess.run(
        ["sh", "-c", command["command"]],
        input=json.dumps({"cwd": str(doc.parent)}),
        capture_output=True,
        text=True,
        env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(PACK)},
        timeout=9,
    )
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
    assert cli(tmp_path, "--check").returncode == 0


def test_another_generator_version_keeps_a_current_page_current(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", tmp_path], check=True, timeout=5)
    source = put(tmp_path, "guides/work.md", "# First\n")
    page = tmp_path / "docs/index.html"
    cli(tmp_path)
    body = page.read_bytes().split(b"\n", 1)[1]
    page.write_bytes(GEN.MARKER.format(version="0.0.1", digest=GEN.sources_digest(tmp_path)).encode() + b"\n" + body)
    assert cli(tmp_path, "--check").returncode == 0
    before = page.read_bytes()
    hook(source.parent)
    assert page.read_bytes() == before
    source.write_text("# Second\n")
    assert cli(tmp_path, "--check").returncode == 1
