"""run_folder.py: the run id, the run folder, adding records, status, close and list."""

from __future__ import annotations

import copy
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, load

SCRIPT = ROOT / "shared" / "run_folder.py"
rf = load(SCRIPT)
record_check = load(ROOT / "shared" / "record_check.py")
sync = load(ROOT / "tools" / "sync_shared.py")
EXAMPLE = ROOT / "tests" / "data" / "runs" / "2026-11-29-1015-architecture-assessment"
PLAN = json.loads((EXAMPLE / "records" / "00-plan.json").read_text(encoding="utf-8"))
AUDIT = json.loads((EXAMPLE / "records" / "02-code-audit.json").read_text(encoding="utf-8"))
SETTINGS = json.loads((EXAMPLE / "run.json").read_text(encoding="utf-8"))["profile"]["settings"]
NOW = datetime.datetime(2026, 11, 29, 10, 15, 7, tzinfo=datetime.timezone(datetime.timedelta(hours=1)))


def run_cli(
    pages: Path, *args: str, cwd: Path | None = None, script: Path = SCRIPT
) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "CLAUDE_PAGES_DIR": str(pages)}
    return subprocess.run(
        [sys.executable, str(script), *args], capture_output=True, text=True, check=False, timeout=60, env=env, cwd=cwd
    )


def cli(pages: Path, *args: str, cwd: Path | None = None, script: Path = SCRIPT) -> tuple[int, Any]:
    """Run the script as a skill does, with pages as CLAUDE_PAGES_DIR; (exit code, parsed stdout or stderr)."""
    proc = run_cli(pages, *args, cwd=cwd, script=script)
    return proc.returncode, json.loads(proc.stdout) if proc.stdout else proc.stderr


def plan(run_id: str, **changes: Any) -> dict[str, Any]:
    data = copy.deepcopy(PLAN)
    data.update(run=run_id, **changes)
    return data


def steps_for(*skills: str) -> list[dict[str, Any]]:
    return [{"step": f"{n:02}", "skill": skill, "reads": []} for n, skill in enumerate(skills, 1)]


def record(run_id: str, step: str, skill: str, **changes: Any) -> dict[str, Any]:
    """The example code-audit record, moved to another run, step and skill."""
    data = copy.deepcopy(AUDIT)
    data.update(run=run_id, step=step, skill=skill)
    data["input"]["reads"] = [r for r in ("00-plan.json", "01-codebase-map.json") if r[:2] < step]
    data.update(changes)
    return data


def write(path: Path, data: Any) -> Path:
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def assert_run_json_valid(folder: Path) -> dict[str, Any]:
    result = record_check.check_file(folder / "run.json")
    assert result["ok"], result["problems"]
    data: dict[str, Any] = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    return data


def new(pages: Path, *args: str) -> Path:
    code, out = cli(pages, "new", "acme-index", "architecture-assessment", *args)
    assert code == 0, out
    return Path(out["folder"])


# ---------------------------------------------------------------------------- the whole life of a run


def test_new_add_two_records_status_and_close(tmp_path: Path) -> None:
    pages = tmp_path / "pages"
    printed = write(tmp_path / "profile.json", {"status": "ok", "repo": "/elsewhere/acme-index", "name": "default"})
    printed.write_text(json.dumps({**json.loads(printed.read_text()), "profile": SETTINGS}), encoding="utf-8")
    code, out = cli(
        pages, "new", "acme-index", "architecture-assessment", "--level", "epic", "--profile-json", str(printed)
    )
    assert code == 0, out
    folder = Path(out["folder"])
    run_id = out["run"]
    assert folder == pages.resolve() / "acme-index" / "runs" / run_id
    assert out["run_json"] == str(folder / "run.json") and (folder / "records").is_dir()
    assert run_id[16:] == "architecture-assessment" and len(run_id) == 16 + len("architecture-assessment")
    run = assert_run_json_valid(folder)
    assert run["status"] == "planned" and run["level"] == "epic" and run["records"] == []
    assert next(iter(run)) == "schema" and run["schema"] == record_check.schema_version(
        record_check.Schemas(ROOT / "shared")
    )  # the version record_check.py writes to, first
    assert run["profile"] == {"name": "default", "settings": SETTINGS}  # the profile, never the repository's path
    assert run["cost"] == {"tokens": 0, "money": 0.0, "currency": "USD", "minutes": 0.0}

    code, out = cli(pages, "add", str(folder), str(write(tmp_path / "plan.json", plan(run_id))))
    assert (code, out["kind"], out["status"]) == (0, "plan", "running"), out
    assert out["warnings"] == ["run.level: epic becomes architecture, the level the plan set"]
    assert (folder / "records" / "00-plan.json").read_text(encoding="utf-8") == (tmp_path / "plan.json").read_text()
    assert assert_run_json_valid(folder)["level"] == "architecture"

    first = record(run_id, "01", "codebase-map", next={"skill": "code-audit", "why": "Read the code next."})
    code, out = cli(pages, "add", str(folder), str(write(tmp_path / "first.json", first)))
    assert (code, out["record"], out["warnings"]) == (0, str(folder / "records" / "01-codebase-map.json"), []), out
    assert_run_json_valid(folder)

    blocked = record(run_id, "02", "code-audit", status="blocked", open=["The embedder's repository is private."])
    code, out = cli(pages, "add", str(folder), str(write(tmp_path / "second.json", blocked)))
    assert (code, out["status"]) == (0, "blocked"), out
    run = assert_run_json_valid(folder)
    assert run["records"] == ["00-plan.json", "01-codebase-map.json", "02-code-audit.json"]
    assert run["cost"] == {"tokens": 38000 + 2 * 212000, "money": 6.2, "currency": "USD", "minutes": 45.5}

    code, out = cli(pages, "status", str(folder))
    assert code == 0 and out["ok"] and out["problems"] == []
    assert (out["run"], out["status"], out["level"]) == (run_id, "blocked", "architecture")
    reply = run_cli(pages, "reply", str(folder))
    assert (reply.returncode, reply.stdout) == (0, out["reply"] + "\n")
    assert [r["file"] for r in out["records"]] == run["records"]
    assert out["last"] == {"file": "02-code-audit.json", "step": "02", "skill": "code-audit", "status": "blocked"}
    assert out["next"] == {**AUDIT["next"], "from": "02-code-audit.json"}
    assert [s["skill"] for s in out["remaining"]] == ["dependency-audit", "arch-c4", "test-gap"]
    assert out["waiting"] == ["02-code-audit.json"]
    assert out["open"] == [
        {"file": "00-plan.json", "item": PLAN["open"][0]},
        {"file": "01-codebase-map.json", "item": AUDIT["open"][0]},
        {"file": "02-code-audit.json", "item": "The embedder's repository is private."},
    ]
    assert out["cost"] == run["cost"] and out["estimate"] == PLAN["estimate"]

    code, out = cli(pages, "close", str(folder), "--status", "cancelled")
    assert (code, out["status"]) == (0, "cancelled"), out
    run = assert_run_json_valid(folder)
    assert run["status"] == "cancelled" and "ended" in run
    code, out = cli(pages, "add", str(folder), str(write(tmp_path / "third.json", record(run_id, "03", "test-gap"))))
    assert (code, out["problems"]) == (1, ["run: closed as cancelled; it takes no more records"])
    code, out = cli(pages, "close", str(folder), "--status", "cancelled")
    assert (code, out["problems"]) == (1, ["run: already closed as cancelled"])
    assert sorted(p.name for p in folder.rglob("*")) == [
        "00-plan.json",
        "01-codebase-map.json",
        "02-code-audit.json",
        "records",
        "run.json",
    ]  # nothing else written, no temporary file left


