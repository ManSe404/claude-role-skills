"""Run the measurement offline with native result, sealed workspace and GPT vote CLI doubles."""

import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import claude_eval as runner

# A script's siblings are the offline operator's controls. None reach the child via the environment.
PRELUDE = """
import json, os, stat, sys, tempfile
from pathlib import Path
base = Path(__file__).parent
args = sys.argv[1:]
home = Path(os.environ["HOME"])
allowed = {"PATH", "HOME", "GIT_CONFIG_NOSYSTEM", "LANG", "TERM", "TZ", "TMPDIR",
           "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy",
           "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "NODE_EXTRA_CA_CERTS"}
assert os.environ["GIT_CONFIG_NOSYSTEM"] == "1" and os.environ["TZ"] == "UTC"
def check_env(extra):
    assert all(k in allowed | extra or k.startswith("LC_") for k in os.environ)
def log(line):
    with (base / "calls").open("a") as f: print(line, file=f)
settings = json.loads((base / "settings.json").read_bytes())
"""

CLAUDE = (
    PRELUDE
    + r"""
check_env({"CLAUDE_CONFIG_DIR"})
config = Path(os.environ["CLAUDE_CONFIG_DIR"])
local = config / ".credentials.json"
assert home.parent.parent == base / "cache/claude-role-skills"
assert home.parent.name.startswith("claude-eval-home-")
assert config == home / ".claude"
assert local.stat().st_mode & 0o777 == 0o600
auth = json.loads(local.read_bytes())
assert set(auth) == {"claudeAiOauth"}
if args == ["--version"]:
    assert auth["claudeAiOauth"] == {"accessToken": "synthetic-original"}
    assert list(config.iterdir()) == [local] and list(home.iterdir()) == [config]
    print("claude offline")
    sys.exit(0)
assert Path.cwd() == base / "repo"
case = args[args.index("--case") + 1]
dest = Path(args[args.index("--output-dir") + 1])
result = dest / "result.json"
assert args == ["plugin", "eval", ".", "--eval-dir", "plugins/workflows/evals", "--case", case,
                "--scaffold", "--allow-tools", "Bash", "Write", "--runs", "1", "--ablation", "none",
                "--model", settings.get("model", "sonnet"), "--trust-plugin", "--no-publish", "--keep-temp",
                "--max-cost-usd", settings.get("cap", "10"), "--output-dir", str(dest), "--json", str(result)]
log(dest.name)
if "refresh" in settings:
    local.write_text(json.dumps({"claudeAiOauth": {"accessToken": "synthetic-refreshed"}, "ignored": "extra"}))
    if settings["refresh"] == "conflict":
        (base / "runner-config/.credentials.json").write_text('{"claudeAiOauth":{"accessToken":"other-process"}}')
if settings.get("mac_short"):
    root = base / "short/e-Ab12Cd"
    root.mkdir()
else:
    root = Path(tempfile.mkdtemp(prefix="claude-eval-"))
(base / "kept").write_text(str(root))
sealed = root / "sealed"
folder = sealed / "home/cwd/pages/sample/runs/example"
(folder / "records").mkdir(parents=True)
(folder / "run.json").write_text("{}")
(folder / "summary.md").write_text("Summary")
(folder / "report.md").write_text("Report")
(folder / "records/01-plan.json").write_text('{"result":"ready"}')
(folder / "records/02-linked.json").symlink_to(local)
os.link(base / "untouched", folder / "records/03-linked.json")
(sealed / "link").symlink_to(base / "runner-config", target_is_directory=True)
(root / "config").mkdir()
(root / "config/.credentials.json").write_bytes(local.read_bytes())
trace = root / "out/trace.jsonl"
trace.parent.mkdir()
trace.write_text('{"trace":"native"}\n')
folder.chmod(0o500)
sealed.chmod(0)
root.chmod(0o500)
print(f"⚠ kept {root}: home/ and tmp/ are sealed", file=sys.stderr)
mode = settings.get(dest.name, "pass")
if mode == "no-result":
    sys.exit(9)
grades = [
    {"name": "work", "passed": mode != "native-fail", "evidence": "native tool evidence"},
    {"name": "first", "passed": mode != "haiku-fail", "evidence": " reply to first ☃\n"},
    {"name": "second", "passed": True, "evidence": "reply to second"},
]
if mode == "gpt-fail":
    grades[2]["evidence"] = "wrong reply to second"
if mode == "missing-reply":
    del grades[1]["evidence"]
if mode == "missing-grader":
    grades.pop()
if mode == "foreign-trace":
    trace = base / "runner-config/.credentials.json"
passed = all(g["passed"] for g in grades)
arm = dict(graders=grades, passed=passed, error=None, tracePath=str(trace))
result.write_text(json.dumps(dict(costUsd=0.25, durationSeconds=17, partial=mode=="partial",
                                  cases=[dict(name=case, arms={"with":[arm]})])))
sys.exit(0 if passed else 1)
"""
)

