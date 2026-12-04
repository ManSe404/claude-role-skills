#!/usr/bin/env python3
"""Measure the code committed by a Claude executor on a hold-out project."""

from __future__ import annotations

import argparse
import base64
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import claude_eval as claude
import codex_eval as ce
from code_eval_grade import CHECKS, grade, records, trace_result
from code_eval_project import build, load_case
from code_eval_proxy import proxy
from code_eval_sandbox import TRIAL, Mount, Sandbox, probe, python_runtime, required
from codex_eval_grade import Row, unlinked_file

ROOT = ce.ROOT
TOOLS = Path(__file__).resolve().parent


def packs_at(source: Path, dest: Path) -> None:
    # Copy only ordinary committed files. Never dereference a link into the source checkout or the eval tree.
    for path in (source / "plugins").rglob("*"):
        rel = path.relative_to(source / "plugins")
        if "evals" in rel.parts:
            continue
        if path.is_symlink():
            raise ValueError(f"linked plugin entry: {rel}")
        if path.is_file():
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            shutil.copymode(path, target)


def snapshot(box: Sandbox, ws: Path, spec: Row, base: str | None = None) -> Row:
    args = ["python", "-I", "/inspect/code_eval_snapshot.py", spec["project"], spec["run_id"]]
    if base:
        args.append(base)
    inspect = ("code_eval_snapshot.py", "codex_eval.py", "codex_eval_grade.py")
    mounts = tuple((TOOLS / name, Path("/inspect") / name) for name in inspect)
    cmd = box.command(ws, args, mounts=mounts, readonly=True, cwd=TRIAL / "work")
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    if proc.returncode:
        raise ValueError(f"Git inspection failed: {proc.stderr[-1500:].decode(errors='replace')}")
    data: Row = json.loads(proc.stdout)
    return data


