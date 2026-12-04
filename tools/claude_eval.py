#!/usr/bin/env python3
"""Measure workflow cases serially with Claude and grade their replies with the Codex harness's GPT judge."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import codex_eval as ce
from codex_eval_grade import Row, majority, unlinked_file

ROOT = ce.ROOT
MAC_NATIVE_TMP = Path("/private/tmp")  # Claude uses this short path for the Darwin sandbox.


def oauth_entry(data: bytes) -> Row:
    obj = json.loads(data)
    entry = obj.get("claudeAiOauth") if isinstance(obj, dict) else None
    if not isinstance(entry, dict) or not entry:
        raise ValueError("missing claudeAiOauth entry")
    return entry


@contextmanager
def claude_environment() -> Iterator[dict[str, str]]:
    source = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / ".credentials.json"
    try:
        with source.open("rb") as stream:
            initial = os.fstat(stream.fileno())
            original = stream.read()
        oauth = oauth_entry(original)
    except (OSError, ValueError) as exc:
        raise SystemExit(
            f"Claude eval requires {source} with claudeAiOauth ({exc}). A macOS keychain login is not supported yet."
        ) from None

    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "claude-role-skills"
    cache.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="claude-eval-home-", dir=cache)).resolve()
    home = root / "home"
    local = home / ".claude" / source.name
    keep = False
    try:
        local.parent.mkdir(parents=True, mode=0o700)
        local.touch(mode=0o600)
        local.write_text(json.dumps({"claudeAiOauth": oauth}))
        env = ce.clean_env(home)
        del env["CODEX_HOME"]
        try:
            yield dict(env, CLAUDE_CONFIG_DIR=str(local.parent))
        finally:
            try:
                if not unlinked_file(local):
                    raise ValueError("temporary credential missing or linked")
                updated = oauth_entry(local.read_bytes())
                if updated != oauth:
                    merged = dict(json.loads(original), claudeAiOauth=updated)
                    ce.write_refreshed_auth(source, json.dumps(merged).encode(), original, initial)
            except (OSError, ValueError) as exc:
                keep = local.exists()
                print(
                    f"Warning: could not sync Claude credentials ({exc}). Temporary credential: {local}",
                    file=sys.stderr,
                )
    finally:
        if not keep:
            shutil.rmtree(root)


def unlock_dir(path: Path) -> None:
    mode = path.lstat().st_mode
    if stat.S_ISDIR(mode) and mode & 0o700 != 0o700:
        path.chmod(mode | stat.S_IRWXU)


def remove_temp(root: Path) -> None:
    # Only directories need write permission for unlink. Leave file modes and link targets alone.
    if root.is_symlink():
        root.unlink()
        return
    unlock_dir(root)
    for folder, names, _ in os.walk(root, followlinks=False):
        for name in names:
            unlock_dir(Path(folder) / name)
    shutil.rmtree(root)


def archive_workspace(root: Path, dest: Path) -> None:
    sealed = root / "sealed"
    if sealed.exists():
        if sealed.is_symlink() or not sealed.is_dir():
            raise ValueError("Invalid sealed workspace directory")
        unlock_dir(sealed)
    ws = (sealed if sealed.exists() else root) / "home/cwd"
    trace = root / "out/trace.jsonl"
    if unlinked_file(trace) and trace.stat().st_size:
        shutil.copyfile(trace, dest / "trace.jsonl")
    if ws.resolve() != ws or not ws.is_dir():
        raise ValueError("Missing native workspace")
    ce.copy_run_files(ws, dest / "run")
    if not (dest / "trace.jsonl").is_file():
        raise ValueError("Missing or linked native trace")


def kept_workspace(tmp: Path, arm: Row, old_mac_dirs: set[Path]) -> Path:
    trace_path = arm.get("tracePath")
    if sys.platform == "darwin" and not trace_path:
        # If result.json was lost, the CLI may still have identified the folder it kept.
        for log in (tmp / "stderr.log", tmp / "stdout.log"):
            with log.open(errors="replace") as stream:
                for line in stream:
                    if match := re.search(r"⚠ kept (\S+/e-[A-Za-z0-9]{6}):", line):
                        trace_path = Path(match[1]) / "out/trace.jsonl"
    if trace_path:
        trace = Path(trace_path)
        root = trace.parent.parent
        if trace != root / "out/trace.jsonl":
            raise ValueError("Unexpected native trace path")
        private_tmp = root.parent == tmp and root.name.startswith("claude-eval-")
        mac_tmp = (
            sys.platform == "darwin"
            and root.parent == MAC_NATIVE_TMP
            and re.fullmatch(r"e-[A-Za-z0-9]{6}", root.name)
            and root not in old_mac_dirs
            and root.lstat().st_uid == os.getuid()
        )
        if not (private_tmp or mac_tmp):
            raise ValueError("Native trace outside this trial's sandbox")
    else:
        # A failure before result.json can still leave recoverable records and a trace.
        roots = [p for p in tmp.glob("claude-eval-*") if not p.is_symlink() and (p / "out").is_dir()]
        if len(roots) != 1:
            raise ValueError(f"Expected one kept native workspace, found {len(roots)}")
        root = roots[0]
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid native sandbox directory")
    return root


def collect_evidence(tmp: Path, dest: Path, arm: Row, old_mac_dirs: set[Path]) -> None:
    try:
        root = kept_workspace(tmp, arm, old_mac_dirs)
        try:
            archive_workspace(root, dest)
        finally:
            if root.parent != tmp:
                remove_temp(root)
    finally:
        remove_temp(tmp)


def grade_arm(arm: Row, case: ce.Case, judge: ce.Codex, record: Row, error: str) -> None:
    grades = record["grades"]
    seen = set()
    for native in arm["graders"]:
        name = native["name"]
        if name not in grades or name in seen:
            raise ValueError(f"Unexpected native grader {name}")
        seen.add(name)
        grade = grades[name]
        passed = native.get("passed")
        if not isinstance(passed, bool):
            grade["error"] = "Missing native verdict"
            continue
        grade["native"] = "pass" if passed else "fail"
        spec, rubric = case.graders[name]
        if spec["type"] != "llm":
            grade["status"] = grade["native"]
            continue
        reply = native.get("evidence")
        if spec.get("focus", "last_message") != "last_message" or not isinstance(reply, str) or not reply.strip():
            grade["error"] = "Missing final reply evidence"
            continue
        grade["reply_sha256"] = hashlib.sha256(reply.encode()).hexdigest()
        if not error:
            votes = [judge.vote(name, rubric, reply) for _ in range(3)]
            grade.update(votes=votes, status=majority(votes))
    if error:
        raise ValueError(error)
    statuses = {grade["status"] for grade in grades.values()}
    if "incomplete" not in statuses:
        record["status"] = "fail" if "fail" in statuses else "pass"


def native_measurement(result: Row, field: str) -> float:
    value = result.get(field)
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value) or value < 0:
        raise ValueError(f"Invalid native {field}")
    return float(value)


def trial(case: ce.Case, rep: int, run: Row, judge: ce.Codex, env: dict[str, str], out: Path) -> Row:
    dest = out / f"{case.path.name}.{rep}"
    dest.mkdir()
    record: Row = dict(
        case=case.path.name,
        rep=rep,
        commit=run["commit"],
        model=run["model"],
        claude_version=run["claude_version"],
        judge=run["judge"],
        hashes=case.hashes,
        status="incomplete",
        cost_usd=None,
        duration_seconds=None,
        exit_code=None,
        grades={
            n: dict(type=s["type"], native="incomplete", status="incomplete") for n, (s, _) in case.graders.items()
        },
    )
    cmd = ["claude", "plugin", "eval", ".", "--eval-dir", str(ce.EVALS), "--case", case.path.name]
    cmd += ["--scaffold", "--allow-tools", "Bash", "Write", "--runs", "1", "--ablation", "none"]
    cmd += ["--model", run["model"], "--trust-plugin", "--no-publish", "--keep-temp"]
    cmd += ["--max-cost-usd", str(run["max_cost_usd"]), "--output-dir", str(dest), "--json", str(dest / "result.json")]
    tmp = Path(tempfile.mkdtemp(prefix="claude-trial-")).resolve()
    mac_dirs = set(MAC_NATIVE_TMP.glob("e-*")) if sys.platform == "darwin" else set()
    arm: Row = {}
    try:
        code, error = ce.execute(
            cmd,
            ROOT,
            b"",
            tmp / "stdout.log",
            tmp / "stderr.log",
            case.timeout + 600,
            dict(env, TMPDIR=str(tmp)),
            set_pages_dir=False,
        )
        record["exit_code"] = code
        result_path = dest / "result.json"
        if not result_path.is_file():
            raise ValueError(error or "Native CLI produced no result.json")
        result = json.loads(result_path.read_bytes())
        if not isinstance(result, dict):
            raise ValueError("Invalid native result")
        record["cost_usd"] = native_measurement(result, "costUsd")
        record["duration_seconds"] = native_measurement(result, "durationSeconds")
        (native_case,) = result["cases"]
        if native_case["name"] != case.path.name:
            raise ValueError("Unexpected case in native result")
        (native_arm,) = native_case["arms"]["with"]
        if not isinstance(native_arm, dict):
            raise ValueError("Invalid native arm")
        arm = native_arm
        # Native threshold failure exits 1 even when only Haiku voted against the reply.
        if code == 1 and arm.get("passed") is False:
            error = ""
        if result.get("partial") or arm.get("error") or arm.get("aborted") or arm.get("skippedPaidGraders"):
            error = str(arm.get("error") or result.get("partialReason") or "Incomplete native evaluation")
        grade_arm(arm, case, judge, record, error)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        record.update(status="incomplete", error=str(exc))
    finally:
        try:
            collect_evidence(tmp, dest, arm, mac_dirs)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            record.update(status="incomplete", evidence_error=str(exc))
    ce.save(dest / "trial.json", record)
    return record


def run_cases(args: argparse.Namespace, cases: list[ce.Case], out: Path, env: dict[str, str], judge: ce.Codex) -> int:
    def version(cmd: list[str], clean_env: dict[str, str]) -> str:
        return subprocess.check_output(cmd, cwd=ROOT, env=clean_env, timeout=30, text=True).strip()

    counts = {c.path.name: dict(passes=0, runs=0, not_run=args.repeats, incomplete=0) for c in cases}
    run: Row = dict(
        commit=version(["git", "rev-parse", "HEAD"], env),
        model=args.model,
        claude_version=version(["claude", "--version"], env),
        judge=dict(
            model=judge.model,
            effort=judge.effort,
            votes=3,
            codex_version=version([judge.binary, "--version"], judge.env),
        ),
        isolation=dict(
            home="temporary",
            claude_env=sorted(env.keys() | {"TMPDIR"}),
            judge_env=sorted(judge.env.keys() | {"CLAUDE_PAGES_DIR"}),
        ),
        max_cost_usd=args.max_cost_usd,
        keep_going=args.keep_going,
        repeats=args.repeats,
        summary=counts,
        trials=[],
        total_cost_usd=0.0,
        unreported_costs=0,
    )
    return serial_cases(args, cases, out, run, lambda case, rep: trial(case, rep, run, judge, env, out))


def serial_cases(
    args: argparse.Namespace, cases: list[ce.Case], out: Path, run: Row, attempt: Callable[[ce.Case, int], Row]
) -> int:
    try:
        (out / "run.json").touch(exist_ok=False)
    except FileExistsError:
        raise SystemExit(f"Output directory already has a run: {out}") from None
    ce.save(out / "run.json", run)
    counts = run["summary"]
    print(out, flush=True)
    for case in cases:
        name = case.path.name
        count = counts[name]
        stopped = False
        for rep in range(1, args.repeats + 1):
            if stopped:
                status = "not run"
            else:
                row = attempt(case, rep)
                status = row["status"]
                count["passes"] += status == "pass"
                count["incomplete"] += status == "incomplete"
                count["runs"] += 1
                count["not_run"] -= 1
                if row["cost_usd"] is None:
                    run["unreported_costs"] += 1
                else:
                    run["total_cost_usd"] += row["cost_usd"]
                stopped = status != "pass" and not args.keep_going
            run["trials"].append(dict(case=name, rep=rep, status=status))
            ce.save(out / "run.json", run)
            print(f"{name}.{rep}  {status}", flush=True)
    width = max(4, *(len(name) for name in counts))
    print(f"{'Case':<{width}}  Passes  Runs  Not run")
    for name, count in counts.items():
        print(f"{name:<{width}}  {count['passes']:>6}  {count['runs']:>4}  {count['not_run']:>7}")
    print(f"Reported cost: ${run['total_cost_usd']:.4f} ({run['unreported_costs']} unreported)")
    return int(any(count["passes"] != args.repeats for count in counts.values()))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", nargs="+", required=True, metavar="CASE")
    parser.add_argument("--repeats", type=ce.positive, default=3)
    parser.add_argument("--out", type=Path, required=True, help="new or empty results directory outside the repository")
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--judge-model", default="gpt-6.2-sol")
    parser.add_argument("--judge-effort", default="medium")
    parser.add_argument("--max-cost-usd", type=float, default=10)
    parser.add_argument("--keep-going", action="store_true")
    args = parser.parse_args(argv)
    if not math.isfinite(args.max_cost_usd) or args.max_cost_usd <= 0:
        parser.error("--max-cost-usd must be positive and finite")
    available = {p.parent.name: p.parent for p in (ROOT / ce.EVALS).glob("*/case.yaml")}
    if unknown := set(args.cases) - available.keys():
        parser.error(f"unknown workflow cases: {', '.join(sorted(unknown))}")
    cases = [ce.Case.load(available[name]) for name in dict.fromkeys(args.cases)]
    out = args.out.resolve()
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "claude-role-skills"
    if out.is_relative_to(ROOT) or any(p.resolve().is_relative_to(out) for p in (Path(tempfile.gettempdir()), cache)):
        parser.error("--out must be outside the repository and cannot contain temporary workspaces or private homes")
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("--out must be empty")
    with claude_environment() as env, ce.isolated_environment() as judge_env:
        binary = shutil.which(os.environ.get("CODEX_BIN", "codex"))
        if not binary or not shutil.which("claude"):
            parser.error("both claude and codex (PATH or CODEX_BIN for codex) are required")
        judge = ce.Codex(str(Path(binary).absolute()), args.judge_model, args.judge_effort, judge_env)
        return run_cases(args, cases, out, env, judge)


if __name__ == "__main__":
    sys.exit(main())