CODEX = (
    PRELUDE
    + r"""
config = Path(os.environ["CODEX_HOME"])
assert config == home / ".codex" and home.parent.name.startswith("codex-eval-home-")
assert (config / "auth.json").read_text() == "synthetic-codex"
if args == ["--version"]:
    check_env({"CODEX_HOME"})
    assert list(home.iterdir()) == [config]
    print("codex offline")
    sys.exit(0)
check_env({"CODEX_HOME", "CLAUDE_PAGES_DIR"})
assert "--ephemeral" in args and "--output-schema" in args and "read-only" in args
assert args[args.index("--model")+1] == settings.get("judge_model", "gpt-6.2-sol")
assert args[args.index("-c")+1] == 'model_reasoning_effort="' + settings.get("effort", "medium") + '"'
req, = json.loads(sys.stdin.buffer.read().split(b"\n", 1)[1])
name = req["id"]
assert req["rubric"] == "Grade " + name
expected = {"first": {" reply to first ☃\n"}, "second": {"reply to second", "wrong reply to second"}}
assert req["reply"] in expected[name]
calls = (base / "calls").read_text().splitlines()
number = sum(c == "vote "+name for c in calls) % 3 + 1
log("vote "+name)
# One dissenter proves the runner uses the three votes' majority.
passed = ("wrong" not in req["reply"]) == (number != 1)
vote = {"id": name, "passed": passed, "reason": "vote " + str(number)}
reply = json.dumps({"votes":[vote]})
Path(args[args.index("-o")+1]).write_text(reply)
thread = "same-id" if settings.get("repeat_thread") else Path.cwd().name
print(json.dumps({"type": "thread.started", "thread_id": thread}))
print(json.dumps({"type": "item.completed", "item":{"type":"agent_message","text":reply}}))
print(json.dumps({"type": "turn.completed"}))
"""
)


@pytest.fixture
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "repo"
    pack = root / runner.ce.EVALS.parent
    (pack / "skills").mkdir(parents=True)
    for name in ["alpha", "beta"]:
        case = root / runner.ce.EVALS / name
        (case / "graders").mkdir(parents=True)
        (case / "case.yaml").write_text("plugins:\n  - ../..\n")
        (case / "prompt.md").write_text("Prompt")
        (case / "fixture.sh").touch()
        for grader in ("first", "second"):
            (case / "graders" / f"{grader}.md").write_text(f"---\ntype: llm\n---\nGrade {grader}")
        (case / "graders/work.md").write_text("---\ntype: tool_used\n---\n")
    subprocess.run(["git", "init", "-q", root], check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "--allow-empty",
            "-qm",
            "offline",
        ],
        cwd=root,
        check=True,
    )
    monkeypatch.setattr(runner, "ROOT", root)
    for name, script in [("claude", CLAUDE), ("codex", CODEX)]:
        binary = tmp_path / name
        binary.write_text(f"#!{sys.executable}\n" + script)
        binary.chmod(0o755)
    config = tmp_path / "runner-config"
    config.mkdir()
    (config / ".credentials.json").write_text(
        json.dumps(dict(claudeAiOauth={"accessToken": "synthetic-original"}, unrelated="synthetic-unrelated"))
    )
    (config / ".credentials.json").chmod(0o600)
    (config / "settings.json").touch()
    codex = tmp_path / "runner-codex"
    codex.mkdir()
    (codex / "auth.json").write_text("synthetic-codex")
    scratch = tmp_path / "tmp"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    for key, value in dict(
        PATH=f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        HOME=str(tmp_path / "runner-home"),
        TMPDIR=str(scratch),
        XDG_CACHE_HOME=str(tmp_path / "cache"),
        CLAUDE_CONFIG_DIR=str(config),
        CODEX_HOME=str(codex),
        CODEX_BIN=str(tmp_path / "codex"),
        TZ="UTC",
        CLAUDE_PAGES_DIR="runner-pages",
        CLAUDE_WORKTREES_DIR="runner-trees",
        CLAUDE_CODE_OAUTH_TOKEN="inherited-token",
        UNLISTED="runner-only",
    ).items():
        monkeypatch.setenv(key, value)
    (tmp_path / "untouched").write_text("outside-content")
    (tmp_path / "untouched").chmod(0o400)
    (tmp_path / "settings.json").write_text("{}")
    return tmp_path


