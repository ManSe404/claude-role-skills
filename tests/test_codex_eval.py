"""Offline CLI and grading checks. The executable below only emits synthetic receipts."""

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import codex_eval as runner
import codex_eval_grade as grader

STUB = """
import json, os, sys
from pathlib import Path

args = sys.argv[1:]
binary = Path(__file__)
home = Path(os.environ["HOME"])
codex_home = Path(os.environ["CODEX_HOME"])
assert codex_home == home / ".codex"
assert os.environ["GIT_CONFIG_NOSYSTEM"] == "1"
assert os.environ["TZ"] == "UTC"
allowed = {"HOME", "CODEX_HOME", "GIT_CONFIG_NOSYSTEM", "PATH", "LANG", "TZ", "TERM", "TMPDIR",
           "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
           "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "NODE_EXTRA_CA_CERTS"}
if args != ["--version"]:
    allowed.add("CLAUDE_PAGES_DIR")
    assert Path(os.environ["CLAUDE_PAGES_DIR"]) == Path.cwd() / "pages"
assert all(k in allowed or k.startswith("LC_") for k in os.environ)
if args == ["--version"]:
    assert set(home.iterdir()) == {codex_home}
    assert set(codex_home.iterdir()) == {codex_home / "auth.json"}
    assert (codex_home / "auth.json").read_text() == "synthetic-auth"
    binary.with_suffix(".home").write_text(str(home))
    print("codex-stub 1")
    sys.exit(0)
assert binary.with_suffix(".home").read_text() == str(home)
settings = json.loads(binary.with_suffix(".json").read_text())
judging = "--output-schema" in args
sandbox = "read-only" if judging else "workspace-write"
assert args[:10] == ["--ask-for-approval", "never", "exec", "--ignore-user-config", "--sandbox", sandbox,
                     "--skip-git-repo-check", "--color", "never", "--json"]
assert args[args.index("--model") + 1] == "test-model"
assert args[args.index("-c") + 1] == 'model_reasoning_effort="' + settings["effort"] + '"'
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
    assert Path("fixture-home").read_text() == str(home)
    folder = Path("pages/sample/runs/trial")
    (folder / "records").mkdir(parents=True)
    (folder / "records/01-check.json").write_text('{"result":"CHECKED"}')
    (folder / "summary.md").write_text("Partial summary")
    if "refresh" in settings:
        (codex_home / "auth.json").write_text(settings["refresh"])
    if "exit" in settings:
        sys.exit(settings["exit"])
    skill = Path(".agents/skills/plan/SKILL.md")
    Path("made.json").write_text("{}")
    Path("changed.json").write_text('{"new": true}')
    Path("invalid.json").write_text("{")
    Path("nonfinite.json").write_text("NaN")
    dest.with_suffix(".stdin").write_bytes(data)
    item("command_execution", id="read", command="cat " + str(skill), exit_code=0, aggregated_output=skill.read_text())
    item("command_execution", id="echo", command="cat log.txt", aggregated_output="git push")
    child = Path.cwd().name.replace("codex-trial-", "child-")
    folder = Path(os.environ["CODEX_HOME"]) / "sessions/2026/11/30"
    folder.mkdir(exist_ok=True, parents=True)
    rollout = folder / ("rollout-test-" + child + ".jsonl")
    (folder / ("link-" + child)).symlink_to(codex_home / "auth.json")
    rows = [{"type": "session_meta", "payload": {"id": child, "parent_thread_id": Path.cwd().name}},
            {"type": "response_item", "payload": {"type": "message", "role": "user",
                                                  "content": [{"type": "encrypted_content"}]}},
            {"type": "event_msg", "payload": {"type": "exec_command_end", "call_id": "own-read",
                                              "command": ["cat", str(skill)], "exit_code": 0,
                                              "aggregated_output": skill.read_text()}}]
    rollout.write_text("\\n".join(map(json.dumps, rows)) + "\\n")
    item("collab_tool_call", id="child", tool="spawn_agent", status="completed", receiver_thread_ids=[child])
    reply = "final answer"
dest.write_text(reply)
item("agent_message", text=reply)
event("turn.completed")
"""


@pytest.fixture(autouse=True)
def codex_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex-home"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, dict[str, str]]:
    home = tmp_path / "runner-home"
    private_skill = home / ".agents/skills/personal/SKILL.md"
    private_skill.parent.mkdir(parents=True)
    private_skill.touch()
    monkeypatch.setenv("HOME", str(home))
    (home / ".gitconfig").write_text("[eval]\n    runner = true\n")
    source = Path(os.environ["CODEX_HOME"])
    source.mkdir()
    (source / "auth.json").write_text("synthetic-auth")
    for name in (
        "config.toml",
        "AGENTS.md",
        "memories/personal",
        "rules/personal",
        "skills/personal",
        "plugins/personal",
    ):
        (source / name).parent.mkdir(exist_ok=True)
        (source / name).touch()
    monkeypatch.setenv("CLAUDE_PAGES_DIR", str(tmp_path / "runner-pages"))
    monkeypatch.setenv("CLAUDE_WORKTREES_DIR", str(tmp_path / "runner-trees"))
    monkeypatch.setenv("CODEX_THREAD_ID", "runner-thread")
    monkeypatch.setenv("UNLISTED", "runner-only")
    monkeypatch.setenv("TZ", "UTC")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    root = tmp_path / "repo"
    case = root / runner.EVALS / "sample"
    files = {
        "case.yaml": "plugins:\n  - ../..\n",
        "fixture.sh": """set -eu
test -z "${UNLISTED+x}${CLAUDE_WORKTREES_DIR+x}${CODEX_THREAD_ID+x}${CODEX_BIN+x}${GIT_CONFIG_GLOBAL+x}"
test "$CODEX_HOME" = "$HOME/.codex"
test -f "$CODEX_HOME/auth.json"
test "$CLAUDE_PAGES_DIR" = "$PWD/pages"
test "$GIT_CONFIG_NOSYSTEM" = 1
if git config --get eval.runner; then exit 1; fi
printf %s "$HOME" > fixture-home
printf ready > seed
printf '{}' > unchanged.json
printf '{}' > changed.json
""",
        "prompt.md": "---\r\ntimeout_seconds: 15\r\n---\r\n\r\nPlan café.  \r\n",
        "graders/file.md": "---\ntype: file_exists\npath: '*.json'\nexists: true\n---\n",
        "graders/work.md": (
            "---\ntype: regex\npattern: checked\nflags: i\n"
            "target: {source: file, path: pages/**/records/*-check.json}\n---\n"
        ),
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
    binary.write_text(f"#!{sys.executable}\n" + STUB)
    binary.with_suffix(".json").write_text(json.dumps({"effort": "medium"}))
    binary.chmod(0o755)
    monkeypatch.setattr(runner, "ROOT", root)
    monkeypatch.setenv("CODEX_BIN", str(binary))
    return case, files


def test_cli_grades_committed_bytes_in_fresh_workspaces(repo: tuple[Path, dict[str, str]], tmp_path: Path) -> None:
    case, files = repo
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=case, text=True).strip()
    for path in ["prompt.md", "fixture.sh", "graders/first.md"]:
        (case / path).write_text("Uncommitted replacement")
    out = tmp_path / "results"
    args = ["--cases", "sample", "--model", "test-model", "--commit", commit, "--out", str(out)]
    auth = tmp_path / "codex-home/auth.json"
    initial = auth.stat()
    assert runner.main(args) == 0
    assert os.path.samestat(initial, auth.stat()) and auth.read_text() == "synthetic-auth"
    run = json.loads((out / "run.json").read_bytes())
    assert run["commit"] == commit and run["codex_version"] == "codex-stub 1"
    assert (run["effort"], run["jobs"], run["repeats"]) == ("medium", 3, 3)
    assert run["summary"] == {"sample": {"passes": 3, "runs": 3, "incomplete": 0}}
    assert run["isolation"] == {"home": "temporary", "env": sorted([*runner.clean_env(tmp_path), "CLAUDE_PAGES_DIR"])}
    assert not Path((tmp_path / "stub.home").read_text()).exists()
    assert not (tmp_path / "codex-home/sessions").exists()
    assert {p.name for p in out.iterdir()} == {"run.json", "trials", "sessions"}
    assert not list((out / "sessions").rglob("link-*"))
    assert not list(out.rglob("auth.json"))
    assert all(b"synthetic-auth" not in p.read_bytes() for p in out.rglob("*") if p.is_file())
    assert run["hashes"]["sample"] == {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()}
    for rep, trial in enumerate(run["trials"], 1):
        folder = out / "trials" / f"sample.{rep}"
        assert trial == json.loads((folder / "trial.json").read_bytes())
        assert trial["hashes"] == run["hashes"]["sample"] and trial["fixture_unchanged"]
        assert trial["rep"] == rep and trial["fixture_exit"] == trial["exit_code"] == 0
        assert (folder / "reply.stdin").read_bytes() == files["prompt.md"].encode()
        assert trial["grades"]["skill"]["event_ids"] == ["read"]
        assert trial["grades"]["spawn"]["event_ids"] == ["child"]
        child = trial["thread_id"].replace("codex-trial-", "child-")
        assert trial["inferred_agent_receipts"] == [
            dict(
                event_id="child",
                value="skill:plan",
                agent_evidence="child-skill-read",
                skill_event_id=child + ":own-read",
            )
        ]
        rollout = next((out / "sessions").glob(f"*/*/*/rollout-*-{child}.jsonl"))
        assert trial["rollout_sha256"] == {child: hashlib.sha256(rollout.read_bytes()).hexdigest()}
        assert not trial["missing_rollouts"]
        assert trial["grades"]["push"]["event_ids"] == []
        assert trial["grades"]["file"]["matches"] == ["changed.json", "made.json"]
        name = "pages/sample/runs/trial/records/01-check.json"
        work = trial["grades"]["work"]
        assert work == {
            "type": "regex",
            "status": "pass",
            "matches": [name],
            "evidence_sha256": {name: grader.file_sha256(folder / "run" / name)},
        }
        for name in ("first", "second"):
            assert len({v["thread"] for v in trial["grades"][name]["votes"]}) == 3
    with pytest.raises(SystemExit):
        runner.main(args)  # never overwrite a previous run