def test_close_done_requires_every_planned_record_even_before_run_json_catches_up(tmp_path: Path) -> None:
    folder = new(tmp_path)
    wanted = plan(folder.name, steps=steps_for("inventory", "review"))
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "plan.json", wanted)))[0] == 0
    before = (folder / "run.json").read_bytes()

    def refused(*labels: str) -> None:
        code, out = cli(tmp_path, "close", str(folder), "--status", "done")
        assert code == 1 and out["ok"] is False and "writes" not in out
        assert out["problems"][-1] == (
            f"run: unfinished steps: {', '.join(labels)}. Run them, close as blocked with --reason,"
            " or take the plan back to the planner."
        )
        assert (folder / "run.json").read_bytes() == before

    refused("01 inventory (no valid record)", "02 review (no valid record)")
    records = folder / "records"
    write(records / "01-inventory.json", record(folder.name, "01", "inventory"))
    refused("02 review (no valid record)")
    wrong = write(records / "02-other.json", record(folder.name, "02", "other"))
    refused("02 review (no valid record)")
    wrong.unlink()
    write(records / "02-review.json", record(folder.name, "02", "review", status="invalid"))
    refused("02 review (no valid record)")
    write(records / "02-review.json", record(folder.name, "02", "review"))
    # The file tool wrote the records. A read-only shell returns the final run.json for that tool to save (#79).
    folder.chmod(0o555)
    try:
        code, out = cli(tmp_path, "close", str(folder), "--status", "done")
    finally:
        folder.chmod(0o755)
    assert code == 1 and out["written"] is False and json.loads(out["writes"][0]["content"])["status"] == "done"
    code, out = cli(tmp_path, "close", str(folder), "--status", "done")
    assert code == 0 and out["status"] == assert_run_json_valid(folder)["status"] == "done"


@pytest.mark.parametrize("status", ["blocked", "needs-approval"])
def test_close_done_uses_the_latest_attempt_of_a_planned_skill(tmp_path: Path, status: str) -> None:
    folder = new(tmp_path)
    wanted = plan(folder.name, steps=steps_for("inventory", "review"))
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "plan.json", wanted)))[0] == 0
    for step, skill, result in [("01", "inventory", status), ("02", "review", "done")]:
        source = write(tmp_path / "step.json", record(folder.name, step, skill, status=result))
        assert cli(tmp_path, "add", str(folder), str(source))[0] == 0
    code, out = cli(tmp_path, "close", str(folder), "--status", "done")
    assert code == 1 and f"01 inventory ({status})" in out["problems"][0]
    source = write(tmp_path / "retry.json", record(folder.name, "03", "inventory"))
    assert cli(tmp_path, "add", str(folder), str(source))[0] == 0
    assert cli(tmp_path, "close", str(folder), "--status", "done")[0] == 0


def test_close_done_refuses_a_run_whose_plan_is_gone(tmp_path: Path) -> None:
    folder = new(tmp_path)
    wanted = plan(folder.name, steps=steps_for("inventory"))
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "plan.json", wanted)))[0] == 0
    (folder / "records" / "00-plan.json").unlink()
    code, out = cli(tmp_path, "close", str(folder), "--status", "done")
    assert code == 1 and any("00-plan.json" in problem for problem in out["problems"]), out
    assert json.loads((folder / "run.json").read_text())["status"] != "done"
    assert cli(tmp_path, "close", str(folder), "--status", "cancelled")[0] == 0


def test_close_done_without_a_plan(tmp_path: Path) -> None:
    folder = new(tmp_path)
    source = write(tmp_path / "step.json", record(folder.name, "01", "inventory", status="needs-approval"))
    assert cli(tmp_path, "add", str(folder), str(source))[0] == 0
    assert cli(tmp_path, "close", str(folder), "--status", "done")[0] == 0


def test_new_records_the_commit_of_the_working_copy_it_is_given(tmp_path: Path) -> None:
    """--git names the repository's working copy: run.json records the commit it is at, so the report of a run of one
    skill names it; a folder git cannot read leaves the commit out with a warning, and run.json never holds the path."""
    repo = tmp_path / "acme-index"
    repo.mkdir()

    def git(*args: str) -> str:
        who = ["-c", "user.name=Ana Example", "-c", "user.email=ana@example.com"]
        done = subprocess.run(["git", *who, *args], cwd=repo, capture_output=True, text=True, check=True, timeout=60)
        return done.stdout.strip()

    git("init", "-q")
    (repo / "README.md").write_text("acme-index\n", encoding="utf-8")
    git("add", "README.md")
    git("commit", "-q", "-m", "Start")
    head = git("rev-parse", "HEAD")
    pages = tmp_path / "pages"
    code, out = cli(pages, "new", "acme-index", "code-audit", "--level", "architecture", "--git", str(repo))
    assert (code, out["commit"], out["warnings"]) == (0, head, []), out
    run = assert_run_json_valid(Path(out["folder"]))
    assert run["commit"] == head and list(run)[:5] == ["schema", "run", "process", "repo", "commit"]
    assert str(tmp_path) not in json.dumps(run)

    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    code, out = cli(pages, "new", "acme-index", "code-audit", "--git", str(plain))
    assert (code, out["commit"]) == (0, None), out
    assert out["warnings"][0].startswith("commit: not recorded, not-a-repo: not a git working copy"), out
    assert "commit" not in assert_run_json_valid(Path(out["folder"]))
    code, out = cli(pages, "new", "acme-index", "code-audit")
    assert (code, out["commit"], out["warnings"]) == (0, None, []), out  # without --git nothing is asked of git


def test_the_default_pages_folder_is_claude_pages_in_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CLAUDE_PAGES_DIR", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert rf.pages_dir() == tmp_path.resolve() / "claude-pages"
    monkeypatch.setenv("CLAUDE_PAGES_DIR", "")
    assert rf.pages_dir() == tmp_path.resolve() / "claude-pages"
    monkeypatch.setenv("CLAUDE_PAGES_DIR", str(tmp_path / "work"))
    assert rf.pages_dir() == tmp_path.resolve() / "work"


# ---------------------------------------------------------------------------- the run id


