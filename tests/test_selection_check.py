"""The selection check: its cases name real skills, and the judging is right. Nothing here calls Claude."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, load

check = load(ROOT / "tools" / "selection_check.py")
CASES: list[dict[str, Any]] = json.loads(check.CASES.read_text("utf-8"))
OURS = check.our_skills()


def test_every_case_is_well_formed() -> None:
    ids = [c["id"] for c in CASES]
    assert len(ids) == len(set(ids)), "duplicate ids"
    for case in CASES:
        assert set(case) == {"id", "prompt", "expect"}
        assert set(case["expect"]) <= OURS, case["id"]


def test_every_skill_has_a_case() -> None:
    covered = {skill for case in CASES for skill in case["expect"]}
    assert covered == OURS


# `plan`, `run`, `estimate`, `release`, `fix` and `implement` are ordinary words, in prompts as everywhere; a prompt
# names them only as the command.
WORD_NAMED = {"plan", "run", "estimate", "release", "fix", "implement"}


def test_no_prompt_names_a_skill() -> None:
    for case in CASES:
        for skill in OURS - WORD_NAMED:
            assert skill not in case["prompt"], (case["id"], skill)
        for skill in WORD_NAMED:
            assert f":{skill}" not in case["prompt"] and f"/{skill}" not in case["prompt"], (case["id"], skill)


def test_short_and_serbian_requests_expect_the_planner() -> None:
    """ADR 0024: how often plain work reaches the process system is a number, in Serbian and short form too."""
    planner = [case for case in CASES if case["expect"] == ["plan"]]
    serbian = [case for case in planner if case["id"].startswith("sr-")]
    assert len(serbian) >= 15 and len(planner) - len(serbian) >= 3
    assert any(len(case["prompt"].split()) <= 2 for case in serbian)


def test_there_are_cases_where_nothing_should_fire() -> None:
    assert sum(1 for case in CASES if not case["expect"]) >= 10


def test_a_namespaced_skill_counts_as_its_bare_name() -> None:
    assert check.bare_name("data-scientist:ds-explore") == "ds-explore"
    assert check.bare_name("impact") == "impact"


def test_judging() -> None:
    ours = {"a", "b"}
    assert check.judge("a", ["a"], ours)
    assert check.judge("b", ["a", "b"], ours), "either accepted skill passes"
    assert not check.judge("b", ["a"], ours), "the wrong skill fails"
    assert not check.judge(None, ["a"], ours), "no skill fails when one was expected"
    assert check.judge(None, [], ours), "no skill passes when none was expected"
    assert check.judge("somebody-elses", [], ours), "a skill from elsewhere is not one of ours"
    assert not check.judge("a", [], ours), "one of ours firing when none should fails"


def stream(*events: dict[str, Any]) -> list[str]:
    return [json.dumps(e) for e in events]


def test_the_first_skill_call_is_the_answer() -> None:
    lines = stream(
        {"type": "system", "subtype": "init", "model": "m", "skills": ["x", "y", "z"]},
        {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "text", "text": "I will use it."},
                    {"type": "tool_use", "name": "Skill", "input": {"skill": "pack:first"}},
                    {"type": "tool_use", "name": "Skill", "input": {"skill": "pack:second"}},
                ]
            },
        },
        {"type": "result", "total_cost_usd": 0.12},
    )
    found = check.parse_stream(["not json", *lines])
    assert found == {
        "picked": "first",
        "picked_full": "pack:first",
        "plugins": [],
        "first_tool": "Skill",
        "cost": 0.12,
        "model": "m",
        "skills_listed": 3,
        "text": "I will use it.",
    }


def test_a_first_look_at_a_file_is_recorded_and_is_not_a_pick() -> None:
    lines = stream(
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Read", "input": {}}]}},
    )
    found = check.parse_stream(lines)
    assert (found["first_tool"], found["picked"]) == ("Read", None)


def test_a_transcript_without_a_skill_call_picks_nothing() -> None:
    assert check.parse_stream(stream({"type": "assistant", "message": {"content": []}}))["picked"] is None


def test_summary_separates_the_kinds_of_miss() -> None:
    outcomes = [
        check.Outcome("a", 1, ["x"], picked="x", cost=0.1, passed=True),
        check.Outcome("b", 1, ["x"], picked="y", cost=0.1, passed=False),
        check.Outcome("c", 1, ["x"], picked=None, cost=0.1, passed=False),
        check.Outcome("d", 1, [], picked=None, cost=0.1, passed=True),
        check.Outcome("e", 1, [], picked="x", cost=0.1, passed=False),
        check.Outcome("f", 1, ["x"], error="timed out"),
        check.Outcome("g", 1, ["x"], first_tool="Read", passed=False),
    ]
    summary = check.summarise(outcomes)
    assert summary["cases_run"] == 7
    assert summary["errors"] == 1
    assert (summary["should_fire"], summary["should_fire_passed"]) == (4, 1)
    assert (summary["should_not_fire"], summary["should_not_fire_passed"]) == (2, 1)
    assert summary["wrong_skill"] == 1
    assert summary["no_skill_when_one_was_expected"] == 2
    assert summary["looked_first"] == 1
    assert summary["cost_usd"] == 0.5


def test_a_pick_from_another_plugin_keeps_its_full_name() -> None:
    assert check.from_elsewhere("engineering:code-review", OURS) == "engineering:code-review"
    assert check.from_elsewhere("code-review", OURS) == "code-review"
    assert check.from_elsewhere("software-engineering:code-audit", OURS) is None
    assert check.from_elsewhere("code-audit", OURS) is None
    assert check.from_elsewhere(None, OURS) is None


def test_the_summary_counts_picks_from_other_plugins() -> None:
    outcomes = [
        check.Outcome("a", 1, [], picked="code-review", picked_full="engineering:code-review", passed=True),
        check.Outcome("b", 1, [], picked="code-review", picked_full="engineering:code-review", passed=True),
        check.Outcome("c", 1, ["arch-review"], picked="arch-review", picked_full="software-architect:arch-review"),
    ]
    assert check.summarise(outcomes)["picked_elsewhere"] == {"engineering:code-review": 2}


def test_a_pack_loaded_from_an_installed_copy_is_caught() -> None:
    plugins = [ROOT / "plugins" / "software-engineering", ROOT / "plugins" / "data-analyst"]
    loaded = [
        {"name": "software-engineering", "path": str(ROOT / "plugins" / "software-engineering")},
        {"name": "data-analyst", "path": "/home/someone/.claude/plugins/cache/x/data-analyst/0.2.0"},
        {"name": "engineering", "path": "/somewhere/else"},
    ]
    assert check.foreign_packs(loaded, plugins) == [
        "data-analyst from /home/someone/.claude/plugins/cache/x/data-analyst/0.2.0"
    ]


def test_the_start_event_lists_the_plugins() -> None:
    found = check.parse_stream(
        stream({"type": "system", "subtype": "init", "model": "m", "plugins": [{"name": "a", "path": "/p/a", "x": 1}]})
    )
    assert found["plugins"] == [{"name": "a", "path": "/p/a"}]


def test_results_go_to_the_pages_folder_by_default(tmp_path: Path) -> None:
    when = datetime(2026, 11, 29, 9, 5)
    out = check.default_out({"CLAUDE_PAGES_DIR": str(tmp_path / "pages")}, when)
    assert out == tmp_path / "pages" / "claude-role-skills" / "selection" / "2026-11-29-0905"
    assert check.default_out({}, when) == Path.home() / "claude-pages" / "claude-role-skills" / "selection" / (
        "2026-11-29-0905"
    )
    assert not out.is_relative_to(ROOT), "never the working tree"


def test_the_session_folder_is_named_as_claude_code_names_it(tmp_path: Path) -> None:
    cwd = tmp_path / "selection-a_b.c"
    folder = check.session_folder(cwd, {"CLAUDE_CONFIG_DIR": str(tmp_path / "config")})
    assert folder.parent == tmp_path / "config" / "projects"
    assert folder.name.startswith("-") and folder.name.endswith("-selection-a-b-c")
    assert check.session_folder(cwd, {}).parent == Path.home() / ".claude" / "projects"


def run_one_case(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, leaves: str | None, times_out: bool) -> Path:
    """Run one case with a stand-in for `claude` that makes the session folder; return that folder."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "config"))
    made: list[Path] = []

    def claude(command: list[str], cwd: str, **_: Any) -> subprocess.CompletedProcess[str]:
        made.append(check.session_folder(Path(cwd), {"CLAUDE_CONFIG_DIR": str(tmp_path / "config")}))
        (made[0] / "memory").mkdir(parents=True)
        if leaves:
            (made[0] / leaves).write_text("kept", encoding="utf-8")
        if times_out:
            raise subprocess.TimeoutExpired(command, 1)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(check.subprocess, "run", claude)
    check.run_case({"id": "x", "prompt": "p", "expect": []}, 1, [], None, OURS, False)
    return made[0]


@pytest.mark.parametrize("times_out", [False, True])
def test_the_empty_session_folder_is_removed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, times_out: bool) -> None:
    folder = run_one_case(tmp_path, monkeypatch, None, times_out)
    assert not folder.exists()
    assert folder.parent.is_dir(), "only the case's own folder goes"


@pytest.mark.parametrize("leaves", ["session.jsonl", "memory/MEMORY.md"])
def test_a_session_folder_that_holds_anything_stays(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, leaves: str
) -> None:
    folder = run_one_case(tmp_path, monkeypatch, leaves, False)
    assert (folder / leaves).read_text("utf-8") == "kept"
