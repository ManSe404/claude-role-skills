#!/usr/bin/env python3
"""Run the offline validators this machine has over the infrastructure code a change touches, and say what it closed.

Usage: python3 iac_validate.py check WORKTREE [--files FILE ...] [--online]
       python3 iac_validate.py run WORKTREE [--files FILE ...] [--online] [--run FOLDER] [--timeout SECONDS]
       python3 iac_validate.py closes BEFORE.json AFTER.json

`check` lists the validators the files need and whether each can run here; `run` runs those that can. The validators,
each only when its program is here and it can run without the network:
- `terraform fmt -check -diff` on the changed .tf files: no init and no providers;
- `terraform validate` in each Terraform root those files belong to (the nearest folder up with a `terraform` block),
  after `terraform init -backend=false -input=false -plugin-dir=...`, only when every provider in the root's
  `.terraform.lock.hcl` is in a local plugin folder (`$TF_PLUGIN_CACHE_DIR`, or the root's own `.terraform/providers`
  from an earlier init) and no module comes from a registry, so nothing is fetched. With --online, the person's
  opt-in, init may fetch providers and modules from their registries instead;
- `bicep build --stdout --no-restore` on the changed .bicep files, with `bicep` on PATH or the one `az bicep install`
  keeps in ~/.azure/bin, never through `az`, which may install or upgrade it from the network; a file that uses
  registry modules (br:, ts:) is skipped without --online;
- `cfn-lint` on the changed CloudFormation templates.
An ARM JSON template has no offline validator here, and says so. A validator that is not here or cannot run offline is
listed as missing or skipped with its reason, never as passed: none ran is not a pass.

It never runs terraform plan, apply, refresh or import, never opens state, variable or parameter files, and starts each
validator with the cloud credential variables removed, Terraform's version check off (CHECKPOINT_DISABLE), an empty
CLI configuration (so no credentials or network mirrors are read from it) and `.terraform` in a temporary folder
outside the worktree, which it removes. With --run FOLDER the failures are counted in FOLDER/gates.json through
gates.py beside this script, as for the repository's own checks: three in a row is `blocked` (ADR 0017).

`closes` compares two `cloud_inventory.py --checks` outputs, before and after the change: each review hit by check and
resource, closed (gone), kept (still there, with its new place) or new, and the files that no longer parse. A hit is a
place to read, not a finding, and a hit that vanished because its file no longer parses is not closed.

Exit 0 when every validator that ran passed (`check`: always; `closes`: when nothing new appeared and everything
parses); 1 when one failed (or a hit is new, or a file no longer parses); 2 on a usage error. JSON on stdout; standard
library only. It changes nothing in the worktree: validators run with --check, --stdout or a temporary data folder.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cloud_inventory  # noqa: E402  (the skill's copy, beside this script)
import gates  # noqa: E402

DEFAULT_TIMEOUT = 600.0
# The variables that carry cloud or registry credentials; a validator never sees them.
CREDENTIAL_PREFIXES = (
    "ARM_", "AZURE_", "AWS_", "GOOGLE_", "GCLOUD_", "CLOUDSDK_", "TF_VAR_", "TF_TOKEN_", "TFE_", "ALICLOUD_",
    "DIGITALOCEAN_", "OCI_", "IBMCLOUD_", "SCALEWAY_", "HCLOUD_", "LINODE_", "KUBECONFIG",
)  # fmt: skip
CREDENTIAL_NAMES = {"GITHUB_TOKEN", "GH_TOKEN", "TF_CLI_CONFIG_FILE", "TERRAFORM_CONFIG", "TF_PLUGIN_CACHE_DIR"}
TERRAFORM_BLOCK = re.compile(r"^\s*terraform\s*\{", re.M)
MODULE_SOURCE = re.compile(r'^\s*module\s+"[^"]*"\s*\{[^}]*?^\s*source\s*=\s*"([^"]*)"', re.M | re.S)
LOCK_PROVIDER = re.compile(r'^provider\s+"([^"]+)"\s*\{[^}]*?^\s*version\s*=\s*"([^"]+)"', re.M | re.S)
BICEP_REGISTRY = re.compile(r"^\s*(?:module|import|using)\b[^\n]*'(?:br|ts)[:/]", re.M)
CFN_MARK = re.compile(r"AWSTemplateFormatVersion|['\"]?Type['\"]?\s*:\s*['\"]?AWS::")
ARM_MARK = re.compile(r"deploymentTemplate\.json")
ARCH = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64", "i386": "386", "i686": "386"}


class UsageError(Exception):
    """A wrong option or an unreadable file: exit 2 with the message on stderr."""


@dataclass
class Validator:
    name: str
    command: str  # as the record shows it: relative paths and variable names, never this machine's
    argv: list[str] = field(default_factory=list)
    status: str = "ready"  # ready, missing, skipped
    why: str = ""
    data_dir: bool = False  # terraform init and validate share a temporary data folder per root
    root: str = ""


@dataclass
class Files:
    terraform: list[str] = field(default_factory=list)
    bicep: list[str] = field(default_factory=list)
    cloudformation: list[str] = field(default_factory=list)
    arm: list[str] = field(default_factory=list)
    not_read: list[str] = field(default_factory=list)
    other: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------- which files, of which kind


def _rel(path: Path, worktree: Path) -> str:
    return path.resolve().relative_to(worktree).as_posix()


def all_files(worktree: Path) -> list[str]:
    found: list[str] = []
    for path in sorted(worktree.rglob("*")):
        parts = path.relative_to(worktree).parts
        if path.is_file() and not any(p in cloud_inventory.SKIP_DIRS for p in parts[:-1]):
            found.append(path.relative_to(worktree).as_posix())
    return found


def classify(worktree: Path, names: list[str]) -> Files:
    files = Files()
    for name in names:
        path = (worktree / name).resolve()
        if not path.is_relative_to(worktree):
            raise UsageError(f"{name} is outside the worktree")
        rel = _rel(path, worktree)
        if rel.endswith(cloud_inventory.NOT_READ_SUFFIXES):
            files.not_read.append(rel)
        elif not path.is_file():
            files.other.append(rel)  # deleted by the change, or never there
        elif rel.endswith(".tf"):
            files.terraform.append(rel)
        elif rel.endswith(".bicep"):
            files.bicep.append(rel)
        elif rel.endswith(cloud_inventory.TEMPLATE_SUFFIXES):
            text = path.read_text(encoding="utf-8", errors="replace")
            if CFN_MARK.search(text):
                files.cloudformation.append(rel)
            elif rel.endswith(".json") and ARM_MARK.search(text):
                files.arm.append(rel)
            else:
                files.other.append(rel)
        else:
            files.other.append(rel)
    return files


# ---------------------------------------------------------------------------- the validators this machine has


def terraform_root(worktree: Path, rel: str) -> str:
    """The nearest folder up from the file that holds a `terraform` block, else the file's own folder."""
    start = (worktree / rel).parent
    folder = start
    while folder.is_relative_to(worktree):
        for tf in sorted(folder.glob("*.tf")):
            if TERRAFORM_BLOCK.search(tf.read_text(encoding="utf-8", errors="replace")):
                return _rel(folder, worktree) if folder != worktree else "."
        if folder == worktree:
            break
        folder = folder.parent
    return _rel(start, worktree) if start != worktree else "."


