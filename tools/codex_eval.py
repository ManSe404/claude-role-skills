#!/usr/bin/env python3
"""Run workflow eval cases from one git commit and grade the recorded Codex trials."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from codex_eval_grade import (
    VOTE_PROMPT,
    VOTE_SCHEMA,
    Row,
    file_sha256,
    grade,
    grader_spec,
    matching_files,
    parse_vote,
    read_trace,
)

ROOT = Path(__file__).resolve().parents[1]
EVALS = Path("plugins/workflows/evals")


def hashes(files: Iterable[Path], root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): file_sha256(path) for path in files}


@dataclass
class Case:
    path: Path
    hashes: dict[str, str]
    prompt: bytes
    timeout: int
    graders: dict[str, tuple[dict[str, str], str]]
    skills: list[Path]

    @classmethod
    def load(cls, path: Path) -> Case:
        graders = {p.stem: grader_spec(p) for p in sorted((path / "graders").glob("*.md"))}
        if not graders:
            raise ValueError(f"No graders for {path.name}")
        files = [path / name for name in ("prompt.md", "fixture.sh", "case.yaml")]
        files.extend(p for p in sorted((path / "graders").rglob("*")) if p.is_file())
        prompt = files[0].read_bytes()
        metadata = prompt.split(b"---", 2)
        timeout = re.search(rb"^timeout_seconds: (\d+)\s*$", metadata[1], re.M) if len(metadata) == 3 else None
        # Workflow case.yaml files declare their packs as a block list of relative directories.
        manifest = (path / "case.yaml").read_text()
        packs = re.search(r"^plugins:\n((?:  - [^\n]+\n?)+)", manifest, re.M)
        if packs is None:
            raise ValueError(f"Missing plugin list for {path.name}")
        skills = []
        for pack in packs[1].splitlines():
            folder = (path / pack.removeprefix("  - ").strip()).resolve()
            if folder.parent != path.parents[2] or not (folder / "skills").is_dir():
                raise ValueError(f"Unknown pack in {path.name}: {pack}")
            skills.extend(sorted((folder / "skills").glob("*/SKILL.md")))
        return cls(path, hashes(files, path), prompt, int(timeout[1]) if timeout else 3600, graders, skills)


def execute(
    cmd: list[str], work: Path, data: bytes, stdout: Path, stderr: Path, timeout: int
) -> tuple[int | None, str]:
    """Stream output to disk and stop the process group on timeout."""
    env = {**os.environ, "CLAUDE_PAGES_DIR": str(work / "pages")}
    with stdout.open("wb") as out, stderr.open("wb") as err:
        try:
            with subprocess.Popen(
                cmd, cwd=work, env=env, stdin=subprocess.PIPE, stdout=out, stderr=err, start_new_session=True
            ) as proc:
                try:
                    proc.communicate(data, timeout=timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    return proc.wait(), f"Timed out after {timeout}s"
                return proc.returncode, "" if proc.returncode == 0 else f"{Path(cmd[0]).name} exited {proc.returncode}"
        except OSError as exc:
            return None, str(exc)


@dataclass(frozen=True)
class Codex:
    binary: str
    model: str
    effort: str

    def run(
        self, workspace: Path, dest: Path, prompt: bytes, timeout: int, judge: bool = False
    ) -> tuple[int | None, str]:
        cmd = [
            self.binary,
            "--ask-for-approval",
            "never",
            "exec",
            "--ignore-user-config",
            "--sandbox",
            "read-only" if judge else "workspace-write",
            "--skip-git-repo-check",
            "--color",
            "never",
            "--json",
        ]
        cmd += ["--model", self.model, "-c", f"model_reasoning_effort={json.dumps(self.effort)}"]
        if judge:
            schema = dest / "schema.json"
            schema.write_text(json.dumps(VOTE_SCHEMA))
            cmd += ["--ephemeral", "--output-schema", str(schema)]
        cmd += ["-C", str(workspace), "-o", str(dest / "reply.txt"), "-"]
        return execute(cmd, workspace, prompt, dest / "events.jsonl", dest / "stderr.log", timeout)

    def vote(self, name: str, rubric: str, reply: str) -> Row:
        row = self.vote_once(name, rubric, reply)
        if str(row.get("error", "")).startswith("Timed out"):
            # A judge that ran out of time has not judged: ask a fresh one, once.
            row = {**self.vote_once(name, rubric, reply), "attempts": 2}
        return row

    def vote_once(self, name: str, rubric: str, reply: str) -> Row:
        request = [{"id": name, "rubric": rubric, "reply": reply}]
        prompt = (VOTE_PROMPT + json.dumps(request, ensure_ascii=False)).encode()
        with tempfile.TemporaryDirectory(prefix="codex-vote-") as tmp:
            root = Path(tmp)
            _, error = self.run(root, root, prompt, 240, judge=True)
            if error:
                return {"error": error}
            try:
                return parse_vote((root / "reply.txt").read_text(), read_trace(root / "events.jsonl", root, {}), name)
            except (OSError, KeyError, TypeError, ValueError) as exc:
                return {"error": str(exc)}


def fixture_state(workspace: Path) -> dict[str, tuple[bytes, bytes, dict[str, str]]]:
    state = {}
    for marker in workspace.glob("*/.git"):
        git = ["git", "-C", str(marker.parent)]
        head = subprocess.check_output([*git, "rev-parse", "HEAD"], timeout=30)
        status = subprocess.check_output([*git, "status", "--porcelain=v1", "-z", "-uall", "--no-renames"], timeout=30)
        dirty = {}
        for entry in status.split(b"\0"):
            if not entry:
                continue
            name = os.fsdecode(entry[3:])
            path = marker.parent / name
            if path.is_symlink():
                dirty[name] = hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
            elif path.is_file():
                dirty[name] = file_sha256(path)
            elif path.exists():
                raise ValueError(f"Cannot hash fixture entry {name}")
        state[marker.parent.name] = head, status, dirty
    return state


def save(path: Path, record: Row) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def trial(case: Case, rep: int, codex: Codex, run: Row, out: Path) -> Path:
    dest = out / "trials" / f"{case.path.name}.{rep}"
    dest.mkdir()
    grades = {name: {"type": spec["type"], "status": "incomplete"} for name, (spec, _) in case.graders.items()}
    record = dict(
        run,
        case=case.path.name,
        rep=rep,
        hashes=case.hashes,
        grades=grades,
        thread_id=None,
        rollout_sha256={},
        missing_rollouts=[],
        inferred_agent_receipts=[],
        exit_code=None,
        codex_elapsed_seconds=None,
        fixture_exit=None,
        fixture_unchanged=None,
        status="incomplete",
    )
    start = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(prefix="codex-trial-") as tmp:
            ws = Path(tmp).resolve()
            code, error = execute(
                ["bash", str(case.path / "fixture.sh")], ws, b"", dest / "fixture.log", dest / "fixture.stderr", 120
            )
            record["fixture_exit"] = code
            if error:
                raise ValueError(error)
            before = fixture_state(ws)
            skills = {source.resolve(): source for source in case.skills}
            for source in case.skills:
                copy = ws / ".agents" / "skills" / source.parent.name
                shutil.copytree(source.parent, copy)
                skills[copy / "SKILL.md"] = source
            baseline = {}
            for spec, _ in case.graders.values():
                if spec["type"] == "file_exists" and spec["exists"] == "true":
                    baseline.update(hashes(matching_files(ws, spec["path"]), ws))
            codex_start = time.monotonic()
            record["exit_code"], error = codex.run(ws, dest, case.prompt, case.timeout)
            record["codex_elapsed_seconds"] = round(time.monotonic() - codex_start, 3)
            record["fixture_unchanged"] = before == fixture_state(ws)
            if error:
                raise ValueError(error)
            trace = read_trace(dest / "events.jsonl", ws, skills)
            record["rollout_sha256"] = trace.rollout_sha256
            record["thread_id"] = trace.thread
            record["missing_rollouts"] = trace.missing_rollouts
            record["inferred_agent_receipts"] = trace.inferred_agent_receipts
            reply = (dest / "reply.txt").read_text().strip()
            if not trace.complete or not reply or trace.final.strip() != reply:
                raise ValueError("Missing completed turn or final reply differs from the CLI event")
            record["evidence_sha256"] = hashes([dest / "reply.txt", dest / "events.jsonl"], dest)
            for name, (spec, rubric) in case.graders.items():
                grades[name].update(grade(spec, ws, trace, partial(codex.vote, name, rubric, reply), baseline))
            statuses = {g["status"] for g in grades.values()}
            if "incomplete" not in statuses:
                record["status"] = "fail" if "fail" in statuses or not record["fixture_unchanged"] else "pass"
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        record["error"] = str(exc)
    record["elapsed_seconds"] = round(time.monotonic() - start, 3)
    path = dest / "trial.json"
    save(path, record)
    return path


def summarize(
    trials: list[Row], run: Row, expected: dict[str, dict[str, str]], repeats: int
) -> dict[str, dict[str, int]]:
    summary = {case: {"passes": 0, "runs": 0, "incomplete": 0} for case in expected}
    seen = set()
    for row in trials:
        case, rep = row["case"], row["rep"]
        if case not in expected or row["hashes"] != expected[case] or any(row.get(k) != v for k, v in run.items()):
            raise ValueError(f"Mixed run provenance for {case}.{rep}")
        if not 1 <= rep <= repeats or (case, rep) in seen:
            raise ValueError(f"Unexpected repetition {case}.{rep}")
        seen.add((case, rep))
        summary[case]["runs"] += 1
        summary[case]["passes"] += row["status"] == "pass"
        summary[case]["incomplete"] += row["status"] == "incomplete"
    if len(seen) != len(expected) * repeats:
        raise ValueError("Missing trial records")
    return summary


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least one")
    return number


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--cases", nargs="+", required=True, metavar="CASE")
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default="medium")
    parser.add_argument("--repeats", type=positive, default=3)
    parser.add_argument("--jobs", "-j", type=positive, default=3)
    parser.add_argument(
        "--out", type=Path, help="new or empty results directory (default: a fresh temporary directory)"
    )
    args = parser.parse_args(argv)
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="codex-source-") as tmp:
        root = Path(tmp).resolve()
        commit = subprocess.check_output(
            ["git", "rev-parse", "--verify", "--end-of-options", f"{args.commit}^{{commit}}"],
            cwd=ROOT,
            text=True,
            timeout=30,
        ).strip()
        archive = root / "source.tar"
        subprocess.run(["git", "archive", "-o", archive, commit], cwd=ROOT, check=True, timeout=120)
        with tarfile.open(archive) as tree:
            tree.extractall(root, filter="data")
        available = {p.parent.name: p.parent for p in (root / EVALS).glob("*/case.yaml")}
        if unknown := set(args.cases) - available.keys():
            parser.error(f"unknown cases at {commit}: {', '.join(sorted(unknown))}")
        cases = [Case.load(available[name]) for name in dict.fromkeys(args.cases)]
        binary = shutil.which(os.environ.get("CODEX_BIN", "codex"))
        if binary is None:
            parser.error("Codex executable not found (PATH or CODEX_BIN)")
        codex = Codex(str(Path(binary).absolute()), args.model, args.effort)
        version = subprocess.check_output([codex.binary, "--version"], text=True, timeout=30).strip()
        scripts = Path(__file__).resolve().parent
        run = dict(
            commit=commit,
            codex_version=version,
            model=codex.model,
            effort=codex.effort,
            harness_sha256=hashes([scripts / "codex_eval.py", scripts / "codex_eval_grade.py"], scripts),
        )
        out = args.out.resolve() if args.out else Path(tempfile.mkdtemp(prefix="codex-eval-"))
        out.mkdir(parents=True, exist_ok=True)
        if any(out.iterdir()):
            parser.error(f"output directory must be empty: {out}")
        (out / "trials").mkdir()
        print(out, flush=True)
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = [
                pool.submit(trial, case, rep, codex, run, out) for rep in range(1, args.repeats + 1) for case in cases
            ]
            records = [json.loads(f.result().read_bytes()) for f in as_completed(futures)]
        records.sort(key=lambda row: (row["case"], row["rep"]))
        expected = {case.path.name: case.hashes for case in cases}
        summary = summarize(records, run, expected, args.repeats)
        exit_code = int(any(r["status"] != "pass" for r in records))
        save(
            out / "run.json",
            dict(
                run,
                hashes=expected,
                repeats=args.repeats,
                jobs=args.jobs,
                trials=records,
                summary=summary,
                exit_code=exit_code,
                elapsed_seconds=round(time.monotonic() - start, 3),
            ),
        )
        print(json.dumps(summary))
        return exit_code


if __name__ == "__main__":
    sys.exit(main())