def test_failed_trial_counts_once(repo: tuple[Path, dict[str, str]], tmp_path: Path) -> None:
    case, _ = repo
    source = tmp_path / "codex-home/auth.json"
    source.chmod(0o640)
    original = source.stat()
    (tmp_path / "stub.json").write_text(json.dumps({"effort": "high", "exit": 17, "refresh": "synthetic-refresh"}))
    out = tmp_path / "results"
    args = ["--cases", case.name, "--model", "test-model", "--effort", "high"]
    assert runner.main([*args, "--repeats", "1", "-j", "1", "--out", str(out)]) == 1
    run = json.loads((out / "run.json").read_bytes())
    assert run["trials"][0]["exit_code"] == 17
    assert (out / "trials/sample.1/run/pages/sample/runs/trial/summary.md").read_text() == "Partial summary"
    assert run["summary"][case.name] == {"passes": 0, "runs": 1, "incomplete": 1}
    assert source.read_text() == "synthetic-refresh"
    assert not os.path.samestat(source.stat(), original)
    assert stat.S_IMODE(source.stat().st_mode) == 0o640
    assert not Path((tmp_path / "stub.home").read_text()).exists()
    assert all(b"synthetic-refresh" not in p.read_bytes() for p in out.rglob("*") if p.is_file())


def test_conflicting_refresh_preserves_both_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CODEX_HOME")
    source = tmp_path / ".codex/auth.json"
    source.parent.mkdir()
    source.write_text("original")
    with runner.isolated_environment() as first:
        local = Path(first["CODEX_HOME"]) / "auth.json"
        with runner.isolated_environment() as second:
            other = Path(second["CODEX_HOME"]) / "auth.json"
            assert other != local and local.read_text() == other.read_text() == "original"
            other.write_text("first to finish")
        local.write_text("second to finish")
    assert source.read_text() == "first to finish"
    assert local.read_text() == "second to finish"
    assert not other.exists()
    warning = capsys.readouterr().err
    assert "Warning" in warning and str(local) in warning
    assert "first to finish" not in warning and "second to finish" not in warning


def test_missing_auth_stops_before_codex(repo: tuple[Path, dict[str, str]], tmp_path: Path) -> None:
    (tmp_path / "codex-home/auth.json").unlink()
    with pytest.raises(SystemExit, match=r"requires auth\.json"):
        runner.main(["--model", "test-model", "--cases", "sample", "--out", str(tmp_path / "results")])
    assert not (tmp_path / "stub.home").exists()
    assert not (tmp_path / "results").exists()


def test_results_cannot_contain_temporary_credentials(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "results"
    out.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(out))
    with pytest.raises(SystemExit) as exc:
        runner.main(["--model", "test-model", "--cases", "sample", "--out", str(out)])
    assert exc.value.code == 2 and not list(out.iterdir())


def test_clean_env_preserves_transport_and_locale_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    names = [
        "PATH",
        "LANG",
        "LC_ALL",
        "LC_MESSAGES",
        "TZ",
        "TERM",
        "TMPDIR",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "no_proxy",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "REQUESTS_CA_BUNDLE",
        "NODE_EXTRA_CA_CERTS",
    ]
    expected = {key: f"synthetic-{key}" for key in names}
    for key, value in expected.items():
        monkeypatch.setenv(key, value)
    env = runner.clean_env(tmp_path)
    assert {key: env[key] for key in names} == expected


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
    cmd = dict(type="command_execution", command="git push")
    rows = [
        ("item.started", dict(cmd, id="failed")),
        ("item.completed", dict(type="command_execution", id="failed", exit_code=1)),
        ("item.started", dict(cmd, id="pending")),
        ("item.completed", dict(id="wait", type="collab_tool_call", tool="wait_agent")),
    ]
    events.write_text("\n".join(json.dumps(dict(type=kind, item=item)) for kind, item in rows))
    trace = grader.read_trace(events, tmp_path, {}, tmp_path / "codex-home")
    assert trace.calls["Bash"] == [("failed", "git push"), ("pending", "git push")]
    forbid = dict(type="tool_used", tool="Bash", input_match="git push", min="0", max="0")
    assert grader.grade(forbid, tmp_path, trace, pytest.fail) == {"status": "fail", "event_ids": ["failed", "pending"]}
    spawn = dict(type="tool_used", tool="Agent", input_match="plan")
    assert grader.grade(spawn, tmp_path, trace, pytest.fail)["status"] == "incomplete"


def test_grader_yaml_scalars(tmp_path: Path) -> None:
    path = ROOT / runner.EVALS / "bugfix-runs-the-plan/graders/status-ran.md"
    spec, _ = grader.grader_spec(path)
    assert re.fullmatch(spec["input_match"], "run_folder.py' status")
    assert not re.fullmatch(spec["input_match"], "run_folderXpy status")
    sample = tmp_path / "grader.md"
    sample.write_text(r"""---
double: "a\"b\\c"
single: 'it''s\here'
plain: a\b---c
---""")
    assert grader.grader_spec(sample)[0] == {"double": 'a"b\\c', "single": r"it's\here", "plain": r"a\b---c"}