def test_a_clash_in_the_same_minute_adds_2_then_3(tmp_path: Path) -> None:
    check = rf.Check()
    made = [rf.new_run(tmp_path, "acme-index", "take-over", None, {"name": "default"}, NOW, check) for _ in range(3)]
    assert [m["run"] for m in made] == [
        "2026-11-29-1015-take-over",
        "2026-11-29-1015-take-over-2",
        "2026-11-29-1015-take-over-3",
    ]
    for m in made:
        run = assert_run_json_valid(Path(m["folder"]))
        assert (run["run"], run["started"]) == (m["run"], "2026-11-29T10:15:07+01:00")
    later = rf.new_run(tmp_path, "acme-index", "take-over", None, {"name": "default"}, NOW.replace(minute=16), check)
    assert later["run"] == "2026-11-29-1016-take-over"


@pytest.mark.parametrize(
    ("repo", "process", "problem"),
    [
        ("../acme", "take-over", "repo: '../acme' must be the repository's name, not a path"),
        ("acme/index", "take-over", "repo: 'acme/index' must be the repository's name, not a path"),
        ("acme-index", "Take Over", "process: 'Take Over' must be a template or skill name"),
    ],
)
def test_new_refuses_a_path_for_a_repo_and_a_bad_process_name(
    tmp_path: Path, repo: str, process: str, problem: str
) -> None:
    code, out = cli(tmp_path, "new", repo, process)
    assert code == 1 and out["problems"][0].startswith(problem)
    assert list(tmp_path.iterdir()) == []


def test_new_takes_a_fixed_id_and_refuses_a_bad_or_taken_one(tmp_path: Path) -> None:
    code, out = cli(tmp_path, "new", "acme-shop", "bugfix", "--id", "2026-01-01-0000-bugfix")
    assert code == 0 and out["run"] == "2026-01-01-0000-bugfix"
    folder = Path(out["folder"])
    assert folder.name == "2026-01-01-0000-bugfix"
    assert json.loads((folder / "run.json").read_text())["run"] == "2026-01-01-0000-bugfix"
    code, out = cli(tmp_path, "new", "acme-shop", "bugfix", "--id", "2026-01-01-0000-bugfix")
    assert code == 1 and out["problems"] == ["id: 2026-01-01-0000-bugfix exists"]
    code, out = cli(tmp_path, "new", "acme-shop", "bugfix", "--id", "2026-01-01-0000-other")
    assert code == 1 and out["problems"][0].startswith("id: ")


def test_new_refuses_a_profile_the_schema_refuses_and_makes_no_folder(tmp_path: Path) -> None:
    bad = write(tmp_path / "profile.json", {"name": "default", "settings": {"git": {"merge": "fast-forward"}}})
    code, out = cli(tmp_path / "pages", "new", "acme-index", "take-over", "--profile-json", str(bad))
    assert code == 1 and "run.profile.settings.git.merge: must be one of squash, merge, rebase" in out["problems"]
    assert not (tmp_path / "pages").exists()


# ---------------------------------------------------------------------------- what add refuses


def test_an_invalid_record_is_refused_and_nothing_changes(tmp_path: Path) -> None:
    folder = new(tmp_path)
    run_id = folder.name
    before = (folder / "run.json").read_text(encoding="utf-8")
    broken = record(run_id, "01", "codebase-map")
    del broken["findings"][0]["where"]
    code, out = cli(tmp_path, "add", str(folder), str(write(tmp_path / "broken.json", broken)))
    assert (code, out["ok"], out["problems"]) == (1, False, ["record.findings[0].where: missing"])
    code, out = cli(
        tmp_path, "add", str(folder), str(write(tmp_path / "other.json", record("2026-01-01-0900-x", "01", "x")))
    )
    assert code == 1 and out["problems"] == [f"record.run: 2026-01-01-0900-x is another run; this folder is {run_id}"]
    (tmp_path / "text.json").write_text("{", encoding="utf-8")
    code, out = cli(tmp_path, "add", str(folder), str(tmp_path / "text.json"))
    assert code == 1 and out["problems"][0].startswith("record: not JSON:")
    code, out = cli(tmp_path, "add", str(folder), str(folder / "run.json"))
    assert code == 1 and out["problems"] == ["record: this is a run.json, not a step record or a plan"]
    assert list((folder / "records").iterdir()) == []
    assert (folder / "run.json").read_text(encoding="utf-8") == before


def test_a_duplicate_step_is_refused(tmp_path: Path) -> None:
    folder = new(tmp_path)
    run_id = folder.name
    code, _ = cli(tmp_path, "add", str(folder), str(write(tmp_path / "a.json", record(run_id, "02", "code-audit"))))
    assert code == 0
    for skill in ("code-audit", "dependency-audit"):
        code, out = cli(tmp_path, "add", str(folder), str(write(tmp_path / "b.json", record(run_id, "02", skill))))
        assert code == 1
        assert out["problems"] == ["record.step: step 02 is already in the run, records/02-code-audit.json"]
    code, out = cli(tmp_path, "add", str(folder), str(folder / "records" / "02-code-audit.json"))
    assert code == 1 and out["problems"] == ["record: records/02-code-audit.json is already added"]
    assert assert_run_json_valid(folder)["records"] == ["02-code-audit.json"]


def test_a_record_written_into_records_is_added_in_place(tmp_path: Path) -> None:
    folder = new(tmp_path)
    write(folder / "records" / "01-codebase-map.json", record(folder.name, "01", "codebase-map"))
    code, out = cli(tmp_path, "add", str(folder), str(folder / "records" / "01-codebase-map.json"))
    assert code == 0 and out["records"] == ["01-codebase-map.json"], out
    misnamed = write(folder / "records" / "map.json", record(folder.name, "02", "code-audit"))
    code, out = cli(tmp_path, "add", str(folder), str(misnamed))
    assert code == 1 and "lies in records/ under another name than 02-code-audit.json" in out["problems"][0]


def test_a_time_later_than_the_clock_is_refused_and_one_read_from_it_is_taken(tmp_path: Path) -> None:
    """A step reads started and ended from the clock (date -Iseconds). The workflow script's first real run had a step
    end at 11:57:00, after the run had closed at 11:53:37: a time worked out instead of read. add refuses it, and
    corrects nothing, so the step that wrote the record fixes it."""
    folder = new(tmp_path)
    run_id = folder.name
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "p.json", plan(run_id))))[0] == 0
    clock = datetime.datetime.now().astimezone()
    ahead = (clock + datetime.timedelta(minutes=5)).isoformat(timespec="seconds")
    code, out = cli(
        tmp_path, "add", str(folder), str(write(tmp_path / "a.json", record(run_id, "01", "x", ended=ahead)))
    )
    assert code == 1 and len(out["problems"]) == 1, out
    problem = out["problems"][0]
    assert problem.startswith(f"record.ended: {ahead} is later than the clock") and "date -Iseconds" in problem
    assert not (folder / "records" / "01-x.json").exists()
    assert json.loads((folder / "run.json").read_text(encoding="utf-8"))["records"] == ["00-plan.json"]
    read = clock.isoformat(timespec="seconds")  # as date -Iseconds prints it
    code, out = cli(
        tmp_path, "add", str(folder), str(write(tmp_path / "b.json", record(run_id, "01", "x", ended=read)))
    )
    assert code == 0, out
    early = datetime.datetime(2026, 11, 29, 10, 20, tzinfo=datetime.timezone(datetime.timedelta(hours=1)))
    late = record(run_id, "02", "code-audit", started="2026-11-29T10:30:00+01:00", ended="2026-11-29T10:40:00+01:00")
    with pytest.raises(rf.Refused) as refused:
        rf.add_record(folder, write(tmp_path / "c.json", late), rf.Check(), early)
    assert [p.split(":")[0] for p in refused.value.problems] == ["record.started", "record.ended"]