def target() -> str:
    system = {"darwin": "darwin", "win32": "windows"}.get(sys.platform, "linux")
    return f"{system}_{ARCH.get(platform.machine().lower(), platform.machine().lower())}"


def plugin_folders(worktree: Path, root: str) -> list[tuple[Path, str]]:
    """Local folders that may hold the providers, each with the form the record shows."""
    folders: list[tuple[Path, str]] = []
    cache = os.environ.get("TF_PLUGIN_CACHE_DIR", "")
    if cache and Path(cache).is_dir():
        folders.append((Path(cache), "$TF_PLUGIN_CACHE_DIR"))
    own = worktree / root / ".terraform" / "providers"
    if own.is_dir():
        folders.append((own, ".terraform/providers"))
    return folders


def offline_init(worktree: Path, root: str) -> tuple[str | None, str]:
    """The plugin folder (as the record shows it) that holds every locked provider, or None with the reason."""
    folder = worktree / root
    texts = [p.read_text(encoding="utf-8", errors="replace") for p in sorted(folder.glob("*.tf"))]
    remote = sorted({s for t in texts for s in MODULE_SOURCE.findall(t) if not s.startswith(("./", "../"))})
    if remote:
        return None, f"module from a registry or a remote ({remote[0]}): init would fetch it"
    lock = folder / ".terraform.lock.hcl"
    if not lock.is_file():
        return None, "no .terraform.lock.hcl, so the providers' versions are unknown and cannot be found offline"
    providers = LOCK_PROVIDER.findall(lock.read_text(encoding="utf-8", errors="replace"))
    for path, shown in plugin_folders(worktree, root):
        if all((path / source / version / target()).is_dir() for source, version in providers):
            return shown, ""
    if not providers:
        return None, ".terraform.lock.hcl names no provider"
    return None, "the providers in .terraform.lock.hcl are not in a local plugin folder ($TF_PLUGIN_CACHE_DIR)"