def trial(case: ce.Case, rep: int, run: Row, out: Path, source: Path, packs: Path, box: Sandbox, binary: Path) -> Row:
    name = case.path.name
    code = case.path
    spec = json.loads((code / "case.json").read_bytes())
    dest = out / f"{name}.{rep}"
    dest.mkdir()
    row: Row = dict(
        case=name,
        rep=rep,
        commit=run["commit"],
        model=run["model"],
        status="incomplete",
        cost_usd=None,
        hashes=case.hashes,
        proxy_requests=[],
        probe_requests=[],
        grades={k: dict(status="unassessed", reason="trial incomplete") for k in CHECKS},
    )
    start = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="code-trial-") as tmp:
            ws = Path(tmp).resolve()
            if ws.is_relative_to(ROOT):
                raise ValueError("temporary trial must be outside the repository")
            work = ws / "work"
            work.mkdir()
            (ws / "home").mkdir()
            (ws / "worktrees").mkdir()
            build(work, case, spec, source)
            before = snapshot(box, ws, spec)
            mounts: tuple[Mount, ...] = ((packs, Path("/packs")), (binary, Path("/opt/claude")))
            args = [
                "/opt/claude",
                "-p",
                "--model",
                run["model"],
                "--output-format",
                "stream-json",
                "--verbose",
                "--no-session-persistence",
                "--forward-subagent-text",
                "--dangerously-skip-permissions",
                "--strict-mcp-config",
                "--disallowedTools",
                "WebFetch",
                "WebSearch",
                "--max-budget-usd",
                str(run["max_cost_usd"]),
            ]
            for pack in sorted(packs.iterdir()):
                args.extend(["--plugin-dir", f"/packs/{pack.name}"])
            with claude.claude_environment() as env:
                home = Path(env["HOME"])
                row["probe"] = probe(box, ws, mounts, home, row["probe_requests"])
                with proxy(row["proxy_requests"]) as sock:
                    cmd = box.command(ws, args, mounts=mounts, home=home, egress=sock, cwd=TRIAL / "work")
                    rc, error = ce.execute(
                        cmd,
                        ws,
                        case.prompt,
                        dest / "trace.jsonl",
                        dest / "stderr.log",
                        case.timeout,
                        {},
                        set_pages_dir=False,
                        pipe_output=True,
                    )
            row["exit_code"] = rc
            if (work / "pages").resolve() != work / "pages":
                raise ValueError("run evidence directory is linked")
            ce.copy_run_files(work, dest / "run")
            folder = work / "pages" / spec["project"] / "runs" / spec["run_id"]
            counter = folder / "gates.json"
            counts = {}
            if unlinked_file(counter):
                counts = json.loads(counter.read_bytes())
                ce.save(dest / "run" / counter.relative_to(work), counts)
            record, valid = records(dest / "run", spec, source)
            row["grades"]["record-valid"] = valid
            result, attempts = trace_result(dest / "trace.jsonl")
            row["cost_usd"] = claude.native_measurement(result, "total_cost_usd")
            after = snapshot(box, ws, spec, before["commit"])
            if "patch" in after:
                (dest / "change.patch").write_bytes(base64.b64decode(after.pop("patch"), validate=True))
            row["grades"] = grade(box, spec, code / "hidden", before, after, record, valid, attempts, counts)
            if error or result.get("is_error") or result.get("subtype") != "success":
                raise ValueError(error or f"Claude ended with {result.get('subtype')}")
            row["status"] = "pass" if all(g["status"] == "pass" for g in row["grades"].values()) else "fail"
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as exc:
        row["error"] = str(exc)
    finally:
        row["duration_seconds"] = round(time.monotonic() - start, 2)
        ce.save(dest / "trial.json", row)
    return row


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", nargs="+", required=True, metavar="CASE")
    parser.add_argument("--repeats", type=ce.positive, default=3)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--max-cost-usd", type=float, default=10)
    parser.add_argument("--keep-going", action="store_true")
    args = parser.parse_args(argv)
    if not math.isfinite(args.max_cost_usd) or args.max_cost_usd <= 0:
        parser.error("cost cap must be finite and positive")
    names = list(dict.fromkeys(args.cases))
    definitions = TOOLS / "code_evals"
    available = {p.parent.name for p in definitions.glob("*/case.json")}
    if unknown := set(names) - available:
        parser.error("unknown code cases: " + ", ".join(sorted(unknown)))
    out = args.out.resolve()
    if out.is_relative_to(ROOT) or Path(tempfile.gettempdir()).resolve().is_relative_to(out):
        parser.error("--out must be outside the repository and cannot contain temporary trials")
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("--out must be empty")
    bwrap, binary = required("bwrap"), Path(required("claude"))
    with tempfile.TemporaryDirectory(prefix="code-source-") as tmp:
        stage = Path(tmp).resolve()
        source = stage / "source"
        source.mkdir()
        commit = ce.export_commit(ROOT, source, args.commit, ce.clean_env(stage))
        for name in names:
            shutil.copytree(
                definitions / name,
                stage / "cases" / name,
                ignore=shutil.ignore_patterns(
                    "solutions", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", "*.pyc"
                ),
            )
        cases = [load_case(stage / "cases" / name) for name in names]
        packs = stage / "packs"
        packs_at(source, packs)
        box = Sandbox(bwrap, stage / "python")
        python_runtime(source, box.runtime)
        run = dict(
            harness_sha256=ce.hashes(
                [
                    *TOOLS.glob("code_eval*.py"),
                    TOOLS / "codex_eval.py",
                    TOOLS / "codex_eval_grade.py",
                    TOOLS / "claude_eval.py",
                ],
                TOOLS,
            ),
            commit=commit,
            model=args.model,
            repeats=args.repeats,
            max_cost_usd=args.max_cost_usd,
            keep_going=args.keep_going,
            trials=[],
            total_cost_usd=0.0,
            unreported_costs=0,
            summary={name: dict(passes=0, runs=0, not_run=args.repeats, incomplete=0) for name in names},
        )
        return claude.serial_cases(
            args,
            cases,
            out,
            run,
            lambda c, r: trial(c, r, run, out, source, packs, box, binary),
        )


if __name__ == "__main__":
    sys.exit(main())