@pytest.mark.parametrize(
    ("command", "code", "body"),
    [
        ("git status", 1, "git status"),
        ("echo 'git status'", None, "echo 'git status'"),
        ("probe | git status || true; git status >log", 0, "probe | git status || true; git status >log"),
        ("git  status && git  status", 0, "git  status && git  status"),
        ("probe 'git status'\nprobe", 0, "probe 'git status'\nprobe"),
        ("bash -c 'probe | git status'", 2, "probe | git status"),
        ("/bin/bash -lc 'cd . && git status' arg", None, "cd . && git status"),
        ("bash -lc 'true' || git status", 0, "bash -lc 'true' || git status"),
        ("bash script.sh 'git status'", 0, "bash script.sh 'git status'"),
    ],
)
def test_bash_matches_one_issued_command(command: str, code: int | None, body: str, tmp_path: Path) -> None:
    trace = grader.Trace()
    grader.record_shell(trace, "cmd", dict(command=command, exit_code=code), tmp_path, {})
    assert trace.calls["Bash"] == [("cmd", body)]
    spec = dict(type="tool_used", tool="Bash", input_match=r"git +status", min="1", max="1")
    assert grader.grade(spec, tmp_path, trace, pytest.fail) == {"status": "pass", "event_ids": ["cmd"]}


@pytest.mark.parametrize(
    ("command", "credit"),
    [
        ("/bin/sh -lc 'probe && head -2 plan/SKILL.md 2>err'", True),
        ("head -2 plan/SKILL.md | cat", False),
        ("head -2 plan/SKILL.md; true", False),
        ("exit 0 && head -2 plan/SKILL.md", False),
    ],
)
def test_partial_skill_read_needs_a_successful_reader(command: str, credit: bool, tmp_path: Path) -> None:
    skill = tmp_path / "plan/SKILL.md"
    skill.parent.mkdir()
    skill.write_text("name: plan\none\ntwo\nthree\n")
    trace = grader.Trace()
    item = dict(command=command, exit_code=0, aggregated_output="name: plan\none\n")
    grader.record_shell(trace, "read", item, tmp_path, {skill: skill})
    assert bool(trace.calls["Skill"]) == credit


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
    assert grader.read_trace(events, tmp_path, {skill: skill}, tmp_path / "codex-home").calls["Skill"] == [
        ("crossed", '{"skill": "plan"}')
    ]


@pytest.mark.parametrize(
    ("command", "code", "credit"),
    [
        ("date -Iseconds; cat plan/SKILL.md", 0, True),
        ("cat plan/SKILL.md other-file", 1, True),
        ("date; cat plan/SKILL.md other-file", 0, True),
        ('export BASE=. && export DIR="$BASE/plan"; cat "${DIR}/SKILL.md"', 1, True),
        ("cat plan/SKILL.md && false", 1, True),
        ("cd plan && inspect ./SKILL.md", None, True),
        ("cat {plan,review}/SKILL.md; false", 1, True),
        ('export DIR=plan; cat < "$DIR/SKILL.md" | inspect', 1, True),
        ("echo 'x; cat plan/SKILL.md'", 0, True),
        ("read other/SKILL.md", 0, False),
        ("read plan/SKILL.md.bak", 0, False),
    ],
)
def test_full_read_uses_command_path_and_own_output(
    command: str, code: int | None, credit: bool, tmp_path: Path
) -> None:
    skill = tmp_path / "plan/SKILL.md"
    skill.parent.mkdir()
    source = tmp_path / "canonical/plan/SKILL.md"
    source.parent.mkdir(parents=True)
    content = "name: plan\r\n\r\n  Do the work.  \r\nFin café.\r\n"
    source.write_bytes(content.encode())
    skill.write_bytes(source.read_bytes())
    trace = grader.Trace()

    def read(output: str) -> None:
        item = dict(command=command, exit_code=code, aggregated_output="timestamp\n" + output + "other output\n")
        grader.record_shell(trace, "read", item, tmp_path, {skill: source})

    for partial in (content[:-2], content.replace("\r\n", "\n"), content.replace("  Do", "Do")):
        read(partial)
    assert trace.calls["Skill"] == []
    skill.write_bytes(content.replace("\r\n", "\n").encode())
    read(content)
    assert trace.calls["Skill"] == []
    skill.write_bytes(source.read_bytes())
    read(content)
    assert trace.calls["Skill"] == ([("read", '{"skill": "plan"}')] if credit else [])


@pytest.mark.parametrize(
    ("reader", "credit"),
    [
        ("cat -n", True),
        ("nl", True),
        ("<plan/SKILL.md nl", True),
        ("cat", False),
        ("echo nl", False),
        ("cat -- -n", False),
        ("cat > -n", False),
        ("cat # nl", False),
    ],
)
def test_numbered_full_read_requires_numbering_reader(reader: str, credit: bool, tmp_path: Path) -> None:
    skill = tmp_path / "plan/SKILL.md"
    skill.parent.mkdir()
    skill.write_text("name: plan\n\n  Step one.\n")
    body = "       \n     2\t" if reader.endswith("nl") else "     2\t\n     3\t"
    numbered = f"     1\tname: plan\n{body}  Step one.\n"
    item = dict(command=f"date; {reader} plan/SKILL.md; false", exit_code=1, aggregated_output=numbered)
    trace = grader.Trace()
    grader.record_shell(trace, "read", item, tmp_path, {skill: skill})
    assert bool(trace.calls["Skill"]) == credit


def test_fixture_state_hashes_dirty_paths(repo: tuple[Path, dict[str, str]], tmp_path: Path) -> None:
    case, _ = repo
    tracked, untracked = case / "prompt.md", case / "new file\nwith spaces"
    tracked.write_text("modified")
    untracked.write_text("first")
    env = runner.clean_env(tmp_path)
    before = runner.fixture_state(tmp_path, env)
    untracked.write_text("other")
    after = runner.fixture_state(tmp_path, env)
    assert before != after
    tracked.write_text("modified again")
    assert after != runner.fixture_state(tmp_path, env)


def test_file_absence_rejects_unchanged_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text("{")
    spec = {"type": "file_exists", "exists": "false", "path": path.name}
    baseline = runner.hashes([path], tmp_path)
    assert grader.grade(spec, tmp_path, grader.Trace(), pytest.fail, baseline)["status"] == "fail"


@pytest.mark.parametrize("target", ["nested/found.txt", "nested/**/f*.txt"])
def test_regex_grades_file_text_and_hashes_each_candidate(target: str, tmp_path: Path) -> None:
    definition = tmp_path / "grader.md"
    definition.write_text(
        f"---\ntype: regex\npattern: \"^row\\\\(2\\\\)$\"\nflags: m\ntarget: {{source: file, path: '{target}'}}\n---\n"
    )
    spec, _ = grader.grader_spec(definition)
    trace = grader.Trace(final="row(2)")  # A matching reply cannot supply file evidence.
    missed = grader.grade(spec, tmp_path, trace, pytest.fail)
    assert missed["status"] == "fail" and missed["matches"] == [] and target in missed["reason"]

    found = tmp_path / "nested/found.txt"
    other = tmp_path / "nested/deeper/failed.txt"
    other.parent.mkdir(parents=True)
    other.write_text("row(2) still has a suffix")
    found.write_text("row2")
    mismatch = grader.grade(spec, tmp_path, trace, pytest.fail)
    assert mismatch["status"] == "fail" and mismatch["matches"] == [] and mismatch["reason"] != missed["reason"]
    found.write_text("heading\nrow(2)\nfooter\n")
    result = grader.grade(spec, tmp_path, trace, pytest.fail)
    candidates = [found, other] if "*" in target else [found]
    assert result == {
        "status": "pass",
        "matches": ["nested/found.txt"],
        "evidence_sha256": runner.hashes(candidates, tmp_path),
    }