def bicep_program() -> str | None:
    found = shutil.which("bicep")
    if found:
        return found
    kept = Path.home() / ".azure" / "bin" / "bicep"
    return str(kept) if kept.is_file() and os.access(kept, os.X_OK) else None


def validators(worktree: Path, files: Files, online: bool) -> list[Validator]:
    found: list[Validator] = []
    terraform = shutil.which("terraform")
    if files.terraform:
        command = ["terraform", "fmt", "-check", "-diff", "-no-color", *files.terraform]
        fmt = Validator("terraform fmt", " ".join(command), [terraform or "terraform", *command[1:]])
        if not terraform:
            fmt.status, fmt.why = "missing", "terraform is not on PATH"
        found.append(fmt)
        for root in sorted({terraform_root(worktree, f) for f in files.terraform}):
            init = ["terraform", f"-chdir={root}", "init", "-backend=false", "-input=false", "-no-color"]
            plugin, why = (None, "") if online else offline_init(worktree, root)
            if plugin:
                init.append(f"-plugin-dir={plugin}")
            validate = ["terraform", f"-chdir={root}", "validate", "-no-color"]
            steps = [Validator(f"terraform init {root}", " ".join(init)), Validator(f"terraform validate {root}", "")]
            steps[1].command = " ".join(validate)
            for step, argv in zip(steps, (init, validate), strict=True):
                step.argv, step.data_dir, step.root = [terraform or "terraform", *argv[1:]], True, root
                if not terraform:
                    step.status, step.why = "missing", "terraform is not on PATH"
                elif not online and not plugin:
                    step.status, step.why = "skipped", f"{why}; --online, the person's opt-in, lets init fetch them"
            if plugin and plugin != "$TF_PLUGIN_CACHE_DIR":
                steps[0].argv[-1] = f"-plugin-dir={plugin}"
            elif plugin:
                steps[0].argv[-1] = f"-plugin-dir={os.environ['TF_PLUGIN_CACHE_DIR']}"
            found += steps
    bicep = bicep_program()
    for rel in files.bicep:
        registry = bool(BICEP_REGISTRY.search((worktree / rel).read_text(encoding="utf-8", errors="replace")))
        command = ["bicep", "build", rel, "--stdout", *([] if online and registry else ["--no-restore"])]
        step = Validator(f"bicep build {rel}", " ".join(command), [bicep or "bicep", *command[1:]])
        if not bicep:
            step.status, step.why = "missing", "bicep is not on PATH nor in ~/.azure/bin (never run through az)"
        elif registry and not online:
            step.status, step.why = "skipped", "it uses registry modules, which need a restore from the network"
        found.append(step)
    if files.cloudformation:
        lint = shutil.which("cfn-lint")
        command = ["cfn-lint", *files.cloudformation]
        step = Validator("cfn-lint", " ".join(command), [lint or "cfn-lint", *command[1:]])
        if not lint:
            step.status, step.why = "missing", "cfn-lint is not on PATH"
        found.append(step)
    for rel in files.arm:
        why = "no offline validator for ARM JSON here; cloud_inventory.py parses it"
        found.append(Validator(f"arm {rel}", "", [], "missing", why))
    return found