def test_a_record_in_another_currency_is_refused(tmp_path: Path) -> None:
    folder = new(tmp_path)
    code, _ = cli(
        tmp_path, "add", str(folder), str(write(tmp_path / "a.json", record(folder.name, "01", "codebase-map")))
    )
    assert code == 0
    euro = record(folder.name, "02", "code-audit", cost={"tokens": 1, "money": 1.0, "currency": "EUR", "minutes": 1})
    code, out = cli(tmp_path, "add", str(folder), str(write(tmp_path / "b.json", euro)))
    assert code == 1 and out["problems"] == ["cost: the records are priced in EUR, USD; a run sums one"]


def test_cost_writes_what_the_runner_measured_into_the_record_and_the_totals(tmp_path: Path) -> None:
    """A subagent cannot see its own usage, so its record says 0 tokens; the runner sets them after the step."""
    folder = new(tmp_path)
    run_id = folder.name
    source = write(tmp_path / "plan.json", plan(run_id, steps=PLAN["steps"][:1]))
    assert cli(tmp_path, "add", str(folder), str(source))[0] == 0
    zero = record(run_id, "01", "codebase-map", cost={"tokens": 0, "money": 0, "minutes": 14.5})
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "zero.json", zero)))[0] == 0

    code, out = cli(tmp_path, "cost", str(folder), "01", "--tokens", "187400")
    assert code == 0, out
    assert out["before"] == {"tokens": 0, "money": 0, "minutes": 14.5}
    assert out["cost"] == {"tokens": 187400, "money": 0, "minutes": 14.5}  # money and minutes kept when not given
    assert out["run_cost"] == {"tokens": 38000 + 187400, "money": 0.4, "currency": "USD", "minutes": 19.0}
    path = folder / "records" / "01-codebase-map.json"
    assert out["record"] == str(path) and record_check.check_file(path)["ok"]
    assert json.loads(path.read_text(encoding="utf-8"))["cost"]["tokens"] == 187400
    assert assert_run_json_valid(folder)["cost"] == out["run_cost"]

    code, out = cli(tmp_path, "cost", str(folder), "01", "--tokens", "190000", "--money", "1.9", "--minutes", "12")
    assert code == 0 and out["cost"] == {"tokens": 190000, "money": 1.9, "minutes": 12.0}, out
    code, out = cli(tmp_path, "status", str(folder))
    assert code == 0 and out["cost"]["tokens"] == 38000 + 190000 and out["problems"] == []

    for args, problem in [
        (("02", "--tokens", "1"), "cost: no record of step 02 in records/; the step adds its record first"),
        (("00", "--tokens", "1"), "cost: step 00 is the plan; its cost is the planner's, not a step's"),
        (("1", "--tokens", "1"), "cost: step '1' must be the record's two digits"),
        (("01", "--tokens", "-5"), "cost: tokens, money and minutes are never negative"),
    ]:
        code, out = cli(tmp_path, "cost", str(folder), *args)
        assert (code, out["problems"]) == (1, [problem])
    assert cli(tmp_path, "close", str(folder), "--status", "done")[0] == 0
    code, out = cli(tmp_path, "cost", str(folder), "01", "--tokens", "1")
    assert (code, out["problems"]) == (1, ["run: closed as done; its records stay as they are"])
    assert json.loads(path.read_text(encoding="utf-8"))["cost"]["tokens"] == 190000


FIX = ROOT / "plugins" / "software-engineering" / "skills" / "fix" / "references" / "example-record.json"


def executor_record(run_id: str) -> dict[str, Any]:
    """fix's example record, moved to another run: its branch and publish commands follow the run id."""
    data: dict[str, Any] = json.loads(FIX.read_text(encoding="utf-8").replace("2026-11-06-1215-fix", run_id))
    return data


def test_publication_handoff_before_and_after_approval_and_a_publication_receipt(tmp_path: Path) -> None:
    folder = new(tmp_path)

    def publication() -> str:
        return str(cli(tmp_path, "status", str(folder))[1]["handoff"]["publication"])

    unknown = "Pushed: unverified. Pull request opened: unverified. Merged: unverified."
    assert publication() == unknown
    approvals = [*PLAN["approvals"], {"point": "merge", "status": "pending"}]
    source = write(tmp_path / "plan.json", plan(folder.name, steps=steps_for("fix"), approvals=approvals))
    assert cli(tmp_path, "add", str(folder), str(source))[0] == 0
    branch = f"run/{folder.name}"
    commands = [f"git push origin {branch}", f"gh pr create --head {branch}"]
    proposal = {"title": "Correct palette", "body": "Keep indigo.", "commands": commands}
    work = {"branch": branch, "files": ["palette.py"], "tests": [], "publish": proposal}
    source = write(tmp_path / "record.json", record(folder.name, "01", "fix", work=work))
    assert cli(tmp_path, "add", str(folder), str(source))[0] == 0
    assert cli(tmp_path, "status", str(folder))[1]["digest"]["changes"] == (
        f"The checkout is unchanged; executor work is only on {branch} (1 file(s) changed). "
        "The run wrote only to its run folder."
    )
    assert publication() == (
        "Pushed: no. Pull request opened: no. Merged: no. The pull request waits for the person's merge approval."
    )
    assert cli(tmp_path, "approve", str(folder), "--point", "merge", "--by", "reviewer")[0] == 0
    assert publication() == unknown
    url = "https://forge.example/palette/pull/84"
    assert cli(tmp_path, "published", str(folder), "01", "--url", url)[0] == 0
    assert cli(tmp_path, "close", str(folder), "--status", "done")[0] == 0
    assert publication() == f"Pushed: yes. Pull request opened: yes ({url}). Merged: unverified."
    (folder / "records" / "01-fix.json").unlink()
    assert publication() == unknown
    assert "Repository changes unverified." in cli(tmp_path, "status", str(folder))[1]["digest"]["changes"]


