"""tools/bump_version.py moves the one version every pack shares (ADR 0027), in every manifest together."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from conftest import ROOT

SCRIPT = ROOT / "tools" / "bump_version.py"


def copy_manifests(tmp_path: Path) -> Path:
    """The marketplace and every pack's plugin.json, copied under tmp_path at their paths."""
    market = ROOT / ".claude-plugin" / "marketplace.json"
    (tmp_path / ".claude-plugin").mkdir()
    shutil.copy(market, tmp_path / ".claude-plugin" / "marketplace.json")
    for entry in json.loads(market.read_text(encoding="utf-8"))["plugins"]:
        source = ROOT / entry["source"] / ".claude-plugin" / "plugin.json"
        target = tmp_path / entry["source"] / ".claude-plugin" / "plugin.json"
        target.parent.mkdir(parents=True)
        shutil.copy(source, target)
    return tmp_path


def bump(root: Path, *args: str) -> tuple[int, dict[str, object]]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args, "--root", str(root)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return proc.returncode, json.loads(proc.stdout)


def all_versions(root: Path) -> set[str]:
    market = json.loads((root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    found = {entry["version"] for entry in market["plugins"]}
    for entry in market["plugins"]:
        found.add(json.loads((root / entry["source"] / ".claude-plugin" / "plugin.json").read_text("utf-8"))["version"])
    return found


def test_the_repository_shares_one_version() -> None:
    code, out = bump(ROOT, "--check")
    assert code == 0 and out["problems"] == [], out


def test_patch_and_minor_move_every_manifest_and_nothing_else(tmp_path: Path) -> None:
    root = copy_manifests(tmp_path)
    before = {p: p.read_text(encoding="utf-8") for p in root.rglob("*.json")}
    start = bump(root, "--check")[1]["version"]
    assert isinstance(start, str)
    major, minor, patch = (int(x) for x in start.split("."))
    code, out = bump(root, "patch")
    assert code == 0 and out["version"] == f"{major}.{minor}.{patch + 1}" and len(out["changed"]) == 12  # type: ignore[arg-type]
    assert all_versions(root) == {f"{major}.{minor}.{patch + 1}"}
    for path, text in before.items():  # only the version values changed, byte for byte otherwise
        assert path.read_text(encoding="utf-8").replace(f"{major}.{minor}.{patch + 1}", start) == text
    assert bump(root, "minor")[1]["version"] == f"{major}.{minor + 1}.0"


def test_an_example_record_moves_only_its_own_version(tmp_path: Path) -> None:
    """The header's version moves with the pack; a dependency's "version" inside the record stays."""
    root = copy_manifests(tmp_path)
    start = bump(root, "--check")[1]["version"]
    example = (
        root / "plugins" / "software-engineering" / "skills" / "upgrade-deps" / "references" / "example-record.json"
    )
    example.parent.mkdir(parents=True)
    record = {"schema": "record/1", "version": start, "section": {"rows": [{"name": "requests", "version": start}]}}
    example.write_text(json.dumps(record, indent=2), encoding="utf-8")
    other = example.parent.parent.parent / "fix" / "references" / "example-record.json"
    other.parent.mkdir(parents=True)
    other.write_text(json.dumps({"version": "0.0.9"}, indent=2), encoding="utf-8")  # not the pack's: left alone
    code, out = bump(root, "patch")
    assert code == 0 and len(out["changed"]) == 13, out  # type: ignore[arg-type]
    moved = json.loads(example.read_text(encoding="utf-8"))
    assert moved["version"] == out["version"] and moved["section"]["rows"][0]["version"] == start
    assert json.loads(other.read_text(encoding="utf-8"))["version"] == "0.0.9"


def test_a_lower_version_and_disagreeing_packs_are_refused(tmp_path: Path) -> None:
    root = copy_manifests(tmp_path)
    code, out = bump(root, "0.0.1")
    assert code == 1 and "not higher" in json.dumps(out["problems"])
    plugin = root / "plugins" / "workflows" / ".claude-plugin" / "plugin.json"
    plugin.write_text(plugin.read_text(encoding="utf-8").replace('"version": "', '"version": "9', 1), encoding="utf-8")
    code, out = bump(root, "--check")
    assert code == 1 and "disagree" in json.dumps(out["problems"])
    assert bump(root, "patch")[0] == 1  # a whole version above the highest brings them together
    highest = max(all_versions(root), key=lambda v: tuple(int(x) for x in v.split(".")))
    major = int(highest.split(".")[0])
    code, out = bump(root, f"{major + 1}.0.0")
    assert code == 0 and all_versions(root) == {f"{major + 1}.0.0"}
