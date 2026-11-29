"""The gate script: the repository's own check commands, what is missing, timeouts and the failure count (ADR 0017)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from conftest import ROOT, load
from referencing import Registry, Resource

SCRIPT = ROOT / "shared" / "gates.py"
gates = load(SCRIPT)
RECORD_SCHEMA = json.loads((ROOT / "shared" / "record-schema.json").read_text(encoding="utf-8"))
PROFILE_SCHEMA = json.loads((ROOT / "shared" / "profile-schema.json").read_text(encoding="utf-8"))
PAGE_SCHEMA = json.loads((ROOT / "shared" / "page-schema.json").read_text(encoding="utf-8"))
REGISTRY = Registry().with_resources(
    [(s["$id"], Resource.from_contents(s)) for s in (RECORD_SCHEMA, PAGE_SCHEMA, PROFILE_SCHEMA)]
)
EXAMPLE_RUN = ROOT / "tests" / "data" / "runs" / "2026-11-29-1015-architecture-assessment" / "run.json"

# lint passes, typecheck fails with a message, test passes once the file `fixed` exists; each leaves a mark.
MAKEFILE = """\
.PHONY: lint typecheck test slow
lint:
\t@touch ran-lint
\t@echo lint is clean
typecheck:
\t@touch ran-typecheck
\t@echo "error: example.py:3: missing return type"
\t@exit 2
test:
\t@touch ran-test
\t@test -f fixed || (echo "1 failed, 4 passed"; exit 1)
\t@echo "5 passed"
slow:
\t@echo $$$$ > slow.pid; exec sleep 30
"""


def environment(home: Path, config: Path) -> dict[str, str]:
    """No user profile configuration, git without the machine's config, and no make settings from an outer make."""
    drop = ("CLAUDE_PROCESS_DIR", "MAKEFLAGS", "MAKELEVEL", "MFLAGS")
    env = {k: v for k, v in os.environ.items() if k not in drop and not k.startswith("GIT_")}
    return env | {"HOME": str(home), "CLAUDE_PROCESS_DIR": str(config), "GIT_CONFIG_GLOBAL": os.devnull}


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    (tmp_path / "home").mkdir()
    (tmp_path / "config").mkdir()
    return environment(tmp_path / "home", tmp_path / "config")


def make_repo(path: Path, env: dict[str, str], makefile: str | None = MAKEFILE, own: str | None = None) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True, env=env, capture_output=True)
    if makefile is not None:
        (path / "Makefile").write_text(makefile, encoding="utf-8")
    if own is not None:
        (path / ".claude").mkdir()
        (path / ".claude" / "process.toml").write_text(own, encoding="utf-8")
    return path


def run(*args: str | Path, env: dict[str, str], script: Path = SCRIPT) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [sys.executable, str(script), *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
        env=env,
    )
    return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {"stderr": proc.stderr}


