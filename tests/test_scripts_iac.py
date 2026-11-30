"""iac_validate.py of iac-change: the offline validators this machine has, never a cloud account, and what a change
closed. terraform, bicep and cfn-lint are fakes on PATH that log every call; nothing here reaches the network."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT

SCRIPT = ROOT / "plugins" / "cloud-architect" / "skills" / "iac-change" / "scripts" / "iac_validate.py"
INVENTORY = ROOT / "plugins" / "cloud-architect" / "skills" / "iac-change" / "scripts" / "cloud_inventory.py"
EXAMPLE = ROOT / "plugins" / "cloud-architect" / "skills" / "iac-change" / "references" / "example-record.json"

FAKE = """#!{python}
import json, os, sys
with open({log!r}, "a", encoding="utf-8") as fh:
    keep = ("CHECKPOINT_DISABLE", "TF_DATA_DIR", "TF_CLI_CONFIG_FILE", "ARM_CLIENT_SECRET", "AWS_SECRET_ACCESS_KEY")
    fh.write(json.dumps({{"argv": [os.path.basename(sys.argv[0]), *sys.argv[1:]], "cwd": os.getcwd(),
                         "env": {{k: os.environ[k] for k in keep if k in os.environ}}}}) + "\\n")
sys.exit(int(os.environ.get("FAKE_EXIT", "0")))
"""

MAIN_TF = """terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.20"
    }
  }
}

