"""The workflows plugin's UserPromptSubmit hook: which requests get the nudge toward /workflows:plan."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ROOT, load

PLUGIN = ROOT / "plugins" / "workflows"
SCRIPT = PLUGIN / "hooks" / "prompt_nudge.py"
nudge = load(SCRIPT)

WORK = [
    ("popravi bug", "a bug"),
    ("Popravi bag u loginu", "a bug"),
    ("greška u izvozu, pogledaj", "a bug"),
    ('Traceback (most recent call last):\n  File "app.py", line 3', "a bug"),
    ("the nightly import crashes, find the root cause", "a bug"),
    ("login ne radi od jutros", "a bug"),
    ("pogledaj kod", "a review"),
    ("pregledaj ovaj PR pre merge-a", "a review"),
    ("review my branch before it merges", "a review"),
    ("upgrade the dependencies of this repo", "a dependency upgrade"),
    ("ažuriraj zavisnosti", "a dependency upgrade"),
    ("nadogradi pakete u ovom repou", "a dependency upgrade"),
    ("dokumentuj ovo", "documentation"),
    ("napiši dokumentaciju za API", "documentation"),
    ("write the README for this service", "documentation"),
    ("пао је сервер у продукцији", "an incident"),  # noqa: RUF001
    ("alarm na bazi, ispad od 10 minuta", "an incident"),
    ("the checkout alert fired at 3am", "an incident"),
    ("napravi EDA nad ovim podacima", "exploratory data analysis"),
    ("napravi EDA za ovu tabelu", "exploratory data analysis"),
    ("do an EDA of this table", "exploratory data analysis"),
    ("da li nam treba model za churn", "a model or a prediction"),
    ("do we need a model for churn", "a model or a prediction"),
    ("predvidi koji kupci odlaze", "a model or a prediction"),
    ("the nightly load failed", "a failed data load"),
    ("noćno punjenje podataka je palo, evo run zapisa", "a failed data load"),
    ("the load_erp_orders run failed in the silver layer", "a failed data load"),
    ("ноћно учитавање је пало", "a failed data load"),  # noqa: RUF001
    ("October has closed on the data platform, do the monthly review", "a monthly review"),
    ("mesečni pregled platforme podataka", "a monthly review"),
    ("close the month on the data platform", "a monthly review"),
    ("evo brifa od klijenta", "a brief"),
    ("here is the client brief", "a brief"),
    ("procena arhitekture za ovaj repo", "an assessment"),
    ("we inherited this repo, assess it", "an assessment"),
    ("is this branch ready to merge?", "a review of code or of a change"),
    ("da li je ova grana spremna za spajanje", "a review of code or of a change"),
    ("open a pull request check for this branch", "a review of code or of a change"),
    ("okinuo je alarm za API plaćanja", "an incident"),
    ("процена архитектуре", "an assessment"),
    ("plan this feature: finance needs the day's totals from our API", "a feature or an epic to plan"),
    ("isplaniraj ovu funkcionalnost: izvoz porudžbina u CSV", "a feature or an epic to plan"),
    ("break down the order tracking epic into features", "a feature or an epic to plan"),
    ("испланирај епик праћења поруџбина", "a feature or an epic to plan"),
]
NOTHING = [
    "fix the typo in README",
    "popravi slovnu grešku u naslovu",
    "ispravi jednu liniju u config-u",
    "rename this variable",
    "dodaj zarez posle imena",
    "/workflows:plan popravi bug",
    "/review",
    "kako si danas",
    "what time is it",
    "",
    "procenat uspešnih zahteva je 98",
]


def event(prompt: str, cwd: Path) -> str:
    return json.dumps({"session_id": "s", "hook_event_name": "UserPromptSubmit", "prompt": prompt, "cwd": str(cwd)})


def run(stdin: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)], input=stdin, capture_output=True, text=True, check=False, timeout=30
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    (tmp_path / "repo" / "src").mkdir()
    return tmp_path / "repo" / "src"


@pytest.mark.parametrize(("prompt", "kind"), WORK)
def test_a_request_that_reads_as_work_gets_one_line(repo: Path, prompt: str, kind: str) -> None:
    done = run(event(prompt, repo))
    assert done.returncode == 0 and done.stderr == ""
    out = json.loads(done.stdout)
    context = out["hookSpecificOutput"]
    assert context["hookEventName"] == "UserPromptSubmit" and set(out) == {"hookSpecificOutput"}
    assert "/workflows:plan" in context["additionalContext"] and kind in context["additionalContext"]
    assert "\n" not in context["additionalContext"]
    assert "decision" not in out, "the hook never blocks"


@pytest.mark.parametrize("prompt", NOTHING)
def test_a_small_edit_a_command_or_no_work_gets_nothing(repo: Path, prompt: str) -> None:
    done = run(event(prompt, repo))
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


def test_outside_a_git_repository_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "plain" / "deeper").mkdir(parents=True)
    monkeypatch.setattr(nudge, "MAX_DEPTH", 2)  # the machine's own folders above tmp_path may hold a .git
    assert nudge.respond(json.loads(event("popravi bug", tmp_path / "plain" / "deeper"))) == ""
    (tmp_path / "plain" / ".git").mkdir()
    assert "/workflows:plan" in nudge.respond(json.loads(event("popravi bug", tmp_path / "plain" / "deeper")))
    if not any((p / ".git").exists() for p in tmp_path.parents):
        done = run(event("popravi bug", tmp_path))
        assert (done.returncode, done.stdout) == (0, "")


@pytest.mark.parametrize("stdin", ["", "not json", "[]", '{"prompt": 3}', '{"prompt": "popravi bug"}', "\udcff"])
def test_bad_input_exits_0_with_nothing(stdin: str) -> None:
    done = subprocess.run(
        [sys.executable, str(SCRIPT)], input=stdin.encode("utf-8", "surrogateescape"), capture_output=True, timeout=30
    )
    assert (done.returncode, done.stdout) == (0, b"")


def test_serbian_is_matched_in_both_scripts_and_without_diacritics() -> None:
    assert nudge.normal("Пао ЈЕ сервер, грешка") == "pao je server, greska"  # noqa: RUF001
    assert nudge.normal("Đorđe čita šifru žurno") == "djordje cita sifru zurno"


def test_hooks_json_runs_the_script_and_steps_aside_without_it(repo: Path, tmp_path: Path) -> None:
    config = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    assert set(config["hooks"]) == {
        "UserPromptSubmit",
        "Stop",
        "PreToolUse",
        "PostToolUse",
    }  # the step guard: test_guard.py
    (entry,) = config["hooks"]["UserPromptSubmit"]
    (hook,) = entry["hooks"]
    assert hook["type"] == "command" and hook["timeout"] <= 30 and "matcher" not in entry
    for root, expected in ((PLUGIN, True), (tmp_path / "nowhere", False)):
        command = hook["command"].replace("${CLAUDE_PLUGIN_ROOT}", str(root))
        done = subprocess.run(
            ["sh", "-c", command], input=event("popravi bug", repo), capture_output=True, text=True, timeout=30
        )
        assert done.returncode == 0
        assert ("/workflows:plan" in done.stdout) == expected