def by_name(result: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {g["name"]: g for g in result["gates"]}


def test_the_default_gates_run_in_order_and_one_failure_fails_the_run(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env)
    code, result = run("run", repo, env=env)
    assert code == 1, result
    assert result["status"] == "failed" and result["passed"] == 1 and result["failed"] == 2
    assert result["commands_from"] == {"from": "profile", "name": "default", "chosen_by": "none", "set_by": "default"}
    assert [g["name"] for g in result["gates"]] == ["lint", "typecheck", "test"]
    lint, typecheck, test = (by_name(result)[n] for n in ("lint", "typecheck", "test"))
    assert lint | {"duration_s": 0} == {
        "name": "lint",
        "command": "make lint",
        "result": "pass",
        "passed": True,
        "exit_code": 0,
        "duration_s": 0,
        "timed_out": False,
        "output_tail": ["lint is clean"],
        "summary": lint["summary"],
    }
    assert typecheck["result"] == "fail" and typecheck["exit_code"] == 2 and not typecheck["passed"]
    assert "error: example.py:3: missing return type" in typecheck["output_tail"]
    assert typecheck["summary"].startswith("exit 2 in ") and "missing return type" in typecheck["summary"]
    assert test["result"] == "fail" and "1 failed, 4 passed" in test["output_tail"]
    assert all((repo / f"ran-{name}").exists() for name in ("lint", "typecheck", "test"))
    assert "counter" not in result  # no --run, nothing is counted


def test_all_gates_passing_exits_0(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env, MAKEFILE.replace("@exit 2", "@true"))
    (repo / "fixed").touch()
    code, result = run("run", repo, env=env)
    assert code == 0, result
    assert result["status"] == "passed" and result["failed"] == 0
    assert result["message"] == "all 3 gate(s) passed"


def test_tests_fit_the_work_tests_of_a_step_record(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env)
    _, result = run("run", repo, env=env)
    assert [t["result"] for t in result["tests"]] == ["pass", "fail", "fail"]
    work = {"branch": "run/2026-11-29-1015-architecture-assessment", "files": [], "tests": result["tests"]}
    schema = {"$ref": f"{RECORD_SCHEMA['$id']}#/$defs/work"}
    jsonschema.Draft202012Validator(schema, registry=REGISTRY).validate(work)
    assert [{k: g[k] for k in ("command", "result", "summary")} for g in result["gates"]] == result["tests"]


def test_a_missing_target_stops_with_exit_4_and_runs_nothing(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env, MAKEFILE.replace("typecheck", "types"))
    code, result = run("run", repo, env=env)
    assert code == 4, result
    assert result["status"] == "missing" and result["present"] == ["lint", "test"]
    assert [(m["name"], m["command"]) for m in result["missing"]] == [("typecheck", "make typecheck")]
    assert "No rule to make target" in result["missing"][0]["reason"]
    assert "separate pull request" in result["message"]
    assert not list(repo.glob("ran-*")), "a gate ran although one was missing"


@pytest.mark.parametrize(
    ("makefile", "folder", "said"),
    [
        (".PHONY: lint typecheck test\nlint:\n\t@true\ntest:\n\t@true\n", None, "Nothing to be done for 'typecheck'"),
        ("lint:\n\t@true\ntypecheck:\n\t@true\ntest:\n\t@true\n", "test", "'test' is up to date"),
    ],
    ids=["phony-without-recipe", "hidden-by-a-folder"],
)
def test_a_target_that_runs_nothing_counts_as_missing(
    tmp_path: Path, env: dict[str, str], makefile: str, folder: str | None, said: str
) -> None:
    repo = make_repo(tmp_path / "repo", env, makefile)
    if folder:
        (repo / folder).mkdir()
    code, result = run("check", repo, env=env)
    assert code == 4, result
    assert len(result["missing"]) == 1 and result["missing"][0]["reason"].startswith("runs nothing: ")
    assert said in result["missing"][0]["reason"]


def test_a_repository_without_a_makefile_misses_every_gate(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env, makefile=None)
    code, result = run("check", repo, env=env)
    assert code == 4 and [m["name"] for m in result["missing"]] == ["lint", "typecheck", "test"]
    assert result["present"] == []


def test_check_only_checks(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env)
    code, result = run("check", repo, env=env)
    assert code == 0, result
    assert result["status"] == "ok" and result["present"] == ["lint", "typecheck", "test"] and result["missing"] == []
    assert not list(repo.glob("ran-*")), "check ran a gate"


def test_a_command_that_runs_too_long_is_killed_with_what_it_started(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env, own='[gates]\ncommands = ["make slow"]\n')
    started = time.monotonic()
    code, result = run("run", repo, "--timeout", "1", env=env)
    assert code == 1, result
    assert time.monotonic() - started < 20
    slow = by_name(result)["slow"]
    assert slow["result"] == "error" and slow["timed_out"] and slow["exit_code"] is None and not slow["passed"]
    assert slow["summary"].startswith("timed out after 1 s")
    pid = int((repo / "slow.pid").read_text(encoding="utf-8"))
    deadline = time.monotonic() + 5
    while alive(pid) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert not alive(pid), "the sleep make started outlived the timeout"


def alive(pid: int) -> bool:
    """Whether pid runs; a zombie waiting to be reaped counts as ended."""
    stat = Path(f"/proc/{pid}/stat")
    if stat.exists():
        try:
            return stat.read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0] != "Z"
        except (OSError, IndexError):
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def test_the_profile_s_own_commands_run_without_a_shell(tmp_path: Path, env: dict[str, str]) -> None:
    python = sys.executable
    commands = [f"{python} check.py ok", f"{python} check.py 'two words'", f"{python} check.py ok; true"]
    own = "[gates]\ncommands = [" + ", ".join(json.dumps(c) for c in commands) + "]\n"
    repo = make_repo(tmp_path / "repo", env, makefile=None, own=own)
    (repo / "check.py").write_text(
        "import sys\nprint(sys.argv[1:])\nsys.exit(0 if sys.argv[1:] in (['ok'], ['two words']) else 3)\n",
        encoding="utf-8",
    )
    code, result = run("run", repo, env=env)
    assert code == 1, result
    assert result["commands_from"]["set_by"] == "repository"
    first, second, third = result["gates"]
    assert first["passed"] and first["output_tail"] == ["['ok']"]
    assert second["passed"] and second["output_tail"] == ["['two words']"]
    # `;` is part of a word, not a shell operator: check.py receives `ok;` and `true` as arguments.
    assert not third["passed"] and third["exit_code"] == 3 and third["output_tail"] == ["['ok;', 'true']"]