def measure(base: Path, *args: str) -> int:
    return runner.main(["--out", str(base / "result"), *args])


def read(base: Path, name: str) -> dict:
    return json.loads((base / "result" / name).read_bytes())


def assert_no_credentials(base: Path) -> None:
    out = base / "result"
    assert not list(out.rglob("*credentials*")) and not list(out.rglob("auth.json"))
    for path in out.rglob("*"):
        if path.is_file():
            assert not any(
                marker in path.read_bytes()
                for marker in (b"synthetic-", b"inherited-token", b"other-process", b"outside-content")
            )
    assert not Path((base / "kept").read_text()).exists()
    assert not list((base / "tmp").iterdir())
    assert stat.S_IMODE((base / "untouched").stat().st_mode) == 0o400


def test_final_measurement(setup: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (setup / "settings.json").write_text(
        json.dumps(
            {
                "model": "opus",
                "cap": "2.5",
                "judge_model": "offline-gpt",
                "effort": "high",
                "alpha.1": "haiku-fail",
                "refresh": "only",
            }
        )
    )
    source = setup / "runner-config/.credentials.json"
    before = source.stat()
    assert (
        measure(
            setup,
            "--cases",
            "alpha",
            "--repeats",
            "1",
            "--max-cost-usd",
            "2.5",
            "--model",
            "opus",
            "--judge-model",
            "offline-gpt",
            "--judge-effort",
            "high",
        )
        == 0
    )
    run = read(setup, "run.json")
    trial = read(setup, "alpha.1/trial.json")
    assert run["summary"]["alpha"] == dict(passes=1, runs=1, not_run=0, incomplete=0)
    assert (
        trial["commit"] == subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=setup / "repo", text=True).strip()
    )
    assert trial["exit_code"] == 1 and trial["status"] == "pass"
    assert trial["model"] == "opus" and trial["claude_version"] == "claude offline"
    assert trial["judge"] == dict(model="offline-gpt", effort="high", votes=3, codex_version="codex offline")
    assert trial["cost_usd"] == run["total_cost_usd"] == 0.25 and trial["duration_seconds"] == 17
    assert set(run["isolation"]["claude_env"]) & {"CLAUDE_CONFIG_DIR", "CODEX_HOME", "UNLISTED"} == {
        "CLAUDE_CONFIG_DIR"
    }
    assert trial["grades"]["work"] == dict(type="tool_used", native="pass", status="pass")
    for name, native, reply in [("first", "fail", " reply to first ☃\n"), ("second", "pass", "reply to second")]:
        grade = trial["grades"][name]
        assert grade["native"] == native and grade["status"] == "pass"
        assert grade["reply_sha256"] == hashlib.sha256(reply.encode()).hexdigest()
        assert [v["reason"] for v in grade["votes"]] == ["vote 1", "vote 2", "vote 3"]
    folder = setup / "result/alpha.1/run/pages/sample/runs/example"
    assert sorted(p.name for p in folder.iterdir()) == ["records", "report.md", "run.json", "summary.md"]
    assert [p.name for p in (folder / "records").iterdir()] == ["01-plan.json"]
    assert (setup / "result/alpha.1/trace.jsonl").read_text() == '{"trace":"native"}\n'
    assert "alpha.1  pass" in capsys.readouterr().out
    assert not os.path.samestat(before, source.stat()) and stat.S_IMODE(source.stat().st_mode) == 0o600
    assert json.loads(source.read_bytes()) == dict(
        claudeAiOauth={"accessToken": "synthetic-refreshed"}, unrelated="synthetic-unrelated"
    )
    assert not list((setup / "cache/claude-role-skills").iterdir())
    assert_no_credentials(setup)


