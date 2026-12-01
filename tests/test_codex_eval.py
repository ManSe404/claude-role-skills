"""Offline CLI and grading checks. The executable below only emits synthetic receipts."""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import codex_eval as runner
import codex_eval_grade as grader

STUB = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path

args = sys.argv[1:]
if args == ["--version"]:
    print("codex-stub 1")
    sys.exit(0)
judging = "--output-schema" in args
sandbox = "read-only" if judging else "workspace-write"
assert args[:10] == ["--ask-for-approval", "never", "exec", "--ignore-user-config", "--sandbox", sandbox,
                     "--skip-git-repo-check", "--color", "never", "--json"]
assert args[args.index("--model") + 1] == "test-model"
assert args[args.index("-c") + 1] == 'model_reasoning_effort="' + os.environ["TEST_EFFORT"] + '"'
assert Path(args[args.index("-C") + 1]) == Path.cwd()
assert args[-1] == "-"
data = sys.stdin.buffer.read()
dest = Path(args[args.index("-o") + 1])
def event(kind, **fields):
    print(json.dumps({"type": kind, **fields}))
def item(kind, **fields):
    event("item.completed", item={"type": kind, **fields})

event("thread.started", thread_id=Path.cwd().name)
if judging:
    assert "--ephemeral" in args
    req, = json.loads(data.split(b"\\n", 1)[1])
    assert req == {"id": req["id"], "rubric": "Grade " + req["id"], "reply": "final answer"}
    reply = json.dumps({"votes": [{"id": req["id"], "passed": True, "reason": "matches"}]})
else:
    assert Path("seed").read_text() == "ready"
    if "STUB_EXIT" in os.environ:
        sys.exit(int(os.environ["STUB_EXIT"]))
    skill = Path(".agents/skills/plan/SKILL.md")
    Path("made.json").write_text("{}")
    Path("changed.json").write_text('{"new": true}')
    Path("invalid.json").write_text("{")
    Path("nonfinite.json").write_text("NaN")
    dest.with_suffix(".stdin").write_bytes(data)
    item("command_execution", id="read", command="cat " + str(skill), exit_code=0, aggregated_output=skill.read_text())
    item("command_execution", id="echo", command="echo 'git push'", aggregated_output="git push")
    item("collab_tool_call", id="child", tool="spawn_agent", status="completed",
         receiver_thread_ids=["c"], prompt="plan")
    reply = "final answer"