def test_a_program_that_is_not_installed_is_missing(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env, own='[gates]\ncommands = ["make lint", "no-such-linter-example --all"]\n')
    code, result = run("run", repo, env=env)
    assert code == 4
    assert result["missing"] == [
        {
            "name": "no-such-linter-example",
            "command": "no-such-linter-example --all",
            "reason": result["missing"][0]["reason"],
        }
    ]
    assert "not on PATH" in result["missing"][0]["reason"]
    assert not (repo / "ran-lint").exists()


def test_profile_json_takes_the_commands_of_a_saved_profile_or_run_json(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env)
    saved = tmp_path / "profile.json"
    saved.write_text(json.dumps({"status": "ok", "profile": {"gates": {"commands": ["make lint"]}}}), encoding="utf-8")
    code, result = run("run", repo, "--profile-json", saved, env=env)
    assert code == 0, result
    assert result["commands_from"] == {"from": "profile-json", "file": str(saved)}
    assert [g["command"] for g in result["gates"]] == ["make lint"]
    code, result = run("check", repo, "--profile-json", EXAMPLE_RUN, env=env)
    assert code == 0 and result["present"] == ["lint", "typecheck", "test"]
    bare = tmp_path / "bare.json"
    bare.write_text(json.dumps({"gates": {"commands": []}}), encoding="utf-8")
    code, result = run("check", repo, "--profile-json", bare, env=env)
    assert code == 3 and result["status"] == "profile-error"


def test_an_invalid_profile_stops_with_exit_3(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env, own='[gates]\ncommand = ["make lint"]\n')
    code, result = run("run", repo, env=env)
    assert code == 3, result
    assert result["status"] == "profile-error" and result["profile_error"]["status"] == "invalid"
    assert "unknown key" in result["profile_error"]["errors"][0]["message"]
    assert not list(repo.glob("ran-*"))


def test_without_profile_py_beside_it_the_built_in_gates_apply(tmp_path: Path, env: dict[str, str]) -> None:
    alone = tmp_path / "alone"
    alone.mkdir()
    shutil.copy(SCRIPT, alone / "gates.py")
    repo = make_repo(tmp_path / "repo", env, own='[gates]\ncommands = ["make test"]\n')
    code, result = run("check", repo, env=env, script=alone / "gates.py")
    assert code == 0, result
    assert result["commands_from"]["from"] == "built-in" and result["present"] == ["lint", "typecheck", "test"]


def test_in_a_skill_it_takes_the_profile_from_the_copies_beside_it(tmp_path: Path, env: dict[str, str]) -> None:
    sync = load(ROOT / "tools" / "sync_shared.py")
    skill = tmp_path / "skill"
    for source, target in sync.SHARED["scripts/gates.py"].items():
        (skill / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / source, skill / target)
    assert sorted(p.relative_to(skill).as_posix() for p in skill.rglob("*.*")) == [
        "references/profile-default.toml",
        "references/profile-schema.json",
        "scripts/gates.py",
        "scripts/profile.py",
    ]
    repo = make_repo(tmp_path / "repo", env, own='[gates]\ncommands = ["make test"]\n')
    code, result = run("check", repo, env=env, script=skill / "scripts" / "gates.py")
    assert code == 0, result
    assert result["commands_from"]["set_by"] == "repository" and result["present"] == ["test"]


def test_only_runs_the_named_gates_in_the_profile_s_order(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env)
    code, result = run("run", repo, "--only", "test,lint", env=env)
    assert code == 1
    assert [g["name"] for g in result["gates"]] == ["lint", "test"]
    assert not (repo / "ran-typecheck").exists()
    code, result = run("run", repo, "--only", "lint", env=env)
    assert code == 0 and [g["name"] for g in result["gates"]] == ["lint"]