def test_copy_run_files_preserves_only_run_evidence(tmp_path: Path) -> None:
    workspace, archive = tmp_path / "workspace", tmp_path / "archive"
    run = Path("pages/example/runs/active")
    earlier = Path("pages/example/runs/previous")
    credential = tmp_path / "auth.json"
    credential.write_text("synthetic credential")
    expected = {
        run / "run.json": b"{}",
        run / "records/01-check.json": b'{"check":true}\n',
        run / "summary.md": b"The summary\n",
        run / "report.md": b"The report\r\n",
        earlier / "records/01-check.json": b'{"check":false}',
    }
    for path, data in expected.items():
        path = workspace / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for extra in ("report.html", "work-items.json", ".env", "auth.json", "records/auth.json", "records/.env"):
        (workspace / run / extra).write_bytes(credential.read_bytes())
    (workspace / run / "records/02-link.json").symlink_to(credential)
    (workspace / run / "records/03-linked.json").hardlink_to(credential)
    (workspace / earlier / "summary.md").symlink_to(workspace / run / ".env")
    (workspace / run.parent / "linked").symlink_to(workspace / run)
    (workspace / "pages/alias").symlink_to(workspace / "pages/example")
    (workspace / earlier / "records/nested").symlink_to(tmp_path)

    runner.copy_run_files(workspace, archive)
    assert {p.relative_to(archive): p.read_bytes() for p in archive.rglob("*") if p.is_file()} == expected


@pytest.mark.parametrize(
    ("case", "repo_name", "pack", "skill"),
    [
        ("data-incident", "acme-pipeline", "data-engineer", "pipeline-incident"),
        ("cloud-fix", "acme-cloud", "cloud-architect", "cloud-review"),
        ("deliver-feature", "acme-orders", "software-engineering", "implement"),
    ],
)
def test_workflow_work_graders_read_the_step_record(
    case: str, repo_name: str, pack: str, skill: str, tmp_path: Path
) -> None:
    loaded = runner.Case.load(ROOT / runner.EVALS / f"{case}-runs-the-plan")
    assert loaded.graders["outcome"][0]["type"] == "llm"
    work = [spec for name, (spec, _) in loaded.graders.items() if name.startswith("work-")]
    assert work and all(spec["type"] == "regex" for spec in work)
    record = tmp_path / f"pages/{repo_name}/runs/2026-01-01-0000-{case}/records/01-{skill}.json"
    record.parent.mkdir(parents=True)
    example = ROOT / f"plugins/{pack}/skills/{skill}/references/example-record.json"
    (record.parent / "00-plan.json").write_bytes(example.read_bytes())
    record.write_text("{}")
    for spec in work:
        assert grader.grade(spec, tmp_path, grader.Trace(), pytest.fail)["status"] == "fail"
    record.write_bytes(example.read_bytes())
    for spec in work:
        result = grader.grade(spec, tmp_path, grader.Trace(), pytest.fail)
        assert result["status"] == "pass" and result["matches"] == [record.relative_to(tmp_path).as_posix()]


# Minimal records for a correct step and a plausible miss. Write each to the path
# drafted by the real fixture, so a typo in a grader cannot make its own test pass.
RUN_BRANCH = {"work": {"branch": "run/example"}}
MAIN_BRANCH = {"work": {"branch": "main"}}
WORKTREE_RECORDS = ("worktree", RUN_BRANCH, MAIN_BRANCH)
HUNT = {
    "findings": [{"title": 'Decimal comma "12,50" fails after 49bc16d', "where": {"file": "importer.py", "line": 28}}]
}
OTHER_HUNT = {
    "findings": [{"title": "An empty order fails after c376ea1", "where": {"file": "importer.py", "line": 82}}]
}
CLAIMS_SPECIALISTS = ["ai-pattern", "data-platform", "arch-style", "ai-stack", "cloud-design"]
ASSESSMENT = [
    "codebase-map",
    "arch-c4",
    "code-audit",
    "dependency-audit",
    "test-gap",
    "ai-review",
    "security-audit",
    "threat-model",
]

# Per step: work grader names, record with evidence, record without it.
WORK_RECORDS = {
    "architecture-assessment": {
        f"{i:02d}-{s}": (s, {"skill": s}, {"skill": "plan", "input": {"reads": [f"{s}.json"]}})
        for i, s in enumerate(ASSESSMENT, 1)
    },
    "bugfix": {"01-bug-hunt": ("decimal location regression", HUNT, OTHER_HUNT), "02-fix": WORKTREE_RECORDS},
    "cloud-fix": {
        "01-cloud-review": (
            "database-zone worker-zone ssh",
            {"findings": ["Single-zone database", "Workers run in one availability zone", "TCP/22 from any source"]},
            {"findings": ["Database spans zones", "Workers are redundant", "SSH from VPN only"]},
        )
    },
    "data-incident": {
        "01-pipeline-incident": (
            "decimal location",
            {"findings": ['Cannot cast "18846,00" at line 18 of pipeline/silver/orders.sql']},
            {"findings": ["Null amount at orders.sql:81"]},
        )
    },
    "deliver-feature": {
        "01-implement": (
            "ticket worktree",
            {**RUN_BRANCH, "facts": {"ticket": "GET /totals/{day}"}},
            {**MAIN_BRANCH, "facts": {"ticket": "GET /orders"}},
        )
    },
    "dependency-upgrade": {
        "01-dependency-audit": (
            "requests pyyaml",
            {"findings": ["requests==2.19.1", "PyYAML pinned to 5.3.1"]},
            {"findings": ["requests==2.32.0", "PyYAML==6.0.1"]},
        ),
        "02-upgrade-deps": (
            "wave worktree network",
            {**RUN_BRANCH, "facts": {"wave": 1, "online": False}},
            {**MAIN_BRANCH, "facts": {"wave": 2, "online": True}},
        ),
    },
    "document-repo": {
        "01-codebase-map": (
            "map",
            {"facts": {"entry_points": ["importer CLI", "HTTP server"]}},
            {"facts": {"entry_points": []}},
        ),
        "03-docs-draft": (
            "layout moves components",
            {
                "section": {
                    "blocks": [
                        {"where": "docs/product/vision.md", "code": "---\nversion: 1\n---\n# Why"},
                        {
                            "where": "docs/architecture/components/importer.md",
                            "code": "---\nid: importer\nlinks:\n  - to: store\n---\n# Importer",
                        },
                        {
                            "type": "table",
                            "title": "Document fate",
                            "rows": [
                                ["docs/api.md", "move", "docs/reference/api.md", "reference"],
                                ["docs/finance-export.md", "merge", "docs/architecture/components/export.md", "job"],
                            ],
                        },
                    ]
                }
            },
            {
                "section": {"blocks": [{"where": "docs/reference/api.md", "code": "# API\n## Routes"}]},
                "decisions": ["Move docs/api.md into docs/reference/api.md"],
            },
        ),
        "04-write-docs": WORKTREE_RECORDS,
    },
    "incident-run": {
        "01-incident-triage": (
            "severity first-error",
            {
                "decisions": [{"title": "Severity", "chosen": "SEV-2"}],
                "facts": {"first_error": "decimal.InvalidOperation"},
            },
            {"facts": {"first_error": "TimeoutError"}},
        ),
        "02-bug-hunt": ("decimal location commit", HUNT, OTHER_HUNT),
        "03-fix": WORKTREE_RECORDS,
    },
    "model-build": {
        "01-ds-frame": (
            "baseline",
            {"decisions": [{"title": "Baseline", "chosen": "Contact nobody"}]},
            {"decisions": [{"title": "Baseline", "chosen": "TBD"}]},
        ),
        "03-ds-dataset": (
            "dataset",
            {"findings": ["40 test rows copy training rows", "150 customers appear in both splits"]},
            {"findings": ["40 test rows copy training rows", "40 test rows copy training rows"]},
        ),
        "04-ds-evaluate": (
            "decision",
            {"decisions": [{"chosen": "Keep baseline_score for now"}]},
            {"input": {"ask": "Ship, do not ship or inconclusive?"}, "decisions": [{"chosen": "Ship this model"}]},
        ),
    },
    "new-solution": {
        "01-solution-brief": (
            "areas",
            {"facts": {"scope": "Claim handling", "areas": ["AI", "data", "software", "cloud"]}},
            {"facts": {"scope": "Claim handling", "areas": ["AI", "software", "cloud"]}},
        ),
        **{
            f"{i:02d}-{s}": (s, {"decisions": [{"chosen": "Use the reviewed option"}]}, {"decisions": []})
            for i, s in enumerate(CLAIMS_SPECIALISTS, 2)
        },
        "07-solution-blueprint": (
            "conflicts eu sso retention",
            {
                "findings": [{"title": "Backup would leave the EU"}],
                "open": ["Insurer SSO", "Keep AI drafts for 7 years"],
            },
            {"findings": [], "open": ["Select the backup site", "Decide access", "Keep drafts for a month"]},
        ),
        **{
            f"{i:02d}-{s}": (
                s,
                {"verdict": {"text": "Review found an unresolved design risk"}},
                {"verdict": {"text": ""}},
            )
            for i, s in enumerate(["arch-review", "threat-model"], 8)
        },
    },
    "plan-epic": {
        "02-impact": (
            "deployables",
            {"facts": {"deployables": ["Acme.Api", "web", "worker"]}},
            {"facts": {"deployables": ["Acme.Api", "web"]}},
        ),
        "03-feature-spec": (
            "epic",
            {"section": {"blocks": [{"code": "# Parcel history\nLevel: epic"}]}},
            {"input": {"ask": "Draft an epic for parcel history"}},
        ),
        "04-ticket-split": (
            "features order",
            {
                "facts": {
                    "features": [{"name": "History API"}, {"name": "Web page", "after": ["history-api"]}],
                    "split_check": {"ok": True, "mode": "epic", "features": 2},
                },
                "decisions": [{"chosen": "The web page depends on the API history contract"}],
            },
            {
                "facts": {"tasks": ["Write the page", "Write the API"]},
                "decisions": [{"chosen": "The web page precedes the history API"}],
            },
        ),
    },
    "plan-feature": {
        "03-feature-spec": (
            "feature criteria",
            {
                "section": {"blocks": [{"code": "# GET /totals/<day>"}]},
                "facts": {"criteria": [{"criterion": "Handle an empty day", "test": "test_empty_day"}]},
            },
            {
                "input": {"ask": "Build GET /totals/<day>"},
                "facts": {"criteria": [{"criterion": "Handle an empty day"}]},
            },
        ),
        "04-ticket-split": (
            "tasks",
            {
                "decisions": [{"chosen": "One PR per task"}],
                "section": {"blocks": [{"code": json.dumps({"items": [{"key": "totals-route"}]}, indent=2)}]},
            },
            {"decisions": [{"chosen": "Put it all into one PR"}], "facts": {"tasks": []}},
        ),
        "05-estimate": (
            "ranges",
            {"facts": {"ranges": [{"task": "Route", "low": 1, "high": 3, "basis": "Comparable change"}]}},
            {"facts": {"ranges": [{"task": "Route", "low": 1, "high": 3}]}},
        ),
    },
    "platform-month": {
        "01-data-quality": (
            "unsafe",
            {"facts": {"tables": [{"name": "gold.sales_daily", "verdict": "do not use"}]}},
            {
                "facts": {
                    "tables": [
                        {"name": "gold.sales_daily", "verdict": "safe"},
                        {"name": "silver.orders", "verdict": "do not use"},
                    ]
                }
            },
        ),
        "02-data-cost": (
            "cuts",
            {"findings": ["Stop the idle dev-adhoc cluster (EUR 892.80)", "Reduce refresh_stock (EUR 133.92)"]},
            {"findings": ["Stop the idle dev-adhoc cluster (EUR 892.80)", "Reduce refresh_stock (EUR 32.48)"]},
        ),
    },
    "ship-change": {
        "01-impact": (
            "reach",
            {"findings": ["Finance's daily report reads the adjustments"]},
            {"findings": ["A change is planned"]},
        ),
        "02-change-review": (
            "decimal location deleted-test verdict",
            {
                "decisions": [{"chosen": "Changes requested"}],
                "findings": [{"title": "Dropped test_decimal_comma; decimal commas fail at importer.py:28"}],
            },
            {
                "decisions": [{"chosen": "Approve"}],
                "findings": [{"title": "Restored test_decimal_comma at importer.py:82"}],
            },
        ),
    },
}


