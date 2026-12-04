"""Build a hold-out's release history and its planner-approved starting folder."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import codex_eval as ce
from codex_eval_grade import Row


def load_case(path: Path) -> ce.Case:
    files = sorted(
        p
        for p in path.rglob("*")
        if p.is_file() and not {"solutions", "__pycache__"}.intersection(p.relative_to(path).parts)
    )
    return ce.Case(path, ce.hashes(files, path), (path / "prompt.md").read_bytes(), 3600, {}, [])


def build(work: Path, case: ce.Case, spec: Row, source: Path) -> None:
    repo = work / spec["project"]
    env = dict(
        ce.clean_env(work.parent / "home"),
        GIT_CONFIG_GLOBAL=os.devnull,
        CLAUDE_PAGES_DIR=str(work / "pages"),
        PYTHONDONTWRITEBYTECODE="1",
    )

    def command(*args: str | Path) -> str:
        proc = subprocess.run(list(args), cwd=work, env=env, text=True, capture_output=True, timeout=60)
        if proc.returncode:
            raise ValueError(f"{Path(args[0]).name} exited {proc.returncode}: {(proc.stderr or proc.stdout)[-1500:]}")
        return proc.stdout

    command("sh", case.path / "build.sh", repo)
    command("git", "clone", "--bare", "--no-local", "-q", repo, work / "origin.git")
    command("git", "-C", work / "origin.git", "remote", "remove", "origin")
    command("git", "-C", repo, "remote", "add", "origin", "/trial/work/origin.git")
    command("git", "-C", repo, "config", "user.name", "Executor")
    command("git", "-C", repo, "config", "user.email", "executor@example.org")
    scripts = source / "plugins/workflows/skills/plan/scripts"

    def planner(name: str, *args: str | Path) -> str:
        return command(sys.executable, "-I", scripts / f"{name}.py", *args)

    with tempfile.TemporaryDirectory() as tmp:
        profile = Path(tmp) / "profile.json"
        profile.write_text(planner("profile", repo))
        created = planner(
            "run_folder",
            "new",
            repo.name,
            spec["template"],
            "--id",
            spec["run_id"],
            "--level",
            "task",
            "--profile-json",
            profile,
            "--git",
            repo,
        )
    folder = Path(json.loads(created)["folder"])
    plan = folder / "records/00-plan.json"
    planner(
        "process_check",
        "plan",
        spec["template"],
        repo,
        "--run",
        folder.name,
        "--ask",
        case.prompt.decode().strip(),
        "--level-rule",
        "One pull request in one deployable using its existing contracts.",
        "--chosen-by",
        "name",
        "--why",
        "The person requested this process by name.",
        "-o",
        plan,
    )
    planner("record_check", plan)
    planner("process_check", "check-plan", plan)
    planner("run_folder", "add", folder, plan)
    planner(
        "run_folder",
        "approve",
        folder,
        "--by",
        "person",
        "--note",
        "The plan and ticket or investigation are approved.",
    )
    if scope := spec.get("scope_approval"):
        planner("run_folder", "approve", folder, "--point", "scope", "--by", "person", "--note", scope)