def test_blocked_handoff_before_registration_and_without_a_blocked_record(tmp_path: Path) -> None:
    folder = new(tmp_path / "run archive")
    source = write(tmp_path / "plan.json", plan(folder.name))
    assert cli(tmp_path, "add", str(folder), str(source))[0] == 0
    step = record(folder.name, "01", "palette", status="blocked", open=["Which swatch should be used?"])
    step["verdict"]["text"] = "Two swatches share a name."
    path = write(folder / "records" / "01-palette.json", step)
    code, status = cli(tmp_path, "status", str(folder))
    assert code == 0 and status["status"] == "running"
    handoff = status["handoff"]
    assert handoff["blocker"] == "Step 01 (palette): Two swatches share a name. Which swatch should be used?"
    assert handoff["next"] == f"/workflows:plan '{folder}'"
    assert "went back to the planner" in handoff["decision"] and "until your yes" in handoff["decision"]
    assert handoff["publication"] == "Pushed: no. Pull request opened: no. Merged: no."
    assert status["reply"].split("\n\n")[:5] == [
        f"Blocked: {handoff['blocker']}",
        f"Next: `/workflows:plan '{folder}'`",
        handoff["decision"],
        handoff["publication"],
        status["digest"]["changes"],
    ]
    path.unlink()
    reason = "Step 01 palette gate: the reference swatch is missing."
    assert cli(tmp_path, "close", str(folder), "--status", "blocked", "--reason", reason)[0] == 0
    assert cli(tmp_path, "status", str(folder))[1]["handoff"]["blocker"] == reason
    step.update(status="done")
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "resolved.json", step)))[0] == 0
    assert "blocker" not in cli(tmp_path, "status", str(folder))[1]["handoff"]


def test_a_close_that_cannot_write_still_prints_the_hand_back(tmp_path: Path) -> None:
    """In a shell that may not write files (an eval sandbox) close leaves run.json as it was, exits 1 and still prints
    the hand-back and the reply of the closed run, with the closed run.json for a file tool."""
    folder = new(tmp_path)
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "plan.json", plan(folder.name))))[0] == 0
    before = (folder / "run.json").read_text(encoding="utf-8")
    reason = "Step 01 worktree: the run's worktree could not be made."
    folder.chmod(0o555)
    try:
        code, out = cli(tmp_path, "close", str(folder), "--status", "blocked", "--reason", reason)
    finally:
        folder.chmod(0o755)
    assert code == 1 and out["ok"] is False and out["written"] is False, out
    assert (folder / "run.json").read_text(encoding="utf-8") == before
    assert out["handoff"]["blocker"] == reason and out["reply"].startswith(f"Blocked: {reason}\n\nNext: ")
    assert "went back to the planner" in out["reply"] and "Pushed: no." in out["reply"]
    assert [w["path"] for w in out["writes"]] == [str(folder / "run.json")]
    assert json.loads(out["writes"][0]["content"])["status"] == "blocked"
    (folder / "run.json").write_text(out["writes"][0]["content"], encoding="utf-8")
    assert_run_json_valid(folder)
    assert cli(tmp_path, "status", str(folder))[1]["reply"] == out["reply"]
    code, closed = cli(tmp_path, "close", str(folder), "--status", "cancelled")
    assert code == 0 and closed["written"] is True and "blocker" not in closed["handoff"]


def test_add_cost_and_approve_that_cannot_write_give_the_writes_for_a_file_tool(tmp_path: Path) -> None:
    """A record the step wrote into records/ itself is taken when only run.json cannot be written: add exits 1 with
    written false and run.json's new content; written with a file tool, the run is where add would have left it."""
    folder = new(tmp_path)
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "plan.json", plan(folder.name))))[0] == 0
    step = write(folder / "records" / "01-codebase-map.json", record(folder.name, "01", "codebase-map"))
    for read_only in (folder, folder / "records"):
        read_only.chmod(0o555)
    try:
        code, out = cli(tmp_path, "add", str(folder), str(step))
        cost = cli(tmp_path, "cost", str(folder), "01", "--tokens", "1200")
    finally:
        for read_only in (folder, folder / "records"):
            read_only.chmod(0o755)
    assert code == 1 and out["ok"] is False and out["written"] is False, out
    assert [w["path"] for w in out["writes"]] == [str(folder / "run.json")]
    assert "write each of writes" in out["problems"][-1]
    assert cost[0] == 1 and [w["path"] for w in cost[1]["writes"]] == [str(step), str(folder / "run.json")]
    (folder / "run.json").write_text(out["writes"][0]["content"], encoding="utf-8")
    assert assert_run_json_valid(folder)["records"] == ["00-plan.json", "01-codebase-map.json"]
    code, out = cli(tmp_path, "add", str(folder), str(step))
    assert code == 1 and "already added" in json.dumps(out["problems"])
    assert cli(tmp_path, "cost", str(folder), "01", "--tokens", "1200")[1]["written"] is True


def test_published_writes_the_pull_requests_address_into_the_executors_record(tmp_path: Path) -> None:
    """After the merge approval the runner opens the pull request from work.publish; its address goes into the
    executor's record (work.pull_request), and the report shows it instead of the one still waiting."""
    folder = new(tmp_path)
    run_id = folder.name
    source = write(tmp_path / "plan.json", plan(run_id, steps=steps_for("fix", "code-audit")))
    assert cli(tmp_path, "add", str(folder), str(source))[0] == 0
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "fix.json", executor_record(run_id))))[0] == 0
    audit = record(run_id, "02", "code-audit")
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "audit.json", audit)))[0] == 0
    url = "https://github.example.com/acme/acme-orders/pull/15"

    for args, problem in [
        (("03", "--url", url), "published: no record of step 03 in records/; the executor adds its record first"),
        (("00", "--url", url), "published: step '00' must be the two digits of an executor's record, not the plan"),
        (("01", "--url", "pull 15"), "published: 'pull 15' is not the pull request's http(s) address"),
        (
            ("02", "--url", url),
            "records/02-code-audit.json: no work.publish; only an executor's record holds a pull "
            "request for the runner",
        ),
    ]:
        code, out = cli(tmp_path, "published", str(folder), *args)
        assert (code, out["problems"]) == (1, [problem])

    code, out = cli(tmp_path, "published", str(folder), "01", "--url", url)
    assert code == 0 and out["pull_request"] == url, out
    path = folder / "records" / "01-fix.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["work"]["pull_request"] == url and data["work"]["publish"]["commands"]
    assert record_check.check_file(path)["ok"]
    assert cli(tmp_path, "published", str(folder), "01", "--url", url)[0] == 0, "the same address again is no change"
    code, out = cli(tmp_path, "published", str(folder), "01", "--url", url + "6")
    assert code == 1 and "already" in out["problems"][0]

    report = load(ROOT / "shared" / "report.py")
    assert report.main([str(folder)]) == 0
    text = (folder / "report.md").read_text(encoding="utf-8")
    assert url in text, "the report shows the pull request's address"
    assert "git push -u origin" not in text, "the commands are shown only while the pull request waits"

    assert cli(tmp_path, "close", str(folder), "--status", "done")[0] == 0
    code, out = cli(tmp_path, "published", str(folder), "01", "--url", url)
    assert (code, out["problems"]) == (1, ["run: closed as done; its records stay as they are"])