module "worker" {
  source = "./modules/worker"
}
"""
LOCK = """provider "registry.terraform.io/hashicorp/azurerm" {
  version     = "4.21.0"
  constraints = "~> 4.20"
}
"""


def target() -> str:
    import platform

    arch = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine().lower())
    system = {"darwin": "darwin", "win32": "windows"}.get(sys.platform, "linux")
    return f"{system}_{arch or platform.machine().lower()}"


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    root = tmp_path / "worktree"
    (root / "infra" / "terraform" / "modules" / "worker").mkdir(parents=True)
    (root / "infra" / "terraform" / "main.tf").write_text(MAIN_TF, encoding="utf-8")
    (root / "infra" / "terraform" / "modules" / "worker" / "main.tf").write_text('variable "x" {}\n', "utf-8")
    (root / "infra" / "bicep").mkdir(parents=True)
    (root / "infra" / "bicep" / "main.bicep").write_text("param location string\n", encoding="utf-8")
    (root / "infra" / "cfn").mkdir(parents=True)
    (root / "infra" / "cfn" / "stack.yaml").write_text("AWSTemplateFormatVersion: '2010-09-09'\n", "utf-8")
    (root / "infra" / "terraform" / "prod.tfvars").write_text('password = "never-read"\n', encoding="utf-8")
    return root


def fakes(tmp_path: Path, *programs: str) -> tuple[Path, Path]:
    folder, log = tmp_path / "bin", tmp_path / "calls.jsonl"
    folder.mkdir(exist_ok=True)
    for program in programs:
        path = folder / program
        path.write_text(FAKE.format(python=sys.executable, log=str(log)), encoding="utf-8")
        path.chmod(0o755)
    return folder, log


def run(tmp_path: Path, bin_dir: Path | None, *args: str, **extra: str) -> tuple[int, Any]:
    path = os.pathsep.join([str(bin_dir)] if bin_dir else []) or str(tmp_path / "empty")
    path += os.pathsep + str(Path(sys.executable).parent) + os.pathsep + "/usr/bin" + os.pathsep + "/bin"
    env = {"PATH": path, "HOME": str(tmp_path / "home"), "ARM_CLIENT_SECRET": "x", "AWS_SECRET_ACCESS_KEY": "y"}
    done = subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env | extra, timeout=120
    )
    return done.returncode, json.loads(done.stdout) if done.stdout else done.stderr


def calls(log: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in log.read_text("utf-8").splitlines()] if log.is_file() else []


def test_a_missing_validator_is_listed_and_never_a_pass(tmp_path: Path, tree: Path) -> None:
    if shutil.which("terraform") or shutil.which("bicep") or shutil.which("cfn-lint"):
        pytest.skip("a real validator is installed here")
    code, out = run(tmp_path, None, "run", str(tree))
    assert code == 0 and out["status"] == "none-ran" and out["tests"] == []
    names = {n["name"]: n for n in out["not_run"]}
    assert names["terraform fmt"]["why"] == "terraform is not on PATH"
    assert {"terraform validate infra/terraform", "bicep build infra/bicep/main.bicep", "cfn-lint"} <= set(names)
    assert "did not run here and are not a pass" in out["message"]
    assert out["files"]["not_read"] == ["infra/terraform/prod.tfvars"], "a variable file is listed, never read"


def test_fmt_runs_offline_and_validate_waits_for_cached_providers(tmp_path: Path, tree: Path) -> None:
    bin_dir, log = fakes(tmp_path, "terraform")
    code, out = run(tmp_path, bin_dir, "run", str(tree), "--files", "infra/terraform/main.tf")
    assert code == 0 and out["status"] == "passed", out
    logged = calls(log)
    assert [c["argv"][:3] for c in logged] == [["terraform", "fmt", "-check"]]
    env = logged[0]["env"]
    assert env["CHECKPOINT_DISABLE"] == "1" and "ARM_CLIENT_SECRET" not in env and "AWS_SECRET_ACCESS_KEY" not in env
    assert Path(env["TF_CLI_CONFIG_FILE"]).read_text() == "" if Path(env["TF_CLI_CONFIG_FILE"]).exists() else True
    skipped = {n["name"]: n["why"] for n in out["not_run"]}
    assert "no .terraform.lock.hcl" in skipped["terraform validate infra/terraform"]
    assert "--online" in skipped["terraform init infra/terraform"]


def test_validate_runs_with_the_plugin_cache_and_leaves_the_worktree_clean(tmp_path: Path, tree: Path) -> None:
    root = tree / "infra" / "terraform"
    (root / ".terraform.lock.hcl").write_text(LOCK, encoding="utf-8")
    cache = tmp_path / "plugins"
    (cache / "registry.terraform.io" / "hashicorp" / "azurerm" / "4.21.0" / target()).mkdir(parents=True)
    bin_dir, log = fakes(tmp_path, "terraform")
    args = ["run", str(tree), "--files", "infra/terraform/modules/worker/main.tf"]
    code, out = run(tmp_path, bin_dir, *args, TF_PLUGIN_CACHE_DIR=str(cache))
    assert code == 0 and out["status"] == "passed", out
    argv = [c["argv"] for c in calls(log)]
    assert argv[1][:3] == ["terraform", "-chdir=infra/terraform", "init"] and f"-plugin-dir={cache}" in argv[1]
    assert argv[2] == ["terraform", "-chdir=infra/terraform", "validate", "-no-color"]
    shown = [t["command"] for t in out["tests"]]
    assert any(c.endswith("-plugin-dir=$TF_PLUGIN_CACHE_DIR") for c in shown), "the record names the variable"
    assert not any(str(tmp_path) in c for c in shown), "no path of this machine in a command the record keeps"
    data_dirs = {c["env"]["TF_DATA_DIR"] for c in calls(log)[1:]}
    assert len(data_dirs) == 1 and not Path(next(iter(data_dirs))).is_relative_to(tree)
    assert not (root / ".terraform").exists()
    every = [a for c in calls(log) for a in c["argv"]]
    assert not {"plan", "apply", "import", "refresh", "destroy"} & set(every)


def test_a_remote_module_needs_the_persons_opt_in(tmp_path: Path, tree: Path) -> None:
    main = tree / "infra" / "terraform" / "main.tf"
    main.write_text(MAIN_TF.replace("./modules/worker", "Azure/avm-res-web-site/azurerm"), encoding="utf-8")
    (main.parent / ".terraform.lock.hcl").write_text(LOCK, encoding="utf-8")
    bin_dir, log = fakes(tmp_path, "terraform")
    code, out = run(tmp_path, bin_dir, "run", str(tree), "--files", "infra/terraform/main.tf")
    assert code == 0
    assert "module from a registry" in {n["name"]: n["why"] for n in out["not_run"]}["terraform init infra/terraform"]
    code, out = run(tmp_path, bin_dir, "run", str(tree), "--files", "infra/terraform/main.tf", "--online")
    init = [c["argv"] for c in calls(log) if "init" in c["argv"]]
    assert code == 0 and init and not any(a.startswith("-plugin-dir") for a in init[0])


def test_a_failure_counts_in_the_run_folder_and_the_third_in_a_row_blocks(tmp_path: Path, tree: Path) -> None:
    bin_dir, _ = fakes(tmp_path, "terraform")
    folder = tmp_path / "run"
    folder.mkdir()
    args = ["run", str(tree), "--files", "infra/terraform/main.tf", "--run", str(folder)]
    for _ in range(3):
        code, out = run(tmp_path, bin_dir, *args, FAKE_EXIT="3")
        assert code == 1 and out["tests"][0]["result"] == "fail"
    assert out["status"] == "blocked" and out["counter"]["limit_reached"] == ["terraform fmt"]
    counted = json.loads((folder / "gates.json").read_text("utf-8"))["gates"]
    assert counted["terraform fmt -check -diff -no-color infra/terraform/main.tf"]["failures"] == 3


def test_bicep_builds_to_stdout_without_a_restore_and_cfn_lint_reads_the_template(tmp_path: Path, tree: Path) -> None:
    bin_dir, log = fakes(tmp_path, "bicep", "cfn-lint")
    files = ["infra/bicep/main.bicep", "infra/cfn/stack.yaml"]
    code, out = run(tmp_path, bin_dir, "run", str(tree), "--files", *files)
    assert code == 0 and out["status"] == "passed", out
    assert [c["argv"] for c in calls(log)] == [
        ["bicep", "build", "infra/bicep/main.bicep", "--stdout", "--no-restore"],
        ["cfn-lint", "infra/cfn/stack.yaml"],
    ]
    (tree / "infra" / "bicep" / "main.bicep").write_text("module m 'br:example.azurecr.io/m:1' = {}\n", "utf-8")
    code, out = run(tmp_path, bin_dir, "check", str(tree), "--files", "infra/bicep/main.bicep")
    assert out["validators"][0]["status"] == "skipped" and "registry modules" in out["validators"][0]["why"]


def hit(check: str, resource: str, file: str, line: int) -> dict[str, Any]:
    return {"check": check, "resource": resource, "file": file, "line": line, "pillar": "Reliability", "what": "x"}


def test_closes_tells_gone_kept_and_new_and_a_broken_file_closes_nothing(tmp_path: Path) -> None:
    before = {
        "resources": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
        "unresolved": [],
        "checks": {"resilience": [hit("one-zone", "a", "x.tf", 3), hit("one-zone", "b", "y.tf", 4)]},
    }
    after = {
        "resources": [{"id": "b"}, {"id": "c"}],
        "unresolved": [{"kind": "parse-error", "file": "x.tf", "detail": "line 9: unexpected"}],
        "checks": {"resilience": [hit("one-zone", "b", "y.tf", 5)], "network": [hit("open", "c", "z.tf", 1)]},
    }
    paths = []
    for name, data in (("before", before), ("after", after)):
        paths.append(tmp_path / f"{name}.json")
        paths[-1].write_text(json.dumps(data), encoding="utf-8")
    code, out = run(tmp_path, None, "closes", *map(str, paths))
    assert code == 1 and out["status"] == "failed"
    assert out["closed"] == [] and [h["resource"] for h in out["hidden_by_parse"]] == ["a"]
    assert [(h["resource"], h["now"]) for h in out["kept"]] == [("b", "y.tf:5")]
    assert [h["check"] for h in out["new"]] == ["open"] and out["not_parsed"] == {"x.tf": "line 9: unexpected"}


def test_the_example_records_hits_are_what_the_scripts_count(tmp_path: Path, cloud_repo: Path) -> None:
    """The example record's change, made again on a copy of acme-cloud: the same four hits close and none is new."""
    copy = tmp_path / "acme-cloud"
    shutil.copytree(cloud_repo, copy, ignore=shutil.ignore_patterns(".git"))
    record = json.loads(EXAMPLE.read_text("utf-8"))
    diff = next(b["code"] for b in record["section"]["blocks"] if b["type"] == "code")
    subprocess.run(["git", "init", "-q"], cwd=copy, check=True, timeout=60)
    subprocess.run(["git", "apply", "-"], cwd=copy, input=diff, text=True, check=True, timeout=60)
    before = subprocess.run(
        [sys.executable, str(INVENTORY), str(cloud_repo), "--checks"], capture_output=True, text=True, check=True
    ).stdout
    after = subprocess.run(
        [sys.executable, str(INVENTORY), str(copy), "--checks"], capture_output=True, text=True, check=True
    ).stdout
    (tmp_path / "before.json").write_text(before, encoding="utf-8")
    (tmp_path / "after.json").write_text(after, encoding="utf-8")
    code, out = run(tmp_path, None, "closes", str(tmp_path / "before.json"), str(tmp_path / "after.json"))
    facts = record["facts"]
    assert (
        code == 0 and out["counts"]["before"] == facts["hits_before"] and out["counts"]["after"] == facts["hits_after"]
    )
    assert sorted(h["check"] for h in out["closed"]) == [
        "nsg-open-from-anywhere", "single-instance", "single-zone-database", "single-zone-plan",
    ]  # fmt: skip
    assert out["counts"]["new"] == facts["hits_new"] == 0
    assert sorted(record["work"]["files"]) == sorted(
        line.split(" b/")[-1] for line in diff.splitlines() if line.startswith("diff --git")
    )