@pytest.mark.parametrize("keep", [False, True])
def test_stop_only_this_case_and_total_the_attempts(setup: Path, keep: bool) -> None:
    (setup / "settings.json").write_text('{"alpha.2":"gpt-fail","beta.1":"native-fail"}')
    before = (setup / "runner-config/.credentials.json").stat()
    assert measure(setup, "--cases", "alpha", "beta", *(["--keep-going"] if keep else [])) == 1
    run = read(setup, "run.json")
    alpha_runs, beta_runs = (3, 3) if keep else (2, 1)
    names = [f"alpha.{i + 1}" for i in range(alpha_runs)] + [f"beta.{i + 1}" for i in range(beta_runs)]
    assert (setup / "calls").read_text().splitlines() == [
        s for name in names for s in [name, *(["vote first"] * 3), *(["vote second"] * 3)]
    ]
    assert run["summary"] == {
        n: dict(passes=k - 1, runs=k, not_run=3 - k, incomplete=0)
        for n, k in [("alpha", alpha_runs), ("beta", beta_runs)]
    }
    assert run["total_cost_usd"] == 0.25 * len(names) and run["unreported_costs"] == 0
    assert len(run["trials"]) == 6
    assert sum(r["status"] == "not run" for r in run["trials"]) == 6 - len(names)
    grade = read(setup, "alpha.2/trial.json")["grades"]["second"]
    assert grade["native"] == "pass" and grade["status"] == "fail"
    assert read(setup, "beta.1/trial.json")["grades"]["work"]["status"] == "fail"
    assert os.path.samestat(before, (setup / "runner-config/.credentials.json").stat())
    assert_no_credentials(setup)


@pytest.mark.parametrize(
    "mode", ["missing-reply", "missing-grader", "partial", "no-result", "foreign-trace", "same-id"]
)
def test_incomplete_stops_and_cleans_workspace(setup: Path, mode: str) -> None:
    (setup / "settings.json").write_text(json.dumps({"alpha.1": mode, "repeat_thread": mode == "same-id"}))
    assert measure(setup, "--cases", "alpha", "--repeats", "2") == 1
    assert read(setup, "alpha.1/trial.json")["status"] == "incomplete"
    run = read(setup, "run.json")
    assert run["summary"]["alpha"] == dict(passes=0, runs=1, not_run=1, incomplete=1)
    assert run["unreported_costs"] == (mode == "no-result")
    assert not (setup / "result/alpha.2").exists()
    if mode == "partial":
        assert (setup / "calls").read_text().splitlines() == ["alpha.1"]
    if mode != "foreign-trace":
        assert (setup / "result/alpha.1/run/pages/sample/runs/example/summary.md").is_file()
    assert_no_credentials(setup)


def test_conflicting_refresh_keeps_both(setup: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (setup / "settings.json").write_text('{"refresh":"conflict"}')
    assert measure(setup, "--cases", "alpha", "--repeats", "1") == 0
    (kept,) = (setup / "cache/claude-role-skills").glob("claude-eval-home-*")
    local = kept / "home" / ".claude/.credentials.json"
    assert json.loads(local.read_bytes())["claudeAiOauth"] == {"accessToken": "synthetic-refreshed"}
    assert json.loads((setup / "runner-config/.credentials.json").read_bytes())["claudeAiOauth"] == {
        "accessToken": "other-process"
    }
    warning = capsys.readouterr().err
    assert "Warning" in warning and str(local) in warning and "synthetic-" not in warning
    assert_no_credentials(setup)


def test_keep_going_after_missing_reply(setup: Path) -> None:
    (setup / "settings.json").write_text('{"alpha.1":"missing-reply"}')
    assert measure(setup, "--cases", "alpha", "--repeats", "2", "--keep-going") == 1
    assert read(setup, "run.json")["summary"]["alpha"] == dict(passes=1, runs=2, not_run=0, incomplete=1)
    assert read(setup, "alpha.2/trial.json")["status"] == "pass"


def test_mac_short_path_recovered_after_missing_result(setup: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    short = setup / "short"
    neighbor = short / "e-Zy98Xw"
    neighbor.mkdir(parents=True)
    neighbor.chmod(0o500)
    monkeypatch.setattr(runner.sys, "platform", "darwin")
    monkeypatch.setattr(runner, "MAC_NATIVE_TMP", short)
    (setup / "settings.json").write_text('{"alpha.1":"no-result","mac_short":true}')
    assert measure(setup, "--cases", "alpha", "--repeats", "1") == 1
    assert (setup / "result/alpha.1/run/pages/sample/runs/example/summary.md").is_file()
    assert list(short.iterdir()) == [neighbor] and stat.S_IMODE(neighbor.stat().st_mode) == 0o500
    assert_no_credentials(setup)


@pytest.mark.parametrize("missing", [True, False])
def test_missing_oauth_refuses_before_a_run(setup: Path, missing: bool) -> None:
    source = setup / "runner-config/.credentials.json"
    if missing:
        source.unlink()
    else:
        source.write_text('{"unrelated":"extra"}')
    with pytest.raises(SystemExit, match="macOS keychain login is not supported yet"):
        measure(setup, "--cases", "alpha")
    assert not (setup / "calls").exists() and not list((setup / "result").iterdir())