def test_only_with_an_unknown_name_is_a_usage_error(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env)
    code, result = run("run", repo, "--only", "lint,format", env=env)
    assert code == 2
    assert "format" in result["stderr"] and "lint, typecheck, test" in result["stderr"]


def run_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "pages" / "repo" / "runs" / "2026-11-29-1015-architecture-assessment"
    folder.mkdir(parents=True)
    shutil.copy(EXAMPLE_RUN, folder / "run.json")
    return folder


def test_the_run_folder_counts_consecutive_failures_and_blocks_at_three(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env)
    folder = run_folder(tmp_path)
    statuses, counts = [], []
    for _ in range(3):
        code, result = run("run", repo, "--only", "lint,test", "--run", folder, env=env)
        assert code == 1, result
        statuses.append(result["status"])
        counts.append({g["name"]: g["consecutive_failures"] for g in result["gates"]})
    assert statuses == ["failed", "failed", "blocked"]
    assert counts == [{"lint": 0, "test": 1}, {"lint": 0, "test": 2}, {"lint": 0, "test": 3}]
    assert result["counter"] == {"file": str(folder / "gates.json"), "limit": 3, "limit_reached": ["test"]}
    assert "back to the planner" in result["message"]
    stored = json.loads((folder / "gates.json").read_text(encoding="utf-8"))
    assert stored["gates"]["make test"] == {"name": "test", "failures": 3, "runs": 3, "last": "fail"}
    assert stored["gates"]["make lint"] == {"name": "lint", "failures": 0, "runs": 3, "last": "pass"}
    assert sorted(p.name for p in folder.iterdir()) == ["gates.json", "run.json"]

    (repo / "fixed").touch()
    code, result = run("run", repo, "--only", "test", "--run", folder, env=env)
    assert code == 0 and result["status"] == "passed"
    assert by_name(result)["test"]["consecutive_failures"] == 0 and result["counter"]["limit_reached"] == []
    stored = json.loads((folder / "gates.json").read_text(encoding="utf-8"))
    assert stored["gates"]["make test"] == {"name": "test", "failures": 0, "runs": 4, "last": "pass"}


def test_a_missing_target_is_not_counted_as_a_failure(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env, MAKEFILE.replace("typecheck", "types"))
    folder = run_folder(tmp_path)
    code, _ = run("run", repo, "--run", folder, env=env)
    assert code == 4 and not (folder / "gates.json").exists()


def test_a_run_folder_inside_the_repository_is_refused(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env)
    (repo / "runs").mkdir()
    code, result = run("run", repo, "--run", repo / "runs", env=env)
    assert code == 2 and "outside" in result["stderr"]
    assert not list(repo.glob("ran-*")) and not (repo / "runs" / "gates.json").exists()


def test_a_damaged_gate_count_is_refused_rather_than_reset(tmp_path: Path, env: dict[str, str]) -> None:
    repo = make_repo(tmp_path / "repo", env)
    folder = run_folder(tmp_path)
    (folder / "gates.json").write_text('{"gates": {"make test": {"failures": "two"}}}', encoding="utf-8")
    code, result = run("run", repo, "--only", "lint", "--run", folder, env=env)
    assert code == 2 and "not a gate count" in result["stderr"]


@pytest.mark.parametrize(
    ("command", "name"),
    [
        ("make lint", "lint"),
        ("make -C backend test", "test"),
        ("make -j 4 typecheck", "typecheck"),
        ("make lint typecheck test", "lint+typecheck+test"),
        ("make VERBOSE=1 test", "test"),
        ("make", "make"),
        ("npm run lint", "lint"),
        ("uv run pytest -q tests/", "pytest"),
        ("ruff check .", "check"),
        ("./scripts/check", "check"),
    ],
)
def test_gate_names(command: str, name: str) -> None:
    assert [g.name for g in gates.gates_from([command])] == [name]


def test_a_name_taken_twice_is_numbered() -> None:
    assert [g.name for g in gates.gates_from(["make test", "npm test", "cargo test"])] == ["test", "test-2", "test-3"]


def test_a_command_shlex_cannot_split_is_a_profile_problem() -> None:
    with pytest.raises(gates.ProfileProblem, match="cannot split"):
        gates.gates_from(['make "lint'])