dest.write_text(reply)
item("agent_message", text=reply)
event("turn.completed")
"""


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, dict[str, str]]:
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    root = tmp_path / "repo"
    case = root / runner.EVALS / "sample"
    files = {
        "case.yaml": "plugins:\n  - ../..\n",
        "fixture.sh": "printf ready > seed\nprintf '{}' > unchanged.json\nprintf '{}' > changed.json\n",
        "prompt.md": "---\r\ntimeout_seconds: 15\r\n---\r\n\r\nPlan café.  \r\n",
        "graders/file.md": "---\ntype: file_exists\npath: '*.json'\nexists: true\n---\n",
        "graders/skill.md": """---\ntype: tool_used\ntool: Skill\ninput_match: '"skill": "plan"'\n---\n""",
        "graders/spawn.md": "---\ntype: tool_used\ntool: Agent\ninput_match: plan\n---\n",
        "graders/push.md": "---\ntype: tool_used\ntool: Bash\ninput_match: git push\nmin: 0\nmax: 0\n---\n",
        "graders/first.md": "---\ntype: llm\n---\nGrade first\n",
        "graders/second.md": "---\ntype: llm\n---\nGrade second\n",
    }
    for name, content in files.items():
        path = case / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode())
    skill = root / "plugins/workflows/skills/plan/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: plan\n---\nOne long source line from this particular skill for the read receipt.\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org"]
    subprocess.run([*git, "-c", "commit.gpgsign=false", "commit", "-qm", "seed"], cwd=root, check=True)
    binary = tmp_path / "stub"
    binary.write_text(STUB)
    binary.chmod(0o755)
    monkeypatch.setattr(runner, "ROOT", root)
    monkeypatch.setenv("CODEX_BIN", str(binary))
    monkeypatch.setenv("TEST_EFFORT", "medium")
    monkeypatch.delenv("STUB_EXIT", raising=False)
    return case, files


def test_cli_grades_committed_bytes_in_fresh_workspaces(repo: tuple[Path, dict[str, str]], tmp_path: Path) -> None:
    case, files = repo
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=case, text=True).strip()
    for path in ["prompt.md", "fixture.sh", "graders/first.md"]:
        (case / path).write_text("Uncommitted replacement")
    out = tmp_path / "results"
    args = ["--cases", "sample", "--model", "test-model", "--commit", commit, "--out", str(out)]
    assert runner.main(args) == 0
    run = json.loads((out / "run.json").read_bytes())
    assert run["commit"] == commit and run["codex_version"] == "codex-stub 1"
    assert (run["effort"], run["jobs"], run["repeats"]) == ("medium", 3, 3)
    assert run["summary"] == {"sample": {"passes": 3, "runs": 3, "incomplete": 0}}
    assert run["hashes"]["sample"] == {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()}
    for rep, trial in enumerate(run["trials"], 1):
        folder = out / "trials" / f"sample.{rep}"
        assert trial == json.loads((folder / "trial.json").read_bytes())
        assert trial["hashes"] == run["hashes"]["sample"] and trial["fixture_unchanged"]
        assert trial["rep"] == rep and trial["fixture_exit"] == trial["exit_code"] == 0
        assert (folder / "reply.stdin").read_bytes() == files["prompt.md"].encode()
        assert trial["grades"]["skill"]["event_ids"] == ["read"]
        assert trial["grades"]["spawn"]["event_ids"] == ["child"]
        assert trial["grades"]["push"]["event_ids"] == []
        assert trial["grades"]["file"]["matches"] == ["changed.json", "made.json"]
        for name in ("first", "second"):
            assert len({v["thread"] for v in trial["grades"][name]["votes"]}) == 3
    with pytest.raises(SystemExit):
        runner.main(args)  # never overwrite a previous run


def test_failed_trial_counts_once(
    repo: tuple[Path, dict[str, str]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    case, _ = repo
    monkeypatch.setenv("TEST_EFFORT", "high")
    monkeypatch.setenv("STUB_EXIT", "17")
    out = tmp_path / "results"
    args = ["--cases", case.name, "--model", "test-model", "--effort", "high"]
    assert runner.main([*args, "--repeats", "1", "-j", "1", "--out", str(out)]) == 1
    run = json.loads((out / "run.json").read_bytes())
    assert run["trials"][0]["exit_code"] == 17
    assert run["summary"][case.name] == {"passes": 0, "runs": 1, "incomplete": 1}


@pytest.mark.parametrize("extra", [[], ["--model", "m", "--repeats", "0"], ["--model", "m", "-j", "-1"]])
def test_invalid_cli_rejected_before_codex(extra: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODEX_BIN", "missing-test-executable")
    with pytest.raises(SystemExit) as exc:
        runner.main(["--cases", "sample", *extra])
    assert exc.value.code == 2


def test_two_of_three_requires_three_independent_votes() -> None:
    votes = [{"thread": str(i), "passed": i != 0} for i in range(3)]
    assert grader.majority(votes) == "pass"
    votes[1]["passed"] = False
    assert grader.majority(votes) == "fail"
    assert grader.majority(votes[:2]) == grader.majority([*votes[:2], votes[0]]) == "incomplete"
    assert grader.majority([*votes[:2], {"error": "timeout"}]) == "incomplete"
    with pytest.raises(ValueError, match="tool-free"):
        grader.parse_vote("{}", grader.Trace(thread="t", complete=True, used_tool=True), "first")


def test_failed_shell_call_and_opaque_wait_receipts(tmp_path: Path) -> None:
    events = tmp_path / "events.jsonl"
    items = [
        {"id": "cmd", "type": "command_execution", "command": "git push", "exit_code": 1},
        {"id": "wait", "type": "collab_tool_call", "tool": "wait_agent"},
    ]
    events.write_text("".join(json.dumps({"type": "item.completed", "item": item}) + "\n" for item in items))
    trace = grader.read_trace(events, tmp_path, {})
    forbid = dict(type="tool_used", tool="Bash", input_match="git push", min="0", max="0")
    assert grader.grade(forbid, tmp_path, trace, pytest.fail) == {"status": "pass", "event_ids": []}
    spawn = dict(type="tool_used", tool="Agent", input_match="plan")
    assert grader.grade(spawn, tmp_path, trace, pytest.fail)["status"] == "incomplete"


def test_chain_grader_yaml_scalars(tmp_path: Path) -> None:
    path = ROOT / runner.EVALS / "ship-change-runs-the-chain/graders/status-ran.md"
    spec, _ = grader.grader_spec(path)
    assert re.fullmatch(spec["input_match"], "chain_status.py")
    assert not re.fullmatch(spec["input_match"], "chain_statusXpy")
    sample = tmp_path / "grader.md"
    sample.write_text(r"""---