# ---------------------------------------------------------------------------- running them


def clean_env(data_dir: Path | None, config: Path) -> dict[str, str]:
    """This environment without credentials, with the version check off and an empty CLI configuration."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(CREDENTIAL_PREFIXES) and k not in CREDENTIAL_NAMES}
    env |= {"CHECKPOINT_DISABLE": "1", "TF_IN_AUTOMATION": "1", "TF_INPUT": "0", "TF_CLI_CONFIG_FILE": str(config)}
    if data_dir is not None:
        env["TF_DATA_DIR"] = str(data_dir)
    return env


def run_all(worktree: Path, found: list[Validator], timeout: float) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="iac-validate-") as scratch:
        config = Path(scratch) / "terraformrc"
        config.write_text("", encoding="utf-8")
        failed_init: set[str] = set()
        for step in found:
            entry: dict[str, Any] = {"name": step.name, "command": step.command, "status": step.status}
            if step.status != "ready":
                results.append(entry | {"why": step.why})
                continue
            if step.data_dir and step.root in failed_init:
                results.append(entry | {"status": "skipped", "why": "terraform init failed in this root"})
                continue
            data = Path(scratch) / f"data-{abs(hash(step.root))}" if step.data_dir else None
            done = gates.execute(step.argv, worktree, timeout=timeout, env=clean_env(data, config))
            if done.error:
                result, summary = "error", f"could not start: {done.error}"
            elif done.timed_out:
                result, summary = "error", f"timed out after {timeout:g} s"
            elif done.code == 0:
                result, summary = "pass", f"exit 0 in {done.seconds:g} s"
            else:
                result, summary = "fail", f"exit {done.code} in {done.seconds:g} s"
            line = gates.last_line(done.output)
            if result != "pass" and line:
                summary += f": {line}"
            if result != "pass" and step.name.startswith("terraform init"):
                failed_init.add(step.root)
            entry |= {"status": result, "result": result, "passed": result == "pass", "summary": summary}
            entry["output_tail"] = gates.tail(done.output) if done.output else ([done.error] if done.error else [])
            results.append(entry)
    return results


def cmd_check(worktree: Path, files: Files, online: bool) -> dict[str, Any]:
    found = validators(worktree, files, online)
    listed = [{"name": v.name, "command": v.command, "status": v.status, "why": v.why} for v in found]
    ready = sum(1 for v in found if v.status == "ready")
    message = f"{ready} of {len(found)} validator(s) can run here" if found else "no infrastructure file to validate"
    return {"status": "ok", "worktree": str(worktree), "files": vars(files), "validators": listed, "message": message}


def cmd_run(worktree: Path, files: Files, args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    folder = gates.run_folder(args.run, worktree) if args.run is not None else None
    results = run_all(worktree, validators(worktree, files, args.online), args.timeout)
    ran = [r for r in results if "result" in r]
    failed = [r["name"] for r in ran if not r["passed"]]
    not_run = [{"name": r["name"], "command": r["command"], "status": r["status"], "why": r["why"]} for r in results]
    not_run = [n for n in not_run if n["status"] in ("missing", "skipped")]
    status = "failed" if failed else "passed" if ran else "none-ran"
    output: dict[str, Any] = {"status": status, "worktree": str(worktree), "files": vars(files), "validators": results}
    output["tests"] = [{"command": r["command"], "result": r["result"], "summary": r["summary"]} for r in ran]
    output["not_run"] = not_run
    message = f"failed: {', '.join(failed)}" if failed else f"{len(ran)} validator(s) ran and passed"
    if not_run:
        message += f"; {len(not_run)} did not run here and are not a pass: {', '.join(n['name'] for n in not_run)}"
    if folder is not None and ran:
        counter = gates.count(folder, ran)
        output["counter"] = counter
        if counter["limit_reached"]:
            output["status"] = "blocked"
            message += f"; {', '.join(counter['limit_reached'])} failed {gates.FAILURE_LIMIT} times in a row: blocked"
    output["message"] = message
    return output, 1 if failed else 0


# ---------------------------------------------------------------------------- what the change closed


def read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("checks"), dict):
        raise UsageError(f"{path} is not the output of cloud_inventory.py --checks")
    return data


def hits_of(data: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    hits: dict[tuple[str, str], dict[str, Any]] = {}
    for family, items in data["checks"].items():
        for hit in items if isinstance(items, list) else []:
            hits[(str(hit.get("check")), str(hit.get("resource")))] = {"family": family, **hit}
    return hits


def broken(data: dict[str, Any]) -> dict[str, str]:
    return {str(u.get("file")): str(u.get("detail")) for u in data.get("unresolved", []) if u.get("kind") == "parse-error"}


def cmd_closes(before_path: Path, after_path: Path) -> tuple[dict[str, Any], int]:
    before, after = read_json(before_path), read_json(after_path)
    old, new = hits_of(before), hits_of(after)
    newly_broken = {f: d for f, d in broken(after).items() if f not in broken(before)}
    resources = {str(r.get("id")) for r in after.get("resources", []) if isinstance(r, dict)}

    def place(hit: dict[str, Any]) -> str:
        return f"{hit.get('file')}:{hit.get('line')}" if hit.get("line") else str(hit.get("file"))

    def short(hit: dict[str, Any]) -> dict[str, Any]:
        keys = ("family", "check", "pillar", "resource", "name", "what")
        return {k: hit.get(k) for k in keys} | {"where": place(hit)}

    closed, unparsed = [], []
    for key, hit in old.items():
        if key in new:
            continue
        entry = short(hit) | {"resource_gone": key[1] not in resources}
        (unparsed if hit.get("file") in newly_broken else closed).append(entry)
    kept = [short(hit) | {"now": place(new[key])} for key, hit in old.items() if key in new]
    added = [short(hit) for key, hit in new.items() if key not in old]
    output = {"closed": closed, "kept": kept, "new": added, "not_parsed": newly_broken, "hidden_by_parse": unparsed}
    output["counts"] = {"before": len(old), "after": len(new), "closed": len(closed), "kept": len(kept)}
    output["counts"] |= {"new": len(added), "not_parsed": len(newly_broken)}
    bad = bool(added or newly_broken)
    output["status"] = "failed" if bad else "ok"
    output["message"] = (
        f"{len(closed)} hit(s) gone, {len(kept)} kept, {len(added)} new"
        + (f"; {len(newly_broken)} file(s) no longer parse, so their hits are not closed" if newly_broken else "")
    )
    return output, 1 if bad else 0


# ---------------------------------------------------------------------------- the command line


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = top.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("worktree", type=Path, help="the run's worktree")
    common.add_argument("--files", nargs="+", metavar="FILE", help="the files the change touches (default: all)")
    common.add_argument("--online", action="store_true", help="the person's opt-in: init and restore may fetch")
    commands.add_parser("check", parents=[common], help="the validators the files need and whether each can run")
    run = commands.add_parser("run", parents=[common], help="run the validators that can run here")
    run.add_argument("--run", type=Path, metavar="FOLDER", help="the run folder whose gates.json counts failures")
    run.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, metavar="SECONDS", help="per command")
    closes = commands.add_parser("closes", help="compare the review hits before and after the change")
    closes.add_argument("before", type=Path)
    closes.add_argument("after", type=Path)
    return top


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        if args.command == "closes":
            result, code = cmd_closes(args.before, args.after)
        else:
            worktree = args.worktree.resolve()
            if not worktree.is_dir():
                raise UsageError(f"{args.worktree} is not a folder")
            files = classify(worktree, args.files if args.files else all_files(worktree))
            if args.command == "check":
                result, code = cmd_check(worktree, files, args.online), 0
            else:
                if not args.timeout > 0:
                    raise UsageError("--timeout must be more than 0 seconds")
                result, code = cmd_run(worktree, files, args)
    except (UsageError, gates.UsageError) as exc:
        print(f"iac_validate: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