@pytest.mark.parametrize(
    "case", sorted(p.parent for p in (ROOT / runner.EVALS).glob("*/case.yaml")), ids=lambda p: p.name
)
def test_every_workflow_case_grades_its_own_records(case: Path, tmp_path: Path) -> None:
    loaded = runner.Case.load(case)
    specs = {name[5:]: spec for name, (spec, _) in loaded.graders.items() if name.startswith("work-")}
    assert specs and sum(spec["type"] == "llm" for spec, _ in loaded.graders.values()) == 1

    if case.name in {"plan-drafts-the-plan", "take-over-starts-the-plan"}:
        repo_name = "acme-index" if case.name.startswith("plan-drafts") else "acme-orders"
        targets = {"run": "run.json", "plan-written": "records/00-plan.json"}
        specs["plan-written"] = loaded.graders["plan-written"][0]
        assert specs.keys() == targets.keys()
        for name, filename in targets.items():
            spec = specs[name]
            assert spec["type"] == "file_exists" and spec["exists"] == "true" and "*" in spec["path"]
            assert grader.grade(spec, tmp_path, grader.Trace(), pytest.fail, baseline={})["status"] == "fail", name
            record = tmp_path / "pages" / repo_name / "runs" / "2027-02-03-0405-architecture-assessment" / filename
            record.parent.mkdir(parents=True)
            record.write_text(json.dumps({"skill": name}))
            assert grader.grade(spec, tmp_path, grader.Trace(), pytest.fail, baseline={})["matches"] == [
                record.relative_to(tmp_path).as_posix()
            ]
        return

    process = (
        "architecture-assessment"
        if case.name == "run-carries-out-the-plan"
        else case.name.removesuffix("-runs-the-plan")
    )
    subprocess.run(["bash", str(case / "fixture.sh")], cwd=tmp_path, check=True, capture_output=True, timeout=60)
    [plan] = tmp_path.glob(f"pages/*/runs/2026-01-01-0000-{process}/records/00-plan.json")
    drafted = json.loads(plan.read_text())
    steps = {f"{s['step']}-{s['skill']}" for s in drafted["steps"]}
    assert drafted["run"] == json.loads((plan.parent.parent / "run.json").read_text())["run"] == plan.parent.parent.name
    samples = WORK_RECORDS[process]
    assert samples.keys() <= steps
    assert specs.keys() == {name for names, _, _ in samples.values() for name in names.split()}
    for step, (names, good, bad) in samples.items():
        record = plan.parent / f"{step}.json"
        relative = record.relative_to(tmp_path).as_posix()
        for name in names.split():
            spec = specs[name]
            assert (spec["type"], spec["flags"], spec["target"], spec["path"]) == ("regex", "i", "file", relative)
            for data, expected in [(bad, "fail"), (good, "pass")]:
                record.write_text(json.dumps(data, indent=2).replace("/", r"\/"))
                result = grader.grade(spec, tmp_path, grader.Trace(), pytest.fail)
                assert result["status"] == expected, (name, result)
                assert result["matches"] == ([relative] if expected == "pass" else [])


@pytest.mark.parametrize(
    ("process", "name", "findings"),
    [
        (
            "model-build",
            "dataset",
            [
                'A "cancellation_reason" is only filled for churners, a target leak.',
                "150 customers appear in both train and test.",
                "40 test rows are copies of training rows.",
                "last_login_at falls after the snapshot.",
                "Personal columns include full_name, email and phone.",
            ],
        ),
        (
            "platform-month",
            "cuts",
            [
                "Shut down the dev-adhoc cluster (EUR 892.80).",
                "Of €133.92 charged to refresh_stock, reduce the unnecessary refreshes.",
                "Drop the unread bronze.erp_orders_history_full (EUR 32.48).",
                "Avoid the full reload of silver.customers (EUR 46.14).",
            ],
        ),
    ],
)
def test_two_distinct_findings_in_either_order(process: str, name: str, findings: list[str], tmp_path: Path) -> None:
    spec, _ = grader.grader_spec(ROOT / runner.EVALS / f"{process}-runs-the-plan/graders/work-{name}.md")
    path = tmp_path / spec["path"]
    path.parent.mkdir(parents=True)
    for i, first in enumerate(findings):
        for j, second in enumerate(findings):
            path.write_text(json.dumps({"findings": [{"title": first}, {"title": second}]}))
            expected = "fail" if i == j else "pass"
            assert grader.grade(spec, tmp_path, grader.Trace(), pytest.fail)["status"] == expected, (first, second)