def test_add_warns_about_reads_the_folder_lacks_and_steps_the_plan_lacks(tmp_path: Path) -> None:
    folder = new(tmp_path)
    run_id = folder.name
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "p.json", plan(run_id))))[0] == 0
    code, out = cli(tmp_path, "add", str(folder), str(write(tmp_path / "a.json", record(run_id, "02", "ai-review"))))
    assert code == 0
    assert out["warnings"] == [
        "record.input.reads: 01-codebase-map.json is not in records/",
        "record.skill: the plan gives step 02 to code-audit",
    ]
    code, out = cli(tmp_path, "add", str(folder), str(write(tmp_path / "b.json", record(run_id, "07", "cloud-review"))))
    assert code == 0 and "record.step: the plan has no step 07" in out["warnings"]


def test_a_plan_waiting_for_approval_and_a_run_closed_blocked_that_reopens(tmp_path: Path) -> None:
    folder = new(tmp_path)
    run_id = folder.name
    waiting = plan(run_id, status="needs-approval", approvals=[{"point": "plan", "status": "pending"}])
    code, out = cli(tmp_path, "add", str(folder), str(write(tmp_path / "p.json", waiting)))
    assert (code, out["status"]) == (0, "needs-approval")
    code, out = cli(tmp_path, "status", str(folder))
    assert out["waiting"] == ["00-plan.json"] and out["next"] is None
    assert cli(tmp_path, "close", str(folder), "--status", "blocked")[0] == 0
    assert "ended" in assert_run_json_valid(folder)
    assert cli(tmp_path, "approve", str(folder), "--by", "person")[0] == 0
    code, out = cli(tmp_path, "add", str(folder), str(write(tmp_path / "a.json", record(run_id, "01", "codebase-map"))))
    assert (code, out["status"]) == (0, "running")
    run = assert_run_json_valid(folder)
    assert run["status"] == "running" and "ended" not in run


def waiting_plan(run_id: str, **changes: Any) -> dict[str, Any]:
    return plan(run_id, status="needs-approval", approvals=[{"point": "plan", "status": "pending"}], **changes)


def test_approve_marks_the_plan_approved_and_the_run_approved(tmp_path: Path) -> None:
    folder = new(tmp_path)
    run_id = folder.name
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "p.json", waiting_plan(run_id))))[0] == 0
    step = write(tmp_path / "a.json", record(run_id, "01", "codebase-map"))
    code, out = cli(tmp_path, "add", str(folder), str(step))
    assert code == 1 and out["problems"] == [
        "record: the plan waits for the person's approval; run_folder.py approve first"
    ]
    code, out = cli(tmp_path, "approve", str(folder), "--by", "person", "--note", "Go ahead.")
    assert code == 0 and (out["point"], out["status"]) == ("plan", "approved")
    saved = json.loads((folder / "records" / "00-plan.json").read_text(encoding="utf-8"))
    assert saved["status"] == "done" and saved["approvals"] == [
        {"point": "plan", "status": "approved", "at": out["at"], "note": "Approved by person. Go ahead."}
    ]
    assert record_check.check_file(folder / "records" / "00-plan.json")["ok"]
    assert assert_run_json_valid(folder)["status"] == "approved"
    assert cli(tmp_path, "status", str(folder))[1]["waiting"] == []
    code, out = cli(tmp_path, "approve", str(folder), "--by", "person")
    assert code == 1 and out["problems"] == ["approve: the approval point plan is already approved; nothing pending"]
    assert cli(tmp_path, "add", str(folder), str(step))[1]["status"] == "running"


def test_approve_at_a_later_point_and_its_refusals(tmp_path: Path) -> None:
    folder = new(tmp_path)
    run_id = folder.name
    code, out = cli(tmp_path, "approve", str(folder), "--by", "person")
    assert code == 1 and "the run has no plan" in out["problems"][0]
    approvals = [{"point": "plan", "status": "approved"}, {"point": "level", "status": "pending", "note": "After 05."}]
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "p.json", plan(run_id, approvals=approvals))))[0] == 0
    code, out = cli(tmp_path, "approve", str(folder), "--by", " ")
    assert code == 1 and out["problems"] == ["approve: --by names who approved"]
    code, out = cli(tmp_path, "approve", str(folder), "--by", "person", "--point", "merge")
    assert code == 1 and out["problems"] == ["approve: the approval point merge is not in the plan; nothing pending"]
    code, out = cli(tmp_path, "approve", str(folder), "--by", "the lead", "--point", "level")
    assert (code, out["status"]) == (0, "running")
    saved = json.loads((folder / "records" / "00-plan.json").read_text(encoding="utf-8"))
    assert saved["approvals"][1]["note"] == "After 05. Approved by the lead."
    assert cli(tmp_path, "close", str(folder), "--status", "cancelled")[0] == 0
    code, out = cli(tmp_path, "approve", str(folder), "--by", "person", "--point", "level")
    assert code == 1 and out["problems"] == ["run: closed as cancelled; nothing to approve"]


def test_an_approval_after_a_step_holds_the_next_step_and_the_close(tmp_path: Path) -> None:
    folder = new(tmp_path)
    run_id = folder.name
    approvals = [
        {"point": "plan", "status": "approved"},
        {"point": "scope", "status": "pending", "note": "After step 01 (01-codebase-map.json). The person accepts."},
        {"point": "merge", "status": "pending", "note": "After step 02 (02-code-audit.json). The merge is theirs."},
    ]
    source = write(tmp_path / "p.json", plan(run_id, steps=PLAN["steps"][:2], approvals=approvals))
    assert cli(tmp_path, "add", str(folder), str(source))[0] == 0
    assert (
        cli(tmp_path, "add", str(folder), str(write(tmp_path / "a.json", record(run_id, "01", "codebase-map"))))[0] == 0
    )
    status = cli(tmp_path, "status", str(folder))[1]
    assert (
        status["approvals"]
        == status["digest"]["approvals"]
        == [
            {"point": "scope", "note": approvals[1]["note"], "after": "01", "due": True},
            {"point": "merge", "note": approvals[2]["note"], "after": "02", "due": False},
        ]
    )
    assert status["reply"].startswith(
        f"{status['handoff']['publication']}\n\n{status['digest']['changes']}\n\n"
        f"### Waiting for your approval\n\n- scope: {approvals[1]['note']}\n\n| Step |"
    )
    assert approvals[2]["note"] not in status["reply"]
    step = write(tmp_path / "b.json", record(run_id, "02", "code-audit"))
    code, out = cli(tmp_path, "add", str(folder), str(step))
    assert code == 1 and out["problems"] == [
        "record: the scope approval after step 01 waits for the person; run_folder.py approve --point scope first"
    ]
    assert cli(tmp_path, "approve", str(folder), "--by", "person", "--point", "scope")[0] == 0
    assert cli(tmp_path, "add", str(folder), str(step))[0] == 0
    code, out = cli(tmp_path, "close", str(folder), "--status", "done")
    assert code == 1 and out["problems"] == [
        "run: the merge approval waits for the person; approve it first, or leave the run open"
    ]
    assert cli(tmp_path, "approve", str(folder), "--by", "person", "--point", "merge")[0] == 0
    assert cli(tmp_path, "status", str(folder))[1]["approvals"] == []
    assert cli(tmp_path, "close", str(folder), "--status", "done")[0] == 0


