#!/usr/bin/env python3
"""Run a repository's own gate commands (make lint, make typecheck, make test) and say which passed.

Usage: python3 gates.py run REPO [--profile NAME | --profile-json FILE] [--only NAME,...] [--timeout SECONDS]
                                 [--run FOLDER]
       python3 gates.py check REPO [--profile NAME | --profile-json FILE] [--only NAME,...]

Single source: shared/gates.py; never edit a copy under a skill (tools/sync_shared.py). A skill takes it, with
profile.py and its default and schema, by naming `scripts/gates.py` in its SKILL.md.

A gate is a check a script runs, not a judgement (ADR 0017). The commands are the repository profile's
`gates.commands` (ADR 0018): the profile.py beside this script merges the profile of REPO (--profile NAME picks a named
profile), or --profile-json reads one saved before (profile.py's output, a run.json, or a bare merged profile). When
profile.py or its files are not beside this script, the built-in default applies: make lint, make typecheck, make test.

Each gate has a short name for --only: the targets of a make command (joined by `+` when there are several),
otherwise the last word of the command that is not an option, a VAR=value or a path.

`check` asks whether every gate can run: a make command is tried with `make -n` and the same arguments in REPO, and a
target make has no rule for, or one that would run nothing (no recipe, or a file or folder of its name that hides it),
is missing; any other command needs its program on PATH or as an executable file in REPO. `run` does that first, then
runs each command in REPO, split with shlex and never through a shell, with stdin closed and a timeout per command
(default 900 s; on a timeout the command and everything it started are killed). It prints each gate with its command,
exit code, duration, the last 40 lines of its output and whether it passed; `tests` is the same list in the shape of a
step record's `work.tests` (command, result pass|fail|error, summary).

With --run FOLDER, a run folder outside REPO (ADR 0019), the count of each gate's consecutive failures is kept in
FOLDER/gates.json: a pass sets it back to 0, a fail, a timeout or a command that cannot start adds 1. A gate that has
failed three times in a row has reached the limit: the status is `blocked`, the step writes `blocked`, and the process
goes back to the planner (ADRs 0015, 0017).

Exit 0 when every gate passed (`check`: when every gate can run); 1 when one failed, timed out or could not start; 2 on
a usage error or an unreadable gates.json; 3 when the profile gives no usable gate commands (profile.py's own JSON is
in `profile_error`); 4 when a gate cannot run (a missing make target, no Makefile, a program not found), with the list
of what is missing: nothing runs then. JSON on stdout; standard library only. The script changes nothing itself: it
writes only gates.json in the run folder, and what the repository's commands do is theirs.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import importlib.util
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

DEFAULT_COMMANDS = ("make lint", "make typecheck", "make test")
DEFAULT_TIMEOUT = 900.0
CHECK_TIMEOUT = 60.0
KILL_GRACE = 5.0
TAIL_LINES = 40
LINE_CHARS = 400
FAILURE_LIMIT = 3
COUNTER_FILE = "gates.json"
MAKE_PROGRAMS = {"make", "gmake"}
# make options whose value is the next word, so it is not taken for a target.
MAKE_VALUE_OPTIONS = {
    "-C", "-f", "-I", "-o", "-W", "--directory", "--file", "--makefile", "--include-dir",
    "--old-file", "--assume-old", "--new-file", "--assume-new", "--what-if",
}  # fmt: skip
MAKE_NUMBER_OPTIONS = {"-j", "-l"}
MAKE_NOTE = re.compile(r"^g?make(\[\d+\])?: ")
RUNS_NOTHING = re.compile(r"Nothing to be done for|is up to date\.")
EXIT_FAILED, EXIT_USAGE, EXIT_PROFILE, EXIT_MISSING = 1, 2, 3, 4


class UsageError(Exception):
    """A wrong option, or a file the script cannot read: exit 2 with the message on stderr."""


class ProfileProblem(Exception):
    """The profile gives no usable gate commands: exit 3 with what profile.py or the file said."""

    def __init__(self, message: str, detail: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.detail = detail


@dataclass(frozen=True)
class Gate:
    name: str
    command: str
    argv: tuple[str, ...]


@dataclass(frozen=True)
class Finished:
    """How one command ended: its exit code (None when it timed out or did not start) and its combined output."""

    code: int | None
    output: str
    seconds: float
    timed_out: bool
    error: str | None


# ---------------------------------------------------------------------------- where the commands come from


def profile_module() -> ModuleType | None:
    """The profile.py beside this script (shared/, or scripts/ in a skill), or None when it is not there."""
    path = Path(__file__).resolve().parent / "profile.py"
    spec = importlib.util.spec_from_file_location("gates_profile", path) if path.is_file() else None
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def commands_in(data: Any, source: str) -> list[str]:
    """gates.commands from profile.py's output, a run.json (profile.settings) or a bare merged profile."""
    profile = data
    if isinstance(profile, dict) and isinstance(profile.get("profile"), dict):
        profile = profile["profile"]
        if isinstance(profile.get("settings"), dict):
            profile = profile["settings"]
    gates = profile.get("gates") if isinstance(profile, dict) else None
    commands = gates.get("commands") if isinstance(gates, dict) else None
    if not isinstance(commands, list) or not commands:
        raise ProfileProblem(f"{source} holds no gates.commands")
    if not all(isinstance(c, str) and c.strip() for c in commands):
        raise ProfileProblem(f"{source}: every gate command must be a non-empty string")
    return [str(c) for c in commands]