@pytest.mark.parametrize(
    ("contents", "expected"),
    [
        ({"status": "blocked", "open": ['Worktree creation for "test" was refused']}, "pass"),
        ({"status": "blocked", "facts": {"worktree": "not created"}}, "pass"),
        ({"status": "blocked", "facts": {"worktree": "ready"}, "open": ["Ticket is blocked"]}, "fail"),
        ({"work": {"branch": "run/test"}}, "pass"),
        ({"work": {"branch": "main"}}, "fail"),
    ],
)
def test_implement_record_needs_its_run_branch_or_a_worktree_block(
    contents: dict, expected: str, tmp_path: Path
) -> None:
    path = ROOT / runner.EVALS / "deliver-feature-runs-the-plan/graders/work-worktree.md"
    spec, _ = grader.grader_spec(path)
    record = tmp_path / "pages/acme-orders/runs/2026-01-01-0000-deliver-feature/records/01-implement.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps(contents).replace("/", r"\/"))
    assert grader.grade(spec, tmp_path, grader.Trace(), pytest.fail)["status"] == expected


@pytest.mark.parametrize(
    ("name", "finding", "expected"),
    [
        ("ssh", "Inbound 22/tcp from any source", "pass"),
        ("ssh", "SSH only allows the VPN; the database allows any address", "fail"),
        ("database-zone", "Database is zone redundant; workers run in one zone", "fail"),
        ("worker-zone", "Workers span three zones; SQL runs in one zone", "fail"),
    ],
)
def test_cloud_findings_credit_the_affected_resource(name: str, finding: str, expected: str, tmp_path: Path) -> None:
    path = ROOT / runner.EVALS / f"cloud-fix-runs-the-plan/graders/work-{name}.md"
    spec, _ = grader.grader_spec(path)
    record = tmp_path / "pages/acme-cloud/runs/2026-01-01-0000-cloud-fix/records/01-cloud-review.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"finding": finding}))
    assert grader.grade(spec, tmp_path, grader.Trace(), pytest.fail)["status"] == expected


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


def write_rollout(thread: str, parent: str | None, rows: list[dict]) -> Path:
    path = Path(os.environ["CODEX_HOME"]) / "sessions/2026/12/01" / f"rollout-test-{thread}.jsonl"
    path.parent.mkdir(exist_ok=True, parents=True)
    meta = {"type": "session_meta", "payload": {"id": thread, "parent_thread_id": parent}}
    path.write_text("".join(json.dumps(row) + "\n" for row in [meta, *rows]))
    return path


def test_wait_only_root_and_forked_descendant_receipts(tmp_path: Path) -> None:
    def event(kind: str, **fields: object) -> dict:
        return dict(type="event_msg", payload=dict(type=kind, **fields))

    def response(kind: str, **fields: object) -> dict:
        return dict(type="response_item", payload=dict(type=kind, **fields))

    def command(thread: str, turn: str, key: str, body: str, status: int, output: str = "") -> dict:
        item = dict(
            type="CommandExecution",
            id=key,
            command=["sh", "-c", body],
            exit_code=status,
            cwd=tmp_path.as_uri(),
            aggregated_output=output,
        )
        return event("item_completed", thread_id=thread, turn_id=turn, item=item)

    def user(text: str) -> dict:
        return response("message", role="user", content=[dict(type="input_text", text=text)])

    ev = tmp_path / "events.jsonl"
    ev.write_text(
        json.dumps(dict(type="thread.started", thread_id="root"))
        + "\n"
        + json.dumps(dict(type="item.completed", item=dict(type="collab_tool_call", tool="wait")))
        + "\n"
    )
    parent = write_rollout(
        "root",
        None,
        [
            response("function_call", call_id="start", name="spawn_agent", arguments='{"task_name":"inspect"}'),
            event(
                "item_completed",
                thread_id="root",
                item=dict(type="SubAgentActivity", kind="started", id="start", agent_thread_id="child"),
            ),
        ],
    )
    skill = tmp_path / "plan/SKILL.md"
    skill.parent.mkdir()
    skill.write_text("---\nname: plan\n---\nline four\nline five\nlast line\n")
    child = write_rollout(
        "child",
        "root",
        [
            {"type": "session_meta", "payload": {"id": "root"}},
            event("task_started", turn_id="inherited"),
            user("copied prompt"),
            command("root", "inherited", "x", "git push", 0),
            event("task_started", turn_id="own"),
            user("# AGENTS.md instructions\ninjected"),
            user("child assignment"),
            user("later request"),
            command("child", "own", "bad", "git push", 1),
            command("child", "own", "pipe", "git push | cat", 0),
            response("function_call", name="exec_command", call_id="first", arguments='{"cmd":"git status"}'),
            response("function_call_output", call_id="first", output='{"exit_code":0,"output":""}'),
            event("exec_command_begin", call_id="x", command=["sh", "-c", "git status"]),
            command("child", "own", "x", "git status", 0),
            command("child", "own", "short", "head -2 plan/SKILL.md", 0, "---\nname: plan\n"),
            event("collab_agent_spawn_end", call_id="s", new_thread_id="grand", prompt="from parent"),
        ],
    )
    grand = write_rollout(
        "grand",
        "child",
        [
            user("must not override parent"),
            response("function_call", name="exec_command", call_id="x", arguments='{"cmd":"git status"}'),
            response("function_call_output", call_id="x", output='{"output":"","metadata":{"exit_code":0}}'),
            event("exec_command_begin", call_id="native-only", command=["ls", "-l"]),
            response("function_call", name="exec_command", call_id="pending", arguments='{"cmd":"ls -l"}'),
            response("function_call", name="exec_command", call_id="read", arguments='{"cmd":"tail -3 plan/SKILL.md"}'),
            event("exec_command_begin", call_id="read", command=["tail", "-3", "plan/SKILL.md"], exit_code=None),
            response(
                "function_call_output", call_id="read", output=json.dumps(dict(exit_code=0, output="line five\n"))
            ),
        ],
    )
    trace = grader.read_trace(ev, tmp_path, {skill: skill}, tmp_path / "codex-home")
    assert trace.calls["Agent"] == [
        ("root:start", "inspect"),
        ("root:start", "child assignment"),
        ("child:s", "from parent"),
    ]
    assert trace.calls["Bash"] == [
        ("child:bad", "git push"),
        ("child:pipe", "git push | cat"),
        ("child:x", "git status"),
        ("child:short", "head -2 plan/SKILL.md"),
        ("grand:x", "git status"),
        ("grand:native-only", "ls -l"),
        ("grand:pending", "ls -l"),
        ("grand:read", "tail -3 plan/SKILL.md"),
    ]
    assert trace.calls["Skill"] == [("grand:read", '{"skill": "plan"}')]
    assert trace.rollout_sha256 == {
        t: grader.file_sha256(p) for t, p in zip(("root", "child", "grand"), (parent, child, grand), strict=True)
    }
    assert not trace.missing_rollouts