def test_a_plan_waiting_for_approval_is_replaced_until_it_is_approved(tmp_path: Path) -> None:
    folder = new(tmp_path)
    run_id = folder.name
    assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "p.json", waiting_plan(run_id))))[0] == 0
    second = waiting_plan(run_id, open=["Changed after the person's first look."])
    code, out = cli(tmp_path, "add", str(folder), str(write(tmp_path / "p2.json", second)))
    assert code == 0 and out["warnings"] == [
        "plan: replaces records/00-plan.json, which was still waiting for approval"
    ]
    assert json.loads((folder / "records" / "00-plan.json").read_text(encoding="utf-8"))["open"] == second["open"]
    assert assert_run_json_valid(folder)["records"] == ["00-plan.json"]
    assert cli(tmp_path, "approve", str(folder), "--by", "person")[0] == 0
    code, out = cli(tmp_path, "add", str(folder), str(write(tmp_path / "p3.json", waiting_plan(run_id))))
    assert code == 1 and out["problems"] == ["plan.step: step 00 is already in the run, records/00-plan.json"]


def test_a_folder_without_run_json_exits_2(tmp_path: Path) -> None:
    for args in (("status", str(tmp_path)), ("close", str(tmp_path), "--status", "done")):
        code, err = cli(tmp_path, *args)
        assert code == 2 and "not a run folder (no run.json)" in err
    code, err = cli(tmp_path, "add", str(tmp_path), str(tmp_path / "x.json"))
    assert code == 2 and "not a run folder" in err


# ---------------------------------------------------------------------------- status and list


@pytest.mark.parametrize("missing", [True, False], ids=["missing-folder", "unreadable-run-json"])
def test_reply_refuses_the_same_folder_as_status(tmp_path: Path, missing: bool) -> None:
    folder = tmp_path / "run"
    if not missing:
        folder.mkdir()
        (folder / "run.json").write_text("{", encoding="utf-8")
    code, error = cli(tmp_path, "status", str(folder))
    assert code == 2
    reply = run_cli(tmp_path, "reply", str(folder))
    assert (reply.returncode, reply.stdout, reply.stderr) == (code, "", error)


def test_reply_without_records_has_no_empty_sections(tmp_path: Path) -> None:
    folder = new(tmp_path)
    code, status = cli(tmp_path, "status", str(folder))
    assert code == 0
    assert status["reply"].split("\n\n") == [
        status["handoff"]["publication"],
        status["digest"]["changes"],
        f"Summary: `{folder / 'summary.md'}`",
    ]
    reply = run_cli(tmp_path, "reply", str(folder))
    assert (reply.returncode, reply.stdout) == (0, status["reply"] + "\n")


def test_digest_and_reply_attribute_results_and_high_findings_to_their_step(tmp_path: Path) -> None:
    folder = new(tmp_path)
    plan_file = write(tmp_path / "plan.json", plan(folder.name))
    assert cli(tmp_path, "add", str(folder), str(plan_file))[0] == 0
    finding = {
        "title": "Violet listed twice",
        "severity": "high",
        "where": {"file": "pigments.py", "line": 64},
        "evidence": "Both swatches use key V.",
        "tag": "fact",
    }
    other = {**finding, "where": {"document": "colour-chart.md"}, "tag": "guess"}
    for number, skill, verdict, findings, items in (
        (
            "02",
            "swatches",
            "Two swatches collide.",
            [finding, {**finding, "severity": "low"}, other],
            ["Choose a key."],
        ),
        ("01", "inventory", "Five pigments | listed.\nThree trays checked.", [], []),
    ):
        step = record(folder.name, number, skill, verdict={"text": verdict}, findings=findings, open=items)
        assert cli(tmp_path, "add", str(folder), str(write(tmp_path / "step.json", step)))[0] == 0
    code, status = cli(tmp_path, "status", str(folder))
    assert code == 0
    assert status["digest"] == {
        "steps": [
            {
                "step": "01",
                "skill": "inventory",
                "status": "done",
                "verdict": "Five pigments | listed.\nThree trays checked.",
                "record": "records/01-inventory.json",
                "high": [],
                "open": [],
            },
            {
                "step": "02",
                "skill": "swatches",
                "status": "done",
                "verdict": "Two swatches collide.",
                "record": "records/02-swatches.json",
                "high": [finding, other],
                "open": ["Choose a key."],
            },
        ],
        "approvals": [],
        "changes": "No step recorded a change to the repository. The run wrote only to its run folder.",
    }
    assert status["reply"] == "\n\n".join(
        [
            status["handoff"]["publication"],
            status["digest"]["changes"],
            "| Step | Skill | Status | Verdict | Record |\n"
            "| --- | --- | --- | --- | --- |\n"
            r"| 01 | inventory | done | Five pigments \| listed. Three trays checked. | records/01-inventory.json |"
            "\n| 02 | swatches | done | Two swatches collide. | records/02-swatches.json |",
            "### High findings",
            "- Step 02 (swatches): Violet listed twice. Both swatches use key V. (pigments.py:64)\n"
            "- Step 02 (swatches): Violet listed twice. Both swatches use key V. (colour-chart.md)",
            "### Open",
            "- Step 02 (swatches): Choose a key.",
            f"Summary: `{folder / 'summary.md'}`",
        ]
    )


def test_status_of_the_example_run_matches_its_run_json(tmp_path: Path) -> None:
    code, out = cli(tmp_path, "status", str(EXAMPLE))
    run = json.loads((EXAMPLE / "run.json").read_text(encoding="utf-8"))
    assert code == 0 and out["ok"], out["problems"]
    assert out["cost"] == run["cost"] and [r["file"] for r in out["records"]] == run["records"]
    assert [s["step"] for s in out["remaining"]] == ["01", "03", "04", "05"]


def test_status_reports_a_record_that_fails_its_check(tmp_path: Path) -> None:
    folder = tmp_path / EXAMPLE.name
    shutil.copytree(EXAMPLE, folder)
    broken = record(folder.name, "02", "code-audit", status="finished")
    write(folder / "records" / "02-code-audit.json", broken)
    write(folder / "records" / "03-dependency-audit.json", record("2026-01-01-0900-x", "03", "dependency-audit"))
    shutil.copy(folder / "run.json", folder / "records" / "04-arch-c4.json")
    code, out = cli(tmp_path, "status", str(folder))
    assert code == 1 and not out["ok"]
    reply = run_cli(tmp_path, "reply", str(folder))
    assert (reply.returncode, reply.stdout) == (1, out["reply"] + "\n")
    assert out["problems"] == [
        "records/02-code-audit.json: record.status: must be one of done, blocked, needs-approval",
        "records/03-dependency-audit.json: record.run: 2026-01-01-0900-x is another run",
        "records/04-arch-c4.json: a run.json, not a step record or a plan",
    ]
    assert [r["valid"] for r in out["records"]] == [True, False, False, False]
    assert out["last"]["file"] == "00-plan.json"
    assert out["digest"]["steps"] == [] and "unverified" in out["digest"]["changes"]