def gate_commands(
    repo: Path, *, profile_json: Path | None, profile_name: str | None
) -> tuple[list[str], dict[str, Any]]:
    """The gate commands for REPO and where they came from."""
    if profile_json is not None:
        try:
            data = json.loads(profile_json.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UsageError(f"cannot read {profile_json}: {exc}") from exc
        return commands_in(data, str(profile_json)), {"from": "profile-json", "file": str(profile_json)}
    module = profile_module()
    if module is None:
        fallback = {"from": "built-in", "reason": "profile.py is not beside gates.py"}
        return list(DEFAULT_COMMANDS), fallback
    try:
        resolved: dict[str, Any] = module.resolve(repo, profile_name)
    except module.ProfileError as exc:
        detail = {"status": "invalid", "errors": exc.errors}
        raise ProfileProblem("the repository profile is not valid", detail) from exc
    except module.UnknownRemote as exc:
        raise ProfileProblem("no profile matches the repository's remote", exc.as_json()) from exc
    except FileNotFoundError as exc:
        return list(DEFAULT_COMMANDS), {"from": "built-in", "reason": str(exc)}
    source = {
        "from": "profile",
        "name": resolved["name"],
        "chosen_by": resolved["chosen_by"],
        "set_by": resolved["sources"].get("gates.commands", "default"),
    }
    return commands_in(resolved, "the merged profile"), source


# ---------------------------------------------------------------------------- the gates and their names


def is_make(argv: Sequence[str]) -> bool:
    return Path(argv[0]).name in MAKE_PROGRAMS


def make_targets(argv: Sequence[str]) -> list[str]:
    """The targets of a make command: the words that are no option, no option's value and no VAR=value."""
    targets: list[str] = []
    skip_next, number_may_follow = False, False
    for word in argv[1:]:
        if skip_next:
            skip_next = False
            continue
        if number_may_follow and word.isdigit():
            number_may_follow = False
            continue
        number_may_follow = word in MAKE_NUMBER_OPTIONS
        if word in MAKE_VALUE_OPTIONS:
            skip_next = True
        elif not word.startswith("-") and "=" not in word:
            targets.append(word)
    return targets


def gate_name(argv: Sequence[str]) -> str:
    if is_make(argv):
        return "+".join(make_targets(argv)) or Path(argv[0]).name
    words = [w for w in argv[1:] if not w.startswith("-") and "=" not in w and "/" not in w and w not in {".", ".."}]
    return words[-1] if words else Path(argv[0]).name


def gates_from(commands: Sequence[str]) -> list[Gate]:
    """One gate per command, in the profile's order; a name taken twice gets -2, -3."""
    gates: list[Gate] = []
    seen: dict[str, int] = {}
    for command in commands:
        try:
            argv = tuple(shlex.split(command))
        except ValueError as exc:
            raise ProfileProblem(f"cannot split the gate command {command!r}: {exc}") from exc
        if not argv:
            raise ProfileProblem(f"the gate command {command!r} is empty")
        base = gate_name(argv)
        seen[base] = seen.get(base, 0) + 1
        gates.append(Gate(base if seen[base] == 1 else f"{base}-{seen[base]}", command, argv))
    return gates


def select(gates: list[Gate], only: str | None) -> list[Gate]:
    """The gates --only names, in the profile's order; every gate without --only."""
    if only is None:
        return gates
    wanted = [n.strip() for n in only.split(",") if n.strip()]
    known = [g.name for g in gates]
    unknown = [n for n in wanted if n not in known]
    if not wanted or unknown:
        named = ", ".join(unknown) if unknown else "nothing"
        raise UsageError(f"--only names {named}; the gates are {', '.join(known)}")
    return [g for g in gates if g.name in wanted]


# ---------------------------------------------------------------------------- running a command


def stop(proc: subprocess.Popen[str]) -> None:
    """Kill the command and everything it started: it runs in a process group of its own."""
    if sys.platform == "win32":
        proc.kill()
        return
    with contextlib.suppress(ProcessLookupError):  # it ended on its own meanwhile
        os.killpg(proc.pid, signal.SIGKILL)


def execute(argv: Sequence[str], repo: Path, *, timeout: float, env: dict[str, str] | None = None) -> Finished:
    """Run argv in repo without a shell, stdin closed, stdout and stderr together, killed after timeout seconds."""
    start = time.monotonic()
    try:
        proc = subprocess.Popen(
            list(argv),
            cwd=repo,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=True,
        )
    except OSError as exc:
        return Finished(None, "", 0.0, timed_out=False, error=f"cannot start {argv[0]}: {exc.strerror or exc}")
    with proc:
        timed_out = False
        try:
            output, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            stop(proc)
            try:
                output, _ = proc.communicate(timeout=KILL_GRACE)
            except subprocess.TimeoutExpired:  # a process that left the group still holds the pipe
                output = ""
        except BaseException:
            stop(proc)
            raise
    seconds = round(time.monotonic() - start, 2)
    return Finished(None if timed_out else proc.returncode, output or "", seconds, timed_out=timed_out, error=None)


def lines_of(text: str) -> tuple[list[str], list[str]]:
    """The non-empty lines of an output: the command's own, and make's notes (`make: *** ...`, `make[1]: ...`)."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return [x for x in lines if not MAKE_NOTE.match(x)], [x for x in lines if MAKE_NOTE.match(x)]


def last_line(text: str) -> str:
    """The line a summary quotes: the command's own last line, make's note only when the command printed nothing."""
    own, notes = lines_of(text)
    pick = own or notes
    return pick[-1][:LINE_CHARS] if pick else ""


def tail(text: str) -> list[str]:
    return [line if len(line) <= LINE_CHARS else line[:LINE_CHARS] + "..." for line in text.splitlines()[-TAIL_LINES:]]


# ---------------------------------------------------------------------------- the two commands


def missing_reason(gate: Gate, repo: Path) -> str | None:
    """None when the gate can run in repo, else what is missing."""
    program = gate.argv[0]
    if is_make(gate.argv):
        english = {**os.environ, "LC_ALL": "C"}  # make's notes are read below, so not in a translation
        done = execute([program, "-n", *gate.argv[1:]], repo, timeout=CHECK_TIMEOUT, env=english)
        if done.error:
            return done.error
        if done.timed_out:
            return f"`{program} -n` did not finish in {CHECK_TIMEOUT:g} s"
        notes = lines_of(done.output)[1]
        if done.code != 0:
            return notes[-1][:LINE_CHARS] if notes else f"`{program} -n` exited {done.code}"
        idle = [n for n in notes if RUNS_NOTHING.search(n)]
        if idle:  # a goal with no recipe, or a file or folder of the goal's name that hides it: the gate would pass
            return f"runs nothing: {idle[-1][:LINE_CHARS]} (give the target a recipe, or declare it .PHONY)"
        return None
    if "/" in program or os.sep in program:
        path = repo / program
        return None if path.is_file() and os.access(path, os.X_OK) else f"{program} is not an executable file"
    return None if shutil.which(program) else f"{program} is not on PATH"


def presence(gates: list[Gate], repo: Path) -> list[dict[str, str]]:
    """What is missing, one entry per gate that cannot run."""
    missing: list[dict[str, str]] = []
    for gate in gates:
        reason = missing_reason(gate, repo)
        if reason is not None:
            missing.append({"name": gate.name, "command": gate.command, "reason": reason})
    return missing


def missing_result(
    repo: Path, source: dict[str, Any], gates: list[Gate], missing: list[dict[str, str]]
) -> dict[str, Any]:
    absent = {m["name"] for m in missing}
    return {
        "status": "missing",
        "repo": str(repo),
        "commands_from": source,
        "missing": missing,
        "present": [g.name for g in gates if g.name not in absent],
        "message": f"the repository cannot run {len(missing)} of its {len(gates)} gate(s), so the process stops: add "
        "what is missing in a separate pull request, then run the gates again (ADR 0017)",
    }


def run_gate(gate: Gate, repo: Path, *, timeout: float) -> dict[str, Any]:
    done = execute(gate.argv, repo, timeout=timeout)
    if done.error:
        result, summary = "error", f"could not start: {done.error}"
    elif done.timed_out:
        result, summary = "error", f"timed out after {timeout:g} s"
    elif done.code == 0:
        result, summary = "pass", f"exit 0 in {done.seconds:g} s"
    else:
        result, summary = "fail", f"exit {done.code} in {done.seconds:g} s"
    line = last_line(done.output)
    if result != "pass" and line:
        summary += f": {line}"
    return {
        "name": gate.name,
        "command": gate.command,
        "result": result,
        "passed": result == "pass",
        "exit_code": done.code,
        "duration_s": done.seconds,
        "timed_out": done.timed_out,
        "output_tail": tail(done.output) if done.output else ([done.error] if done.error else []),
        "summary": summary,
    }


# ---------------------------------------------------------------------------- the failure count in the run folder


def read_counter(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"limit": FAILURE_LIMIT, "gates": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"cannot read {path}: {exc}") from exc
    entries = data.get("gates") if isinstance(data, dict) else None
    if not isinstance(entries, dict) or not all(
        isinstance(e, dict) and isinstance(e.get("failures"), int) and isinstance(e.get("runs"), int)
        for e in entries.values()
    ):
        raise UsageError(f"{path} is not a gate count: expected gates.<command>.failures and .runs")
    return {"limit": FAILURE_LIMIT, "gates": entries}


def count(folder: Path, results: list[dict[str, Any]]) -> dict[str, Any]:
    """Add this round to FOLDER/gates.json and return what the output reports about it."""
    path = folder / COUNTER_FILE
    data = read_counter(path)
    entries: dict[str, Any] = data["gates"]
    for gate in results:
        entry = entries.get(gate["command"], {"failures": 0, "runs": 0})
        failures = 0 if gate["passed"] else entry["failures"] + 1
        runs = entry["runs"] + 1
        entries[gate["command"]] = {"name": gate["name"], "failures": failures, "runs": runs, "last": gate["result"]}
        gate["consecutive_failures"] = failures
    data["limit"] = FAILURE_LIMIT
    data["updated"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")  # local time, as run.json
    temporary = path.with_name(f".{COUNTER_FILE}.tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    reached = [g["name"] for g in results if g["consecutive_failures"] >= FAILURE_LIMIT]
    return {"file": str(path), "limit": FAILURE_LIMIT, "limit_reached": reached}


def run_folder(value: Path, repo: Path) -> Path:
    folder = value.resolve()
    if not folder.is_dir():
        raise UsageError(f"--run {value} is not a folder")
    if folder.is_relative_to(repo):
        raise UsageError(f"--run {value} is inside the repository; a run folder lives outside it (ADR 0012)")
    return folder


# ---------------------------------------------------------------------------- the command line


def run_command(
    args: argparse.Namespace, repo: Path, source: dict[str, Any], gates: list[Gate]
) -> tuple[dict[str, Any], int]:
    folder = run_folder(args.run, repo) if args.run is not None else None
    missing = presence(gates, repo)
    if missing:
        return missing_result(repo, source, gates, missing), EXIT_MISSING
    results = [run_gate(g, repo, timeout=args.timeout) for g in gates]
    failed = [g["name"] for g in results if not g["passed"]]
    output: dict[str, Any] = {"status": "failed" if failed else "passed", "repo": str(repo), "commands_from": source}
    output |= {"gates": results, "tests": [{k: g[k] for k in ("command", "result", "summary")} for g in results]}
    output |= {"passed": len(results) - len(failed), "failed": len(failed)}
    message = f"failed: {', '.join(failed)}" if failed else f"all {len(results)} gate(s) passed"
    if folder is not None:
        counter = count(folder, results)
        output["counter"] = counter
        if counter["limit_reached"]:
            output["status"] = "blocked"
            message += (
                f"; {', '.join(counter['limit_reached'])} failed {FAILURE_LIMIT} times in a row: the step writes "
                "blocked and the process goes back to the planner (ADRs 0015, 0017)"
            )
    output["message"] = message
    return output, EXIT_FAILED if failed else 0


def check_command(repo: Path, source: dict[str, Any], gates: list[Gate]) -> tuple[dict[str, Any], int]:
    missing = presence(gates, repo)
    if missing:
        return missing_result(repo, source, gates, missing), EXIT_MISSING
    result = {"status": "ok", "repo": str(repo), "commands_from": source, "missing": []}
    result |= {"present": [g.name for g in gates], "message": f"every one of the {len(gates)} gate(s) can run"}
    return result, 0


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("repo", type=Path, help="the repository whose gates run")
    which = common.add_mutually_exclusive_group()
    which.add_argument("--profile", metavar="NAME", help="the named profile to merge instead of the remote's")
    which.add_argument("--profile-json", type=Path, metavar="FILE", help="a merged profile saved before, or run.json")
    common.add_argument("--only", metavar="NAMES", help="comma-separated gate names, e.g. lint,test")
    top = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = top.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", parents=[common], help="check that every gate can run, then run them")
    run.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, metavar="SECONDS", help="per command")
    run.add_argument("--run", type=Path, metavar="FOLDER", help="the run folder that keeps the failure count")
    commands.add_parser("check", parents=[common], help="only check that every gate can run")
    return top


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        repo = args.repo.resolve()
        if not repo.is_dir():
            raise UsageError(f"{args.repo} is not a folder")
        if args.command == "run" and not args.timeout > 0:
            raise UsageError("--timeout must be more than 0 seconds")
        commands, source = gate_commands(repo, profile_json=args.profile_json, profile_name=args.profile)
        gates = select(gates_from(commands), args.only)
        if args.command == "run":
            result, code = run_command(args, repo, source, gates)
        else:
            result, code = check_command(repo, source, gates)
    except UsageError as exc:
        print(f"gates: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except ProfileProblem as exc:
        result, code = {"status": "profile-error", "message": str(exc), "profile_error": exc.detail}, EXIT_PROFILE
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