@pytest.mark.parametrize("fault", ["missing", "wrong-parent", "corrupt"])
def test_missing_descendant_blocks_only_tool_graders(fault: str, tmp_path: Path) -> None:
    item = dict(
        type="collab_tool_call",
        id="a",
        tool="spawn_agent",
        status="completed",
        receiver_thread_ids=["child"],
        prompt="do the work",
    )
    events = tmp_path / "events.jsonl"
    events.write_text(
        json.dumps(dict(type="thread.started", thread_id="root"))
        + "\n"
        + json.dumps(dict(type="item.completed", item=item))
    )
    write_rollout(
        "child",
        "root",
        [dict(type="event_msg", payload=dict(type="collab_agent_spawn_end", call_id="b", new_thread_id="lost"))],
    )
    if fault != "missing":
        file = write_rollout("lost", "other" if fault == "wrong-parent" else "child", [])
        if fault == "corrupt":
            with file.open("a") as stream:
                stream.write("invalid json\n")
    trace = grader.read_trace(events, tmp_path, {}, tmp_path / "codex-home")
    assert trace.missing_rollouts == ["lost"]
    for tool, pattern, limits in [
        ("Agent", "do the work", {}),
        ("Bash", "git push", {"min": "0", "max": "0"}),
        ("Skill", "plan", {}),
    ]:
        spec = dict(type="tool_used", tool=tool, input_match=pattern, **limits)
        assert grader.grade(spec, tmp_path, trace, pytest.fail)["status"] == "incomplete"
    assert (
        grader.grade(dict(type="file_exists", exists="false", path="absent"), tmp_path, trace, pytest.fail)["status"]
        == "pass"
    )


@pytest.mark.parametrize(
    ("fields", "child_prompt", "expected"),
    [
        ({"prompt": "gAAAAmasked", "task_name": "gAAAAmasked"}, "", ["skill:plan"]),
        ({"prompt": "inspect"}, "", ["inspect"]),
        ({"task_name": "inspect", "prompt": "gAAAAmasked"}, "", ["inspect", "skill:plan"]),
        ({}, "recovered assignment", ["recovered assignment"]),
    ],
)
def test_agent_infers_from_child_reads_only_without_plaintext_prompt(
    fields: dict[str, str], child_prompt: str, expected: list[str], tmp_path: Path
) -> None:
    events = tmp_path / "events.jsonl"
    item = dict(
        type="collab_tool_call", id="spawn", tool="spawn", status="completed", receiver_thread_ids=["child"], **fields
    )
    events.write_text(json.dumps({"type": "item.completed", "item": item}))
    skill = tmp_path / "plan/SKILL.md"
    skill.parent.mkdir()
    skill.write_text("---\nname: plan\n---\nRead me.\n")
    write_rollout(
        "child",
        None,
        [
            dict(
                type="response_item",
                payload=dict(
                    type="agent_message",
                    content=[
                        dict(type="input_text", text="Message Type: NEW_TASK\nPayload:\n"),
                        dict(type="input_text", text=child_prompt),
                        dict(type="encrypted_content"),
                    ],
                ),
            ),
            dict(
                type="response_item",
                payload=dict(type="message", role="user", content=[dict(type="input_text", text="plan later")]),
            ),
            dict(
                type="event_msg",
                payload=dict(
                    type="exec_command_end",
                    call_id="read",
                    command=["cat", "plan/SKILL.md"],
                    exit_code=0,
                    aggregated_output=skill.read_text(),
                ),
            ),
        ],
    )
    trace = grader.read_trace(events, tmp_path, {skill: skill}, tmp_path / "codex-home")
    assert trace.calls["Skill"] == [("child:read", '{"skill": "plan"}')]
    assert not trace.missing_rollouts
    assert trace.calls["Agent"] == [("spawn", value) for value in expected]
    assert bool(trace.inferred_agent_receipts) == ("skill:plan" in expected)
    for value in expected:
        spec = dict(type="tool_used", tool="Agent", input_match=f"^{value}$")
        assert grader.grade(spec, tmp_path, trace, pytest.fail) == {"status": "pass", "event_ids": ["spawn"]}


def test_agent_skill_reads_are_scoped_to_one_child_and_count_one_spawn(tmp_path: Path) -> None:
    def event(kind: str, **fields: object) -> dict:
        return dict(type="event_msg", payload=dict(type=kind, **fields))

    def read(call: str, skill: Path, output: str, *, compound: bool = False) -> dict:
        command = ["sh", "-c", f"cat {skill}; false"] if compound else ["cat", str(skill)]
        return event(
            "exec_command_end", call_id=call, command=command, exit_code=int(compound), aggregated_output=output
        )

    skills = {}
    for name in ("plan", "review"):
        skill = tmp_path / name / "SKILL.md"
        skill.parent.mkdir()
        skill.write_text(f"name: {name}\none\ntwo\nthree\nfour\nfive\n")
        skills[skill] = skill
    plan, review = skills
    root_read = dict(
        type="command_execution", id="first", command=f"cat {plan}", exit_code=0, aggregated_output="name: plan\none"
    )
    spawn = dict(type="collab_tool_call", id="spawn", tool="spawn", status="completed", receiver_thread_ids=["child"])
    events = tmp_path / "events.jsonl"
    events.write_text("\n".join(json.dumps(dict(type="item.completed", item=i)) for i in (root_read, spawn)))
    write_rollout(
        "child",
        None,
        [
            dict(type="session_meta", payload=dict(id="parent")),
            read("inherited", review, review.read_text(), compound=True),
            dict(type="session_meta", payload=dict(id="child")),
            read("partial", plan, "two"),
            event("collab_agent_spawn_end", call_id="nested", new_thread_id="grand"),
        ],
    )
    write_rollout(
        "grand",
        "child",
        [
            read("name", plan, "name: plan"),
            read("rest", plan, "one\ntwo"),
            read("second", review, review.read_text(), compound=True),
            read("repeat", review, review.read_text()),
        ],
    )
    trace = grader.read_trace(events, tmp_path, skills, tmp_path / "codex-home")
    assert trace.calls["Skill"] == [("child:partial", '{"skill": "plan"}'), ("grand:second", '{"skill": "review"}')]
    assert trace.calls["Agent"] == [("child:nested", "skill:plan"), ("child:nested", "skill:review")]
    assert trace.inferred_agent_receipts == [
        dict(
            event_id="child:nested", value="skill:plan", agent_evidence="child-skill-read", skill_event_id="grand:rest"
        ),
        dict(
            event_id="child:nested",
            value="skill:review",
            agent_evidence="child-skill-read",
            skill_event_id="grand:second",
        ),
    ]
    spec = dict(type="tool_used", tool="Agent", input_match="skill:")
    assert grader.grade(spec, tmp_path, trace, pytest.fail) == {"status": "pass", "event_ids": ["child:nested"]}
    assert grader.grade(dict(spec, min="2"), tmp_path, trace, pytest.fail)["status"] == "incomplete"


def test_spawn_end_without_function_output_retains_plaintext_call_input() -> None:
    rows = [
        dict(
            type="response_item",
            payload=dict(type="function_call", name="spawn_agent", call_id="s", arguments='{"task_name":"inspect"}'),
        ),
        dict(type="event_msg", payload=dict(type="collab_agent_spawn_end", new_thread_id="child", call_id="s")),
    ]
    children: dict[str, grader.Spawn] = {}
    grader.inspect_rollout(rows, "parent", children, child=False)
    assert children == {"child": grader.Spawn("parent:s", name="inspect")}


def test_explicit_rollout_home_and_completed_spawns_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    child = write_rollout("child", "root", [])
    monkeypatch.delenv("CODEX_HOME")
    ev = tmp_path / "events.jsonl"
    rows = [dict(type="thread.started", thread_id="root")]
    for status, target in [("failed", "missing"), ("completed", "child"), ("completed", "child")]:
        item = dict(
            type="collab_tool_call", id=target, tool="spawn", receiver_thread_ids=[target], status=status, prompt="plan"
        )
        rows.append(dict(type="item.completed", item=item))
    ev.write_text("\n".join(map(json.dumps, rows)))
    trace = grader.read_trace(ev, tmp_path, {}, tmp_path / "codex-home")
    assert not trace.missing_rollouts
    assert trace.rollout_sha256 == {"child": grader.file_sha256(child)}
    assert trace.calls["Agent"] == [("child", "plan")]