def test_list_gives_the_runs_of_a_repo_newest_first(tmp_path: Path) -> None:
    check = rf.Check()
    for minute in (15, 40, 5):
        rf.new_run(tmp_path, "acme-index", "take-over", None, {"name": "default"}, NOW.replace(minute=minute), check)
    rf.new_run(tmp_path, "acme-index", "take-over", None, {"name": "default"}, NOW.replace(minute=40, second=9), check)
    rf.new_run(tmp_path, "acme-other", "take-over", None, {"name": "default"}, NOW, check)
    (tmp_path / "acme-index" / "runs" / "loose-folder").mkdir()
    code, out = cli(tmp_path, "list", "acme-index")
    assert code == 0
    assert [r["run"] for r in out["runs"]] == [
        "2026-11-29-1040-take-over-2",
        "2026-11-29-1040-take-over",
        "2026-11-29-1015-take-over",
        "2026-11-29-1005-take-over",
    ]
    assert {r["status"] for r in out["runs"]} == {"planned"} and {r["records"] for r in out["runs"]} == {0}
    assert cli(tmp_path, "list", "nobody")[1]["runs"] == []


# ---------------------------------------------------------------------------- the copy a skill gets


def test_the_sync_ships_the_record_checker_with_it_and_it_works_from_a_skill(tmp_path: Path) -> None:
    files = sync.SHARED["scripts/run_folder.py"]
    assert files == {"shared/run_folder.py": "scripts/run_folder.py", **sync.SHARED["record_check.py"]}
    skill = tmp_path / "skill"
    for source, target in files.items():
        (skill / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / source, skill / target)
    script = skill / "scripts" / "run_folder.py"
    code, out = cli(tmp_path / "pages", "new", "acme-index", "code-audit", script=script)
    assert code == 0, out
    folder = Path(out["folder"])
    one = record(out["run"], "01", "code-audit", input={"ask": "Review the code.", "reads": []})
    code, out = cli(tmp_path / "pages", "add", str(folder), str(write(tmp_path / "r.json", one)), script=script)
    assert code == 0 and out["warnings"] == [
        "record.section: render_page.py is not beside this script; block cross-references not checked"
    ]


def test_no_marker_is_found_inside_the_reference_to_another_script() -> None:
    """A skill takes a copy when its SKILL.md contains the marker; a marker inside another script's name would copy
    files the skill never asked for, as `profile.py` inside `data_profile.py` would."""
    scripts = {target for files in sync.SHARED.values() for target in files.values() if target.startswith("scripts/")}
    for marker, files in sync.SHARED.items():
        for script in scripts:
            if marker in f"${{CLAUDE_SKILL_DIR}}/{script}":
                assert script in files.values(), f"{marker!r} is inside {script}"


def closed_run(pages: Path, repo: str, run_id: str, *, status: str = "done", ended: str | None = None) -> Path:
    """The example run copied under pages/<repo>/runs/, closed with status and ended, with the trail a run leaves."""
    folder = pages / repo / "runs" / run_id
    shutil.copytree(EXAMPLE, folder)
    data = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    data.update(run=run_id, repo=repo, status=status)
    if ended is not None:
        data["ended"] = ended
    write(folder / "run.json", data)
    for name in ("00-plan.json", "02-code-audit.json"):
        path = folder / "records" / name
        write(path, {**json.loads(path.read_text(encoding="utf-8")), "run": run_id})
    for name in ("summary.md", "report.md", "report.html", "gates.json", "work-items.json"):
        (folder / name).write_text("x\n", encoding="utf-8")
    return folder


def test_tidy_keeps_only_what_a_finished_run_delivered(tmp_path: Path) -> None:
    """A run closed over a week ago keeps run.json, summary.md and its output: the report when no pull request carries
    the work, the pull request's address when one does. Open, blocked and recent runs are left as they are."""
    old = "2026-11-29T12:00:00+01:00"
    report_run = closed_run(tmp_path, "acme-index", "2026-11-29-1015-architecture-assessment", ended=old)
    pr_run = closed_run(tmp_path, "acme-orders", "2026-11-29-1015-architecture-assessment", ended=old)
    url = "https://github.example.com/acme/acme-orders/pull/15"
    fix = executor_record(pr_run.name)
    fix["work"]["pull_request"] = url
    write(pr_run / "records" / "03-fix.json", fix)
    recent = closed_run(
        tmp_path, "acme-index", "2026-12-08-0900-architecture-assessment", ended="2026-12-08T10:00:00+01:00"
    )
    blocked = closed_run(tmp_path, "acme-index", "2026-11-20-0900-architecture-assessment", status="blocked", ended=old)
    running = closed_run(tmp_path, "acme-index", "2026-11-21-0900-architecture-assessment", status="running")
    now = datetime.datetime(2026, 12, 10, 9, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=1)))
    check = rf.Check()

    dry = rf.tidy_runs(tmp_path, None, 7, now, check, dry_run=True)
    assert dry["ok"] and [t["repo"] for t in dry["tidied"]] == ["acme-index", "acme-orders"], dry
    assert (report_run / "records").is_dir() and "tidied" not in json.loads((report_run / "run.json").read_text())

    out = rf.tidy_runs(tmp_path, None, 7, now, check)
    assert out["ok"] and out["left"] == 3, out
    assert sorted(p.name for p in report_run.iterdir()) == ["report.md", "run.json", "summary.md"]
    assert sorted(p.name for p in pr_run.iterdir()) == ["run.json", "summary.md"], "the pull request is the output"
    data = assert_run_json_valid(pr_run)
    assert data["pull_requests"] == [url] and data["tidied"] == "2026-12-10T09:00:00+01:00"
    assert "pull_requests" not in assert_run_json_valid(report_run)
    for untouched in (recent, blocked, running):
        assert (untouched / "records").is_dir() and (untouched / "gates.json").is_file()
    assert rf.tidy_runs(tmp_path, None, 7, now, check)["tidied"] == [], "a tidied run is not tidied again"
    listed = rf.list_runs(tmp_path, "acme-index", check)
    assert {r["run"]: r["records"] for r in listed["runs"]}[report_run.name] == 0


def test_tidy_from_the_command_line_takes_a_repository_or_all(tmp_path: Path) -> None:
    folder = closed_run(
        tmp_path, "acme-index", "2026-11-29-1015-architecture-assessment", ended="2026-11-29T12:00:00+01:00"
    )
    proc = run_cli(tmp_path, "tidy")
    assert proc.returncode == 2 and "a repository's name or --all" in proc.stderr
    assert run_cli(tmp_path, "tidy", "acme-index", "--all").returncode == 2
    code, out = cli(tmp_path, "tidy", "../acme-index")
    assert code == 1 and "not a path" in out["problems"][0]
    code, out = cli(tmp_path, "tidy", "acme-index", "--dry-run")
    assert code == 0 and out["tidied"][0]["removed"][0] == "records/" and (folder / "records").is_dir(), out
    code, out = cli(tmp_path, "tidy", "--all", "--days", "0")
    assert code == 0 and out["tidied"][0]["kept"] == ["report.md", "run.json", "summary.md"], out