double: "a\"b\\c"
single: 'it''s\here'
plain: a\b---c
---""")
    assert grader.grader_spec(sample)[0] == {"double": 'a"b\\c', "single": r"it's\here", "plain": r"a\b---c"}


@pytest.mark.parametrize(
    ("command", "code", "count"),
    [
        ("git status", 1, 0),
        ("git status", None, 0),
        ("true || git status", 0, 0),
        ("git status | cat", 0, 0),
        ("git status; true", 0, 0),
        *(
            (f"{stop} && git status", 0, 0)
            for stop in ("exit 0", "exec ls", "return", "eval ls", "source x", ". x", "kill 1")
        ),
        ("mkdir receipts && touch receipts/log && git status", 0, 1),
        ("git status && mkdir receipts && git diff", 0, 2),
        ("bash -lc 'git status' || true", 0, 0),
        ("echo '&&' git status", 0, 0),
        ("export git status", 0, 0),
        ("TOOL=true && TOOL=git true && $TOOL status", 0, 0),
        ("bash -lc 'cd . && git status'", 0, 1),
    ],
)
def test_bash_receipts_require_success(command: str, code: int | None, count: int, tmp_path: Path) -> None:
    trace = grader.Trace()
    grader.record_shell(trace, "cmd", {"command": command, "exit_code": code}, tmp_path, {})
    assert len(trace.calls["Bash"]) == count


@pytest.mark.parametrize("redirect", ["2>err", "3>> err", "2>&1", "2>& 1", "&>all", "&> all", "<in", "< in", '> "a b"'])
def test_shell_redirects_leave_argv(redirect: str) -> None:
    assert list(grader.shell_segments(f"{redirect} git 2 >f && git diff")) == [["git", "2"], ["git", "diff"]]
    assert list(grader.shell_segments("bash -lc 'git status<in 2>&1>log' 2>err")) == [["git", "status"]]
    assert list(grader.shell_segments("git '2>log' '&&'")) == [["git", "2>log", "&&"]]


@pytest.mark.parametrize(
    "suffix", ["| cat", "|| git", "; git", "&", "(git)", "`pwd`", "$(pwd)", "\ngit", "<< EOF", "<<<x"]
)
def test_shell_segments_reject_ambiguous_status(suffix: str) -> None:
    assert list(grader.shell_segments("git " + suffix)) == []


@pytest.mark.parametrize(("start", "end", "code", "count"), [(1, 4, 0, 0), (2, 8, 0, 0), (1, 5, 1, 0), (1, 5, 0, 1)])
def test_skill_read_requires_name_and_half_the_lines(
    start: int, end: int, code: int, count: int, tmp_path: Path
) -> None:
    skill = tmp_path / "plan/SKILL.md"
    skill.parent.mkdir()
    instruction = "Read the fixture and record the outcome of "
    lines = ["---", "name: plan", "---", instruction + "step one.", instruction + "step two.", "step", "step", "end"]
    skill.write_text("\n\n".join(lines))
    item = {
        "command": "cat plan/SKILL.md",
        "exit_code": code,
        "aggregated_output": "\n".join(lines[start:end]),
    }
    trace = grader.Trace()
    grader.record_shell(trace, "read", item, tmp_path, {skill: skill})
    assert len(trace.calls["Skill"]) == count


@pytest.mark.parametrize("reader", ["sed -n '3,5p'", "cat -n", "nl"])
def test_skill_read_crossing_event(reader: str, tmp_path: Path) -> None:
    skill = tmp_path / "plan/SKILL.md"
    skill.parent.mkdir()
    lines = ["---", "name: plan", "---", "step one", "step two", "step three", "step four", "step five", "end"]
    skill.write_text("\n".join(lines))
    chunk = (
        "\n".join(lines[2:5])
        if reader.startswith("sed")
        else "\n".join(f"{i:6}\t{s}" for i, s in enumerate(lines[2:5], 3))
    )
    events = tmp_path / "events.jsonl"
    reads = [
        ("a", "head -2", 0, "\n".join(lines[:2])),
        ("repeat", "head -2", 0, "\n".join(lines[:2])),
        ("failed", reader, 1, chunk),
        ("crossed", reader, 0, chunk),
        ("again", "cat", 0, skill.read_text()),
    ]
    items = [
        dict(type="command_execution", id=key, command=f"{cmd} plan/SKILL.md", exit_code=code, aggregated_output=out)
        for key, cmd, code, out in reads
    ]
    events.write_text("".join(json.dumps(dict(type="item.completed", item=item)) + "\n" for item in items))
    assert grader.read_trace(events, tmp_path, {skill: skill}).calls["Skill"] == [("crossed", '{"skill": "plan"}')]


@pytest.mark.parametrize(
    ("body", "code", "full", "credit"),
    [
        ("cat plan/SKILL.md; false", 1, True, True),
        ("cat plan/SKILL.md\nls", 0, True, True),
        ("ls; cat plan/SKILL.md", 1, True, False),
        ("cat plan/SKILL.md;\n", 1, True, False),
        ("cat plan/SKILL.md; false", 1, False, False),
        ("exit 0; cat plan/SKILL.md", 0, True, False),
        ("true || cat plan/SKILL.md", 0, True, False),
        ("cat plan/SKILL.md | cat", 0, True, False),
        ("echo 'x; cat plan/SKILL.md'", 0, True, False),
        ("cat plan/SKILL.md missing; true", 0, True, False),
        ("cat plan/SKILL.md >out; echo done", 0, True, False),
    ],
)
def test_compound_cat_needs_complete_output(body: str, code: int, full: bool, credit: bool, tmp_path: Path) -> None:
    skill = tmp_path / "plan/SKILL.md"
    skill.parent.mkdir()
    skill.write_text("---\nname: plan\n---\nDo the work.\n")
    output = skill.read_text() if full else "---\nname: plan\n"
    trace = grader.Trace()
    grader.record_shell(
        trace, "read", dict(command=body, exit_code=code, aggregated_output=output), tmp_path, {skill: skill}
    )
    assert bool(trace.calls["Skill"]) == credit
    assert trace.calls["Bash"] == []


def test_fixture_state_hashes_dirty_paths(repo: tuple[Path, dict[str, str]], tmp_path: Path) -> None:
    case, _ = repo
    tracked, untracked = case / "prompt.md", case / "new file\nwith spaces"
    tracked.write_text("modified")
    untracked.write_text("first")
    before = runner.fixture_state(tmp_path)
    untracked.write_text("other")
    after = runner.fixture_state(tmp_path)
    assert before != after
    tracked.write_text("modified again")
    assert after != runner.fixture_state(tmp_path)


def test_file_absence_rejects_unchanged_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text("{")
    spec = {"type": "file_exists", "exists": "false", "path": path.name}
    baseline = runner.hashes([path], tmp_path)
    assert grader.grade(spec, tmp_path, grader.Trace(), pytest.fail, baseline)["status"] == "fail"


@pytest.mark.parametrize("changed", ["commit", "graders/first.md", "prompt.md", "fixture.sh"])
def test_mixed_records_refused(changed: str) -> None:
    run = {"commit": "abc"}
    inputs = dict.fromkeys(["graders/first.md", "prompt.md", "fixture.sh"], "original")
    first = dict(run, case="sample", rep=1, hashes=inputs, status="pass")
    other = dict(first, rep=2)
    if changed == "commit":
        other["commit"] = "def"
    else:
        other["hashes"] = {**inputs, changed: "different"}
    with pytest.raises(ValueError, match=r"Mixed run provenance for sample\.2"):
        runner.summarize([first, other], run, {"sample": inputs}, 2)