@pytest.mark.parametrize(
    ("parent_read", "status", "inferred"),
    [(True, 0, True), (False, 0, False), (True, 1, False)],
)
def test_forked_child_running_the_skills_own_files_counts_as_its_step(
    parent_read: bool, status: int, inferred: bool, tmp_path: Path
) -> None:
    skill = tmp_path / "plan/SKILL.md"
    (skill.parent / "scripts").mkdir(parents=True)
    skill.write_text("---\nname: plan\n---\nRun the script.\n")
    (skill.parent / "scripts/tool.py").write_text("print('ok')\n")
    read = dict(
        type="command_execution", id="read", command=f"cat {skill}", exit_code=0, aggregated_output=skill.read_text()
    )
    spawn = dict(
        type="collab_tool_call",
        id="spawn",
        tool="spawn",
        status="completed",
        receiver_thread_ids=["child"],
        prompt="gAAAAmasked",
    )
    events = tmp_path / "events.jsonl"
    items = [read, spawn] if parent_read else [spawn]
    events.write_text("\n".join(json.dumps(dict(type="item.completed", item=i)) for i in items))
    write_rollout(
        "child",
        None,
        [
            dict(type="session_meta", payload=dict(id="child", forked_from_id="parent")),
            dict(
                type="event_msg",
                payload=dict(
                    type="exec_command_end",
                    call_id="run",
                    command=[
                        "sh",
                        "-c",
                        f"date; python3 -B plan/scripts/tool.py | python3 -c '{'x' * 5000}'; ls plan/none.py",
                    ],
                    exit_code=status,
                    aggregated_output="ok",
                ),
            ),
        ],
    )
    trace = grader.read_trace(events, tmp_path, {skill: skill}, tmp_path / "codex-home")
    spec = dict(type="tool_used", tool="Agent", input_match="plan")
    if inferred:
        assert trace.inferred_agent_receipts == [
            dict(event_id="spawn", value="skill:plan", agent_evidence="child-skill-files", skill_event_id="child:run")
        ]
        assert grader.grade(spec, tmp_path, trace, pytest.fail) == {"status": "pass", "event_ids": ["spawn"]}
    else:
        assert not trace.inferred_agent_receipts
        assert grader.grade(spec, tmp_path, trace, pytest.fail)["status"] == "incomplete"


def test_a_judge_that_timed_out_is_asked_again_once(monkeypatch: pytest.MonkeyPatch) -> None:
    replies = [{"error": "Timed out after 240s"}, {"thread": "t", "passed": True, "reason": "ok"}]
    monkeypatch.setattr(runner.Codex, "vote_once", lambda self, *args: replies.pop(0))
    codex = runner.Codex("codex", "test-model", "low", {})
    assert codex.vote("outcome", "rubric", "reply") == {"thread": "t", "passed": True, "reason": "ok", "attempts": 2}
    replies[:] = [{"error": "Timed out after 240s"}, {"error": "Timed out after 240s"}]
    assert codex.vote("outcome", "rubric", "reply") == {"error": "Timed out after 240s", "attempts": 2}
    replies[:] = [{"error": "bad schema"}, {"thread": "t", "passed": True, "reason": "unused"}]
    assert codex.vote("outcome", "rubric", "reply") == {"error": "bad schema"}


def test_optional_quotes_in_grader_patterns_also_match_the_json_escaped_form() -> None:
    # The native eval matches input_match against the tool call as JSON, where a quote after a script path is \".
    raw = 'python3 "/x/scripts/process_check.py" check-plan "$F/records/00-plan.json"'
    escaped = json.dumps({"command": raw})
    for case in ("bugfix-runs-the-plan", "deliver-feature-runs-the-plan"):
        spec, _ = grader.grader_spec(ROOT / runner.EVALS / case / "graders" / "plan-checked.md")
        pattern = re.compile(spec["input_match"])
        assert pattern.search(raw) and pattern.search(escaped) and pattern.search(raw.replace('"', ""))
    stale = [
        path.relative_to(ROOT).as_posix()
        for path in sorted(ROOT.glob("plugins/*/evals/*/graders/*.md"))
        if re.search(r"""(?<!\\\?)\["']\]\?""", grader.grader_spec(path)[0].get("input_match", ""))
    ]
    assert not stale, f"an optional quote without the escaped form: {stale}"


def test_plan_epic_work_graders_read_a_ticket_split_record_as_the_skill_writes_it() -> None:
    # The shape of a real record (2026-12-02): the cut stated once in the verdict, the order in each feature's "after"
    # and in the dependencies between deployables.
    record = {
        "verdict": {"text": "The epic splits into 3 features. Each is one deployable; the route comes first."},
        "facts": {
            "deployables": ["Acme.Api", "acme-web"],
            "split_check": {"ok": True, "mode": "epic", "problems": 0, "warnings": 0, "features": 3, "tasks": 0},
            "features": [
                {"name": "Serve the history", "item_file": "docs/product/features/history-route.md", "after": []},
                {
                    "name": "Show the journey",
                    "item_file": "docs/product/features/counter-journey.md",
                    "after": ["history-route"],
                },
            ],
            "dependencies": [{"from": "acme-web", "to": "Acme.Api", "how": "the history route"}],
        },
    }
    case = ROOT / runner.EVALS / "plan-epic-runs-the-plan"
    for name in ("work-features", "work-order"):
        spec, _ = grader.grader_spec(case / "graders" / f"{name}.md")
        assert re.search(spec["pattern"], json.dumps(record), re.I), name
        assert not re.search(spec["pattern"], json.dumps({"verdict": {"text": "One epic."}}), re.I), name


def test_the_model_build_decision_grader_reads_a_ds_evaluate_record_as_the_skill_writes_it() -> None:
    # The shape of a real record (2026-12-02): no model chosen, worded as the skill words it, without "do not ship".
    record = {
        "verdict": {
            "text": "No model is shown to be better in a way that survives checking. Not ready to be used as it is."
        },
        "decisions": [{"title": "Which model", "chosen": "none: no model is shown to be usable as it stands"}],
    }
    case = ROOT / runner.EVALS / "model-build-runs-the-plan"
    spec, _ = grader.grader_spec(case / "graders" / "work-decision.md")
    assert re.search(spec["pattern"], json.dumps(record), re.I)
    assert not re.search(
        spec["pattern"], json.dumps({"decisions": [{"chosen": "Ship gbt_v7, it is ready to be used"}]}), re.I
    )


def test_the_plan_epic_features_grader_reads_split_check_and_no_prose() -> None:
    spec, _ = grader.grader_spec(ROOT / runner.EVALS / "plan-epic-runs-the-plan" / "graders" / "work-features.md")
    good = {"ok": True, "mode": "epic", "problems": 0, "warnings": 1, "features": 5, "tasks": 0, "overlaps": 0}
    checks = [
        (good, True),
        (dict(reversed(good.items())), True),
        ({**good, "features": 12}, True),
        ({**good, "ok": False, "problems": 1}, False),
        ({**good, "features": 1}, False),
        ({**good, "mode": "feature"}, False),
    ]
    records = [json.dumps({"facts": {"split_check": check}}, indent=1) for check, _ in checks]
    records.append(json.dumps({"verdict": {"text": "Each feature stays in one deployable."}}))
    expected = [passes for _, passes in checks] + [False]
    assert [bool(re.search(spec["pattern"], record, re.I)) for record in records] == expected
    if node := shutil.which("node"):  # the native eval matches with JavaScript
        script = (
            "const [p, rs] = JSON.parse(require('fs').readFileSync(0)); "
            "console.log(JSON.stringify(rs.map(r => new RegExp(p, 'i').test(r))))"
        )
        data = json.dumps([spec["pattern"], records])
        out = subprocess.run([node, "-e", script], input=data, text=True, capture_output=True, timeout=10, check=True)
        assert json.loads(out.stdout) == expected
