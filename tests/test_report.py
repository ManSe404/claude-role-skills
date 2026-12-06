"""report.py: the report of a run, rendered from its records by a template (ADRs 0014, 0019, 0022, 0031)."""

from __future__ import annotations

import copy
import datetime
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from conftest import PAGE_SKILLS, ROOT, SECTION_LINE, SECTION_SKILLS, load

SCRIPT = ROOT / "shared" / "report.py"
report = load(SCRIPT)
render = load(ROOT / "shared" / "render_page.py")
sync = load(ROOT / "tools" / "sync_shared.py")
EXAMPLE = ROOT / "tests" / "data" / "runs" / "2026-11-29-1015-architecture-assessment"
RUN_ID = EXAMPLE.name
AUDIT = json.loads((EXAMPLE / "records" / "02-code-audit.json").read_text(encoding="utf-8"))
TEMPLATES = json.loads((ROOT / "shared" / "report-templates.json").read_text(encoding="utf-8"))
PAGE_SCHEMA = json.loads((ROOT / "shared" / "page-schema.json").read_text(encoding="utf-8"))
SITUATIONAL = ("Changes", "Conflicts", "Problem")


def cli(folder: Path, *args: str, script: Path = SCRIPT) -> tuple[int, Any]:
    """Run the script as the runner does; (exit code, parsed stdout, or stderr when there is none)."""
    proc = subprocess.run(
        [sys.executable, str(script), str(folder), *args], capture_output=True, text=True, check=False, timeout=120
    )
    return proc.returncode, json.loads(proc.stdout) if proc.stdout else proc.stderr


def example(tmp_path: Path) -> Path:
    """A copy of the example run folder in a pages folder, as $CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/."""
    folder = tmp_path / "pages" / "acme-index" / "runs" / RUN_ID
    shutil.copytree(EXAMPLE, folder)
    return folder


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def change(path: Path, edit: Callable[[Any], None]) -> None:
    data = read(path)
    edit(data)
    write(path, data)


def record(step: str, skill: str, run_id: str = RUN_ID, **changes: Any) -> dict[str, Any]:
    """The example code-audit record, moved to another step and skill."""
    data = copy.deepcopy(AUDIT)
    data.update(run=run_id, step=step, skill=skill)
    data["input"]["reads"] = [r for r in ("00-plan.json", "01-codebase-map.json") if r[:2] < step]
    data.update(changes)
    return data


STAMP = re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:[+-]\d{2}:\d{2}|Z)")


def in_the_past(data: Any) -> Any:
    """An example record as a step would write it now: run_folder.py add refuses a time later than the clock, and an
    example is dated when it was written, which may lie ahead of the clock a test runs on. Every time in it moves back
    by the same whole number of days, so their order and gaps stay."""
    text = json.dumps(data)
    now = datetime.datetime.now().astimezone()
    stamps = [datetime.datetime.fromisoformat(t.replace("Z", "+00:00")) for t in STAMP.findall(text)]
    ahead = max((t - now for t in stamps), default=datetime.timedelta(0))
    if ahead <= datetime.timedelta(0):
        return data
    shift = datetime.timedelta(days=ahead.days + 1)
    return json.loads(
        STAMP.sub(lambda m: (datetime.datetime.fromisoformat(m[0].replace("Z", "+00:00")) - shift).isoformat(), text)
    )


def add(folder: Path, data: dict[str, Any]) -> None:
    write(folder / "records" / f"{data['step']}-{data['skill']}.json", data)


def headings(markdown: str) -> list[str]:
    return re.findall(r"^## \d+\. (.+)$", markdown, re.M)


def rendered(folder: Path, *args: str) -> tuple[dict[str, Any], str]:
    code, out = cli(folder, *args)
    assert code == 0, out
    return out, (folder / "report.md").read_text(encoding="utf-8")


WORK = {
    "branch": f"run/{RUN_ID}",
    "commit": "9c1e2f0",
    "files": ["src/acme_index/store.py", "tests/test_store.py", "README.md"],
    "tests": [{"command": "make test", "result": "pass", "summary": "42 passed"}],
    "pull_request": "https://git.example.com/acme/acme-index/pull/7",
}
ROLLED = {"at": "2026-11-29T10:50:00+01:00", "why": "The gate make test failed three times.", "commit": "4b2d7e1"}
CONFLICTING = {
    "title": "No test covers re-index when the embedder fails",
    "where": {"file": "src/acme_index/store.py", "line": 59},
    "severity": "medium",
    "evidence": "No test in tests/ calls `reindex` with a failing embedder.",
    "tag": "fact",
}


# ---------------------------------------------------------------------------- the example run


def test_the_example_run_renders_in_template_order(tmp_path: Path) -> None:
    folder = example(tmp_path)
    out, markdown = rendered(folder, "--html", "yes")
    assert set(out) == {"md", "html", "summary", "lang", "note"} and out["lang"] == "en" and out["summary"] is None
    assert out["md"] == str((folder / "report.md").resolve())
    assert out["html"] == str((folder / "report.html").resolve())
    assert headings(markdown) == [
        "Problem and approach",
        "Decisions and security",
        "Findings",
        "Services",
        "Development",
        "Security",
        "Code audit",
        "Records",
    ]
    assert markdown.startswith("# Architecture assessment of acme-index\n")
    for header in ("run 2026-11-29-1015-architecture-assessment", "process architecture-assessment",
                   "level architecture", "repository acme-index", "date 2026-11-29", "commit acd5c88",
                   "status running", "cost USD 3.30"):  # fmt: skip
        assert header in markdown, header
    assert "| drop | `data-review` |  | acme-index has no SQL" in markdown  # a deviation keeps its reason
    assert "| 03 | `dependency-audit` | assess | audit | 01-codebase-map.json | not run yet |" in markdown
    assert "Not covered yet: the plan's steps 01 `codebase-map`, 04 `arch-c4` have not run." in markdown
    # the security section says which skills of the catalogue this run did not use, and nothing is out of the catalogue
    assert "### What this run did not cover" in markdown and "- A threat model (`threat-model`)" in markdown
    assert "What no skill of the catalogue covers yet" not in markdown.split("## 6. Security", 1)[1].split("## 7.")[0]
    assert "[record](records/02-code-audit.json)" in markdown
    assert "(#step-" not in markdown  # links inside the page lead nowhere in a note, so the note has none
    assert out["note"].startswith("2026-11-29 acme-index: architecture assessment (architecture level, running), ")
    assert out["note"].endswith(f"[report]({(folder / 'report.html').resolve().as_uri()})")
    page = (folder / "report.html").read_text(encoding="utf-8")
    assert '<section id="step-02-code-audit">' in page and '<a href="#step-02-code-audit">02</a>' in page
    assert '<a href="records/02-code-audit.json">record</a>' in page
    assert '<details class="det k-bad">' in page and '<div class="states">' in page
    assert "Written by report.py from 2 records of run 2026-11-29-1015-architecture-assessment" in page


def test_findings_come_from_the_records_and_the_section_holds_the_skill_s_own(tmp_path: Path) -> None:
    folder = example(tmp_path)
    _, markdown = rendered(folder)
    chapter = markdown.split("## 7. Code audit", 1)[1].split("## 8. Records", 1)[0]
    parts = ["### Verdict", "### Findings", "### Promises", "### Who calls whom around the worker", "### Open"]
    assert [chapter.index(p) for p in parts] == sorted(chapter.index(p) for p in parts)  # review: findings first
    assert (
        "**HIGH · Re-index deletes the document before it embeds the new version** — `src/acme_index/store.py:59`"
        in chapter
    )
    assert "so the double write is not shown. [guess]" in chapter  # a guess keeps its tag
    lifted = markdown.split("## 2. Decisions and security", 1)[1].split("## 3.", 1)[0]
    assert lifted.count("**HIGH ·") == 3 and "**MEDIUM" not in lifted
    assert "| 02 | `code-audit` | 3 | 1 | 1 | 0 | 4 | 1 |" in markdown


@pytest.mark.parametrize("level", ["architecture", "epic", "feature", "task"])
@pytest.mark.parametrize("mode", [None, "auto", "no", "yes"])
def test_only_explicit_yes_adds_html(tmp_path: Path, level: str, mode: str | None) -> None:
    folder = example(tmp_path)
    change(folder / "run.json", lambda d: d.update(level=level))
    change(folder / "records" / "00-plan.json", lambda d: d["level"].update(name=level))
    out, _ = rendered(folder, *(["--html", mode] if mode else []))
    html = mode == "yes"
    assert Path(out["md"]) == folder / "report.md"
    assert (out["html"] is not None) is html
    assert (folder / "report.html").exists() is html
    assert out["note"].endswith(f"({(folder / ('report.html' if html else 'report.md')).resolve().as_uri()})")


def test_a_run_of_one_skill_is_its_problem_its_section_and_its_records(tmp_path: Path) -> None:
    run_id = "2026-11-29-1400-code-audit"
    folder = tmp_path / "acme-index" / "runs" / run_id
    run = read(EXAMPLE / "run.json")
    for key in ("level", "commit"):
        del run[key]
    run.update(run=run_id, process="code-audit", records=["01-code-audit.json"], cost=AUDIT["cost"])
    write(folder / "run.json", run)
    add(folder, record("01", "code-audit", run_id))
    out, markdown = rendered(folder)
    assert headings(markdown) == ["Problem and approach", "Code audit", "Records"]
    assert markdown.startswith("# Code audit of acme-index\n")
    assert "- **Run:** on its own, without a plan (ADR 0022)" in markdown
    assert "level not set" in markdown and "commit not recorded" in markdown
    assert out["html"] is None
    out, _ = rendered(folder, "--html", "yes")
    assert Path(out["html"]).is_file()


# ---------------------------------------------------------------------------- sections chosen by what the records hold


def test_no_situational_section_without_data(tmp_path: Path) -> None:
    folder = example(tmp_path)
    change(folder / "records" / "02-code-audit.json", lambda d: d.update(findings=[AUDIT["findings"][3]]))
    _, markdown = rendered(folder)
    names = headings(markdown)
    assert not set(names) & {*SITUATIONAL, "Decisions and security", "Data", "Cloud", "AI"}, names


def blocked(folder: Path) -> None:
    verdict = {"text": "The lockfile does not parse, so no dependency could be checked.", "tone": "bad"}
    add(folder, record("03", "dependency-audit", status="blocked", findings=[], verdict=verdict))


def gates(folder: Path, failures: int, last: str) -> None:
    entry = {"name": "test", "failures": failures, "runs": 4, "last": last}
    write(folder / "gates.json", {"limit": 3, "gates": {"make test": entry}, "updated": "2026-11-29T11:30:00+00:00"})


@pytest.mark.parametrize(
    ("setup", "expected"),
    [
        (lambda f: add(f, record("06", "implement", findings=[], work=WORK)), {"Changes"}),
        (lambda f: add(f, record("05", "test-gap", findings=[CONFLICTING])), {"Conflicts"}),
        (blocked, {"Problem"}),
        (lambda f: gates(f, 3, "fail"), {"Problem"}),
        (
            lambda f: add(f, record("06", "implement", findings=[], work={**WORK, "rolled_back": ROLLED})),
            {"Changes", "Problem"},
        ),
        (
            lambda f: (add(f, record("06", "implement", findings=[], work=WORK)), gates(f, 1, "fail")),
            {"Changes", "Conflicts"},
        ),
    ],
    ids=["work", "severity-and-cause", "blocked-step", "gate-three-times", "rolled-back", "gate-result"],
)
def test_a_situational_section_appears_with_its_data(
    tmp_path: Path, setup: Callable[[Path], Any], expected: set[str]
) -> None:
    folder = example(tmp_path)
    setup(folder)
    _, markdown = rendered(folder)
    names = headings(markdown)
    assert set(names) & set(SITUATIONAL) == expected, names
    assert names[0] == "Problem and approach" and names[-1] == "Records"


def test_what_the_situational_sections_say(tmp_path: Path) -> None:
    folder = example(tmp_path)
    add(folder, record("05", "test-gap", findings=[CONFLICTING]))
    blocked(folder)
    add(folder, record("06", "implement", findings=[], work=WORK))
    gates(folder, 3, "fail")
    _, markdown = rendered(folder)
    assert (
        "| `src/acme_index/store.py:59` | severity and cause | step 02 `code-audit`: high, Re-index deletes the"
        " document before it embeds the new version; step 05 `test-gap`: medium, No test covers re-index when the"
        " embedder fails"
        " | [02-code-audit.json](records/02-code-audit.json), [05-test-gap.json](records/05-test-gap.json) |"
    ) in markdown
    assert (
        "| gate `make test` | gate result | gates.json: fail, 3 failures in a row; step 06 `implement`: pass |"
        in markdown
    )
    assert "| 06 | `implement` | `run/2026-11-29-1015-architecture-assessment` | `9c1e2f0` | 3 | 1 pass |" in markdown
    assert "| `(top level)` | 1 |" in markdown and "| `src` | 1 |" in markdown and "| `tests` | 1 |" in markdown
    problem = markdown.split(". Problem\n", 1)[1].split("\n## ", 1)[0]
    assert "Step 03 `dependency-audit` was blocked. The gate `make test` failed 3 times in a row" in problem
    assert "> **risk:** The lockfile does not parse, so no dependency could be checked." in problem
    assert "| add | `implement` |  | Added during the run; no reason recorded. |" in markdown


def test_a_change_taken_back_opens_the_problem_section_and_shows_in_changes_and_its_chapter(tmp_path: Path) -> None:
    folder = example(tmp_path)
    verdict = {"text": "Taken back: the change broke the re-index test.", "tone": "warn"}
    add(folder, record("06", "implement", findings=[], work={**WORK, "rolled_back": ROLLED}, verdict=verdict))
    _, markdown = rendered(folder)
    problem = markdown.split(". Problem\n", 1)[1].split("\n## ", 1)[0]
    assert (
        "- **What happened:** Step 06 `implement` took its change (`9c1e2f0`) back at 2026-11-29T10:50:00+01:00, by"
        " `4b2d7e1`." in problem
    )
    assert "- **When:** 2026-11-29T10:50:00+01:00" in problem
    timeline = problem.split("### Timeline, from the records", 1)[1]
    taken, ended = timeline.index("06 implement: change taken back by `4b2d7e1`"), timeline.index("06 implement: done")
    assert taken < ended  # in the order it happened: the rollback before the step's end
    assert "### Why the change was taken back, as step 06 states it" in problem
    assert "> **watch:** The gate make test failed three times." in problem
    assert (
        "| 06 | `implement` | `9c1e2f0` | `4b2d7e1` | 2026-11-29T10:50:00+01:00 | The gate make test failed three"
        " times. |" in markdown.split("### Changes taken back", 1)[1]
    )
    assert "- **Taken back:** 2026-11-29T10:50:00+01:00, by `4b2d7e1`: The gate make test failed three times." in (
        markdown
    )


def test_a_level_section_for_data_cloud_or_ai_appears_only_with_a_record_for_it(tmp_path: Path) -> None:
    folder = example(tmp_path)
    facts = {"regions": [{"name": "EU", "why": "residency"}], "costs": []}
    add(folder, record("06", "cloud-review", findings=[], facts=facts))
    _, markdown = rendered(folder)
    names = headings(markdown)
    assert "Cloud" in names and "Data" not in names and "AI" not in names
    assert names.index("Security") < names.index("Cloud") < names.index("Code audit")
    assert "| EU | residency | 06 |" in markdown


REVIEWS = {
    "data-review": ("data-architect", "Data", ["facts.data"]),
    "cloud-review": ("cloud-architect", "Cloud", ["facts.components", "facts.regions"]),
    "ai-review": ("ai-architect", "AI", ["facts.components"]),
}


def test_the_data_cloud_and_ai_sections_read_what_the_reviews_records_hold(tmp_path: Path) -> None:
    """The three conditional steps of the architecture assessment write records; each level section draws the facts
    its review's record holds, a row per item with the step, and its chapter comes from the review template."""
    folder = example(tmp_path)
    for step, (skill, (pack, _, _)) in zip(("06", "07", "08"), REVIEWS.items(), strict=True):
        data = read(ROOT / "plugins" / pack / "skills" / skill / "references" / "example-record.json")
        add(folder, {**data, "run": RUN_ID, "step": step})
    _, markdown = rendered(folder)
    names = headings(markdown)
    assert names.index("Security") < names.index("Data") < names.index("Cloud") < names.index("AI")
    areas = {a["id"]: a for a in TEMPLATES["levels"]["architecture"]}
    for skill, (pack, title, fields) in REVIEWS.items():
        data = read(ROOT / "plugins" / pack / "skills" / skill / "references" / "example-record.json")
        section = markdown.split(f"## {names.index(title) + 1}. {title}\n", 1)[1].split("\n## ", 1)[0]
        assert f"`{skill}`" in section and TEMPLATES["skills"][skill] == "review"
        assert set(fields) <= set(areas[title.lower()]["reads"]), title  # the section reads what the record holds
        for field in fields:
            key, column = field.split(".", 1)[1], TEMPLATES["reads"][field]["columns"][0]["key"]
            items = data["facts"][key]
            assert items, (skill, field)
            for item in items:
                assert f"| {item[column]} |" in section, (skill, field, item[column])
        assert all(f"### {block['title']}" in markdown for block in data["section"]["blocks"])


MODEL_BUILD = ["ds-frame", "ds-explore", "ds-dataset", "ds-evaluate", "ds-experiment"]


def test_a_model_build_run_reports_its_five_records_in_markdown(tmp_path: Path) -> None:
    """The second template, research at the feature level (ADR 0011): planned on a folder whose data holds a split,
    predictions and an experiment, approved, its five steps added from the example records, and reported in Markdown
    only (ADR 0022) on the assessment base, each step's chapter drawn by its section template."""
    env = {"CLAUDE_PAGES_DIR": str(tmp_path / "pages"), "PATH": "/usr/bin:/bin"}

    def run(script: str, *args: str) -> Any:
        path = ROOT / "shared" / script
        proc = subprocess.run([sys.executable, str(path), *args], capture_output=True, text=True, timeout=120, env=env)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        return json.loads(proc.stdout)

    data = tmp_path / "acme-churn" / "data"
    data.mkdir(parents=True)
    for name in ("snapshots.csv", "train.csv", "test.csv", "predictions.csv", "experiment_clean.csv"):
        (data / name).write_text("id,churned_60d\n1,0\n", encoding="utf-8")
    made = run("run_folder.py", "new", "acme-churn", "model-build", "--level", "feature")
    folder, run_id = Path(made["folder"]), made["run"]
    plan_file = tmp_path / "00-plan.json"
    ask = "Marketing wants a churn model; the data is in acme-churn/data and the label is churned_60d."
    run("process_check.py", "plan", "model-build", str(tmp_path / "acme-churn"), "--run", run_id, "--ask", ask,
        "--level-rule", "Research beside a feature (ADRs 0011, 0020).", "--chosen-by", "name", "--why", "By name.",
        "-o", str(plan_file))  # fmt: skip
    change(plan_file, lambda plan: plan.update(started="2026-11-29T08:30:00+01:00", ended="2026-11-29T08:30:00+01:00"))
    plan = read(plan_file)
    assert [s["skill"] for s in plan["steps"]] == MODEL_BUILD and plan["deviations"] == []
    run("run_folder.py", "add", str(folder), str(plan_file))
    run("run_folder.py", "approve", str(folder), "--by", "person")
    for step, skill in zip(plan["steps"], MODEL_BUILD, strict=True):
        data_ = read(ROOT / "plugins" / "data-scientist" / "skills" / skill / "references" / "example-record.json")
        data_.update(run=run_id, step=step["step"])
        data_["input"]["reads"] = step["reads"]
        source = write(tmp_path / f"{step['step']}-{skill}.json", in_the_past(data_))
        assert run("run_folder.py", "add", str(folder), str(source))["warnings"] == [], skill
    (folder / "summary.md").write_text("A summary.\n", encoding="utf-8")
    run("run_folder.py", "close", str(folder), "--status", "done")
    out = run("report.py", str(folder), "--summary", str(folder / "summary.md"))
    assert out["html"] is None and not (folder / "report.html").exists()
    markdown = Path(out["md"]).read_text(encoding="utf-8")
    names = headings(markdown)
    assert names[0] == "Problem and approach" and names[-1] == "Records"
    titles = ["Frame", "Exploration", "Training set audit", "Model evaluation", "Experiment"]
    assert [names.index(title) for title in titles] == sorted(names.index(title) for title in titles)
    for skill in MODEL_BUILD:
        assert TEMPLATES["skills"][skill] in ("decision", "review") and f"`{skill}`" in markdown


def data_engineer_run(tmp_path: Path, template: str, level: str, files: dict[str, str], skills: list[str]) -> Any:
    """Plan a data-engineer template on a repository with these files, approve it, add its steps from the example
    records of the data-engineer pack (each approval of the plan given before the step after it), close the run and
    render the report. Returns report.py's output."""
    env = {"CLAUDE_PAGES_DIR": str(tmp_path / "pages"), "PATH": "/usr/bin:/bin"}

    def run(script: str, *args: str) -> Any:
        path = ROOT / "shared" / script
        proc = subprocess.run([sys.executable, str(path), *args], capture_output=True, text=True, timeout=120, env=env)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        return json.loads(proc.stdout)

    repo = tmp_path / "acme-pipeline"
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text, encoding="utf-8")
    made = run("run_folder.py", "new", "acme-pipeline", template, "--level", level)
    folder, run_id = Path(made["folder"]), made["run"]
    plan_file = tmp_path / "00-plan.json"
    ask = f"Run {template} on acme-pipeline."
    args = ["--level-rule", f"ADR 0020: {level}.", "--chosen-by", "name", "--why", "By name.", "-o", str(plan_file)]
    run("process_check.py", "plan", template, str(repo), "--run", run_id, "--ask", ask, *args)
    change(plan_file, lambda plan: plan.update(started="2026-11-30T08:30:00+01:00", ended="2026-11-30T08:30:00+01:00"))
    plan = read(plan_file)
    assert [s["skill"] for s in plan["steps"]] == skills and plan["deviations"] == []
    run("run_folder.py", "add", str(folder), str(plan_file))
    run("run_folder.py", "approve", str(folder), "--by", "person")
    waits = {a["note"].split()[2]: a["point"] for a in plan["approvals"] if a["note"].startswith("After step ")}
    for step, skill in zip(plan["steps"], skills, strict=True):
        before = f"{int(step['step']) - 1:02d}"
        if before in waits:
            run("run_folder.py", "approve", str(folder), "--point", waits[before], "--by", "person")
        data_ = read(ROOT / "plugins" / "data-engineer" / "skills" / skill / "references" / "example-record.json")
        data_.update(run=run_id, step=step["step"])
        data_["input"]["reads"] = step["reads"]
        source = write(tmp_path / f"{step['step']}-{skill}.json", in_the_past(data_))
        assert run("run_folder.py", "add", str(folder), str(source))["warnings"] == [], skill
    (folder / "summary.md").write_text("A summary.\n", encoding="utf-8")
    run("run_folder.py", "close", str(folder), "--status", "done")
    return run("report.py", str(folder), "--summary", str(folder / "summary.md"))


def test_a_data_incident_run_reports_its_three_records_in_markdown(tmp_path: Path) -> None:
    """The data-incident template, execution at the task level: planned on a repository with a contract, the scope
    approval given after the trace, its three steps added from the example records, and reported in Markdown only
    (ADR 0022) on the execution base, with Changes present although the run changed nothing."""
    skills = ["pipeline-incident", "source-contract", "data-quality"]
    out = data_engineer_run(tmp_path, "data-incident", "task", {"contracts/erp.yaml": "source: erp\n"}, skills)
    assert out["html"] is None
    markdown = Path(out["md"]).read_text(encoding="utf-8")
    names = headings(markdown)
    assert names[0] == "Problem and approach" and names[-1] == "Records" and "Changes" in names
    titles = ["Pipeline incident", "Source contract", "Data quality"]
    assert [names.index(title) for title in titles] == sorted(names.index(title) for title in titles)
    assert TEMPLATES["skills"]["pipeline-incident"] == "incident" and all(f"`{s}`" in markdown for s in skills)


def test_a_platform_month_run_reports_its_three_records_in_markdown(tmp_path: Path) -> None:
    """The platform-month template, an assessment at the architecture level: the checks and the bill in one parallel
    group and the guide of a served table after them. The Markdown report's Data section at the
    architecture level lists the three steps and the personal data their records hold."""
    skills = ["data-quality", "data-cost", "data-product"]
    out = data_engineer_run(tmp_path, "platform-month", "architecture", {"ops/query_log.csv": "q\n"}, skills)
    assert out["html"] is None
    markdown = Path(out["md"]).read_text(encoding="utf-8")
    names = headings(markdown)
    assert names[0] == "Problem and approach" and names[-1] == "Records"
    titles = ["Data", "Data quality", "Data cost", "Data product"]
    assert [names.index(title) for title in titles] == sorted(names.index(title) for title in titles)
    data = markdown.split(f"## {names.index('Data') + 1}. Data\n", 1)[1].split("\n## ", 1)[0]
    assert all(f"`{s}`" in data for s in skills)
    product = read(
        ROOT / "plugins" / "data-engineer" / "skills" / "data-product" / "references" / "example-record.json"
    )
    assert all(f"| {item['name']} |" in data for item in product["facts"]["data"])


@pytest.mark.parametrize(
    ("skill", "fields"),
    [("data-cost", {"totals.total_eur", "findings", "open"}), ("data-quality", {"facts.tables", "freshness"})],
)
def test_monthly_review_sources_are_in_the_step_verdict_template(skill: str, fields: set[str]) -> None:
    template = (ROOT / "plugins/data-engineer/skills" / skill / "SKILL.md").read_text(encoding="utf-8")
    verdict = template.split("\n- `verdict`:", 1)[1].split("\n- ", 1)[0]
    assert fields <= set(re.findall(r"`([\w.]+)`", verdict))


@pytest.mark.parametrize(
    ("family", "second", "text"),
    [
        ("execution", "Changes", "No step changed a file."),
        ("documentation", "Documents", "No step changed a file."),
        ("decision-and-plan", "Decisions and security", "Every decision with its ADR draft"),
        ("research", "Decisions and security", "has no report base for the family `research`"),
    ],
)
def test_each_family_has_its_base(tmp_path: Path, family: str, second: str, text: str) -> None:
    folder = example(tmp_path)
    change(folder / "records" / "00-plan.json", lambda d: d.update(family=family))
    _, markdown = rendered(folder)
    names = headings(markdown)
    assert names[0] == "Problem and approach" and names[1] == second and names[-1] == "Records"
    assert text in markdown


# ---------------------------------------------------------------------- the sections of the epic, feature, task level


def at_level(folder: Path, level: str, family: str) -> None:
    change(folder / "run.json", lambda d: d.update(level=level))
    change(folder / "records" / "00-plan.json", lambda d: (d["level"].update(name=level), d.update(family=family)))


@pytest.mark.parametrize(
    ("level", "family", "sections"),
    [
        ("epic", "decision-and-plan", ["Features planned", "Dependencies between deployables"]),
        ("epic", "assessment", ["Dependencies between deployables"]),
        ("epic", "documentation", ["Features planned"]),
        ("feature", "execution", ["Acceptance criteria", "Contract changes"]),
        ("feature", "assessment", ["Contract changes"]),
        ("task", "execution", ["The change", "Tests of the change", "Pull request of the change"]),
        ("task", "documentation", ["The change", "Pull request of the change"]),
        ("task", "assessment", []),
    ],
)
def test_each_level_adds_its_sections_where_they_fit_the_family(
    tmp_path: Path, level: str, family: str, sections: list[str]
) -> None:
    folder = example(tmp_path)
    at_level(folder, level, family)
    _, markdown = rendered(folder)
    names = headings(markdown)
    chapter = names.index("Code audit")
    parts = ("Problem and approach", "Decisions and security", "Findings", "Changes", "Documents", "Problem")
    assert [n for n in names[:chapter] if n not in parts] == sections, names


def test_the_epic_sections_read_the_features_and_dependencies_the_records_hold(tmp_path: Path) -> None:
    folder = example(tmp_path)
    at_level(folder, "epic", "decision-and-plan")
    _, markdown = rendered(folder)
    features = markdown.split(". Features planned\n", 1)[1].split("\n## ", 1)[0]
    assert "> **watch:** No step of this run covered it; the skills that do include `ticket-split`." in features
    assert "- Each feature's file, tasks and ranges: `ticket-split` in its epic mode names the features" in features
    facts = {
        "features": [
            {"name": "Re-index without losing documents", "status": "planned", "tracker": "#12"},
            {"name": "Parse errors reported", "status": "in progress"},
            "not an object, left out",
        ],
        "components": [{"id": "worker", "label": "Index worker", "kind": "worker", "tech": "Python"}],
        "dependencies": [{"from": "Index worker", "to": "Embedding service", "how": "HTTP, embeds chunks"}],
    }
    add(folder, record("06", "arch-evolve", findings=[], facts=facts))
    _, markdown = rendered(folder)
    features = markdown.split(". Features planned\n", 1)[1].split("\n## ", 1)[0]
    assert "| Feature | Status | Tracker item | Step |" in features
    assert "| Re-index without losing documents | planned | #12 | 06 |" in features
    assert "| Parse errors reported | in progress |  | 06 |" in features and "not an object" not in features
    dependencies = markdown.split(". Dependencies between deployables\n", 1)[1].split("\n## ", 1)[0]
    assert "| 06 | `arch-evolve` | done |" in dependencies  # a skill of the area, and it holds the facts
    assert "| Index worker | worker | Python | 06 |" in dependencies
    assert "| Index worker | Embedding service | HTTP, embeds chunks | 06 |" in dependencies
    assert "Not covered yet" not in dependencies and "Still to run: the plan's steps 01 `codebase-map`" in dependencies


def test_the_feature_sections_join_each_criterion_with_the_result_of_its_test(tmp_path: Path) -> None:
    folder = example(tmp_path)
    at_level(folder, "feature", "execution")
    facts = {
        "criteria": [
            {"criterion": "A failed embedding keeps the old version", "test": "make test"},
            {"criterion": "A parse error is reported", "test": "pytest tests/test_parse.py"},
        ],
        "contracts": [{"contract": "chunk table", "change": "a version column", "where": "src/acme_index/schema.sql"}],
    }
    add(folder, record("06", "implement", findings=[], facts=facts, work=WORK))
    _, markdown = rendered(folder)
    criteria = markdown.split(". Acceptance criteria\n", 1)[1].split("\n## ", 1)[0]
    assert "| Criterion | Test that proves it | Last result | Step |" in criteria
    assert "| A failed embedding keeps the old version | make test | pass | 06 |" in criteria
    assert "| A parse error is reported | pytest tests/test_parse.py | no test run | 06 |" in criteria
    contracts = markdown.split(". Contract changes\n", 1)[1].split("\n## ", 1)[0]
    assert "| chunk table | a version column | src/acme_index/schema.sql | 06 |" in contracts


def test_the_task_sections_show_the_change_its_tests_and_its_pull_request(tmp_path: Path) -> None:
    folder = example(tmp_path)
    at_level(folder, "task", "execution")
    change(
        folder / "records" / "00-plan.json", lambda d: d["approvals"].append({"point": "merge", "status": "pending"})
    )
    add(folder, record("06", "implement", findings=[], work={**WORK, "rolled_back": ROLLED}))
    _, markdown = rendered(folder)
    the_change = markdown.split(". The change\n", 1)[1].split("\n## ", 1)[0]
    assert (
        "| 06 | `implement` | `run/2026-11-29-1015-architecture-assessment` | `9c1e2f0` | 2026-11-29T10:50:00+01:00, by"
        " `4b2d7e1`: The gate make test failed three times. |" in the_change
    )
    assert "| `README.md` | 06 |" in the_change and "| `src/acme_index/store.py` | 06 |" in the_change
    tests = markdown.split(". Tests of the change\n", 1)[1].split("\n## ", 1)[0]
    assert "| 06 | `make test` | pass | 42 passed |" in tests
    pull = markdown.split(". Pull request of the change\n", 1)[1].split("\n## ", 1)[0]
    assert (
        "| 06 | https://git.example.com/acme/acme-index/pull/7 | `run/2026-11-29-1015-architecture-assessment` | `main`"
        " | pending |" in pull
    )


def test_a_pull_request_an_executor_wrote_waits_for_the_merge_approval(tmp_path: Path) -> None:
    """An executor never opens its pull request (ADR 0013): its record's work.publish holds the title, the body and
    the commands the runner runs after the person's merge approval (ADR 0017), and the report says it waits."""
    folder = example(tmp_path)
    at_level(folder, "task", "execution")
    change(
        folder / "records" / "00-plan.json", lambda d: d["approvals"].append({"point": "merge", "status": "pending"})
    )
    push = f"git push -u origin run/{RUN_ID}"
    publish = {"title": "fix: keep the old version", "body": "## Problem\n\nx", "commands": [push]}
    work = {k: v for k, v in WORK.items() if k != "pull_request"} | {"publish": publish}
    add(folder, record("06", "fix", findings=[], work=work))
    _, markdown = rendered(folder)
    pull = markdown.split(". Pull request of the change\n", 1)[1].split("\n## ", 1)[0]
    assert (
        "| 06 | not opened yet: “fix: keep the old version” waits for the merge approval |"
        " `run/2026-11-29-1015-architecture-assessment` | `main` | pending |" in pull
    )
    chapter = markdown.split("### Push and pull request, run after the person's merge approval\n", 1)[1]
    assert push in chapter.split("\n### ", 1)[0]
    _, serbian = rendered(folder, "--lang", "sr")
    assert "još nije otvoren: „fix: keep the old version“ čeka odobrenje spajanja" in serbian


# ---------------------------------------------------------------------------- the language


def eventful(folder: Path) -> None:
    """A run where every situational section has data, so every label of the report is drawn."""
    add(folder, record("05", "test-gap", findings=[CONFLICTING]))
    blocked(folder)
    add(folder, record("06", "implement", findings=[], work={**WORK, "rolled_back": ROLLED}))
    gates(folder, 3, "fail")


def test_a_serbian_report_writes_its_own_words_in_serbian_and_keeps_the_records_as_written(tmp_path: Path) -> None:
    folder = example(tmp_path)
    eventful(folder)
    out, markdown = rendered(folder, "--lang", "sr", "--html", "yes")
    assert out["lang"] == "sr"
    assert headings(markdown) == [
        "Problem i pristup", "Odluke i bezbednost", "Nalazi", "Servisi", "Razvoj", "Bezbednost",
        "Code audit", "Code audit", "Code audit", "Code audit", "Izmene", "Neslaganja", "Problem", "Zapisi",
    ]  # fmt: skip
    assert markdown.startswith("# Architecture assessment: acme-index\n")
    assert "pokretanje 2026-11-29-1015-architecture-assessment · proces architecture-assessment" in markdown
    assert "> **Zaključak (napomena):** Sažetak i preporuka još nisu napisani." in markdown
    assert "- **Traženo:** " not in markdown and "**Traženo:** Assess acme-index before we take it over." in markdown
    assert "Re-index deletes the document before it embeds the new version" in markdown  # the record, as written
    assert "*Ispravka:* Embed first, then delete and insert in one transaction." in markdown
    assert "so the double write is not shown. [pretpostavka]" in markdown
    assert "| Korak | Veština | Visoki | Srednji | Niski | Info | Činjenice | Pretpostavke |" in markdown
    assert "Korak 03 `dependency-audit` je blokiran. Provera `make test` je pala 3 puta zaredom" in markdown
    assert "Korak 06 `implement` povukao je svoju izmenu (`9c1e2f0`) 2026-11-29T10:50:00+01:00, komitom" in markdown
    assert "Napisao report.py iz zapisa pokretanja 2026-11-29-1015-architecture-assessment (5 zapisa)" in markdown
    assert out["note"].startswith("2026-11-29 acme-index: architecture assessment (nivo architecture, running), ")
    assert ", 3 visoka nalaza, 5 otvorenih stavki: [izveštaj](file:" in out["note"]
    page = Path(out["html"]).read_text(encoding="utf-8")
    assert '<html lang="sr">' in page and '<span class="label">Zaključak</span>' in page
    assert '<span class="fix-label">Ispravka</span>' in page and '<span class="label">rizik</span>' in page
    english = [
        text
        for _, pair in pairs({k: v for k, v in TEMPLATES.items() if k not in ("parts", "description")})
        if pair["en"] != pair["sr"]
        for text in re.split(r"{\w+}", pair["en"])
        if len(text.strip()) >= 10
    ]
    assert len(english) > 100
    content = "".join(path.read_text(encoding="utf-8") for path in (folder / "records").glob("*.json"))
    leaked = sorted({text for text in english if (text in markdown or text in page) and text not in content})
    assert leaked == [], leaked  # no English word of the report's own in a Serbian report


def test_the_language_comes_from_the_profile_unless_asked(tmp_path: Path) -> None:
    folder = example(tmp_path)
    serbian = example(tmp_path / "sr")
    rendered(serbian, "--lang", "sr")
    expected = (serbian / "report.md").read_bytes()
    change(folder / "run.json", lambda d: d["profile"]["settings"]["language"].update(reports="sr"))
    out, _ = rendered(folder)
    assert out["lang"] == "sr" and (folder / "report.md").read_bytes() == expected
    change(folder / "run.json", lambda d: d["profile"]["settings"]["language"].update(docs="sr", reports="docs"))
    assert rendered(folder)[0]["lang"] == "sr"  # docs follows the documents
    out, markdown = rendered(folder, "--lang", "en")
    assert out["lang"] == "en" and "## 1. Problem and approach" in markdown
    change(folder / "run.json", lambda d: d["profile"].pop("settings"))
    assert rendered(folder)[0]["lang"] == "en"  # a run without its settings: English


@pytest.mark.parametrize("lang", report.LANGUAGES)
def test_the_report_page_matches_the_page_schema_in_every_language_and_level(tmp_path: Path, lang: str) -> None:
    for level, family in (("epic", "decision-and-plan"), ("feature", "execution"), ("task", "execution")):
        folder = example(tmp_path / level)
        at_level(folder, level, family)
        eventful(folder)
        facts = {"features": [{"name": "x"}], "criteria": [{"criterion": "y", "test": "make test"}]}
        add(folder, record("07", "arch-evolve", findings=[], facts=facts))
        page = report.Report(report.Run(folder, render), TEMPLATES, render, "Summary.", lang).page()
        jsonschema.validate(page, PAGE_SCHEMA)
        assert render.validate(page) == [] and render.schema_problems(page, PAGE_SCHEMA) == []


# ---------------------------------------------------------------------------- checks, exit codes, the same output


@pytest.mark.parametrize(
    ("edit", "problem"),
    [
        (lambda d: d["findings"][0].update(sevrity="high"), "records/02-code-audit.json: record.findings[0].sevrity"),
        (lambda d: d.update(run="2026-11-29-0900-take-over"), "is another run"),
        (
            lambda d: d["section"]["blocks"][1]["edges"].append({"from": "worker", "to": "nowhere"}),
            "records/02-code-audit.json: record.section.blocks[1].edges[3].to: unknown node id 'nowhere'",
        ),
    ],
    ids=["schema", "another-run", "cross-reference"],
)
def test_an_invalid_record_gives_exit_1_and_no_report(
    tmp_path: Path, edit: Callable[[Any], None], problem: str
) -> None:
    folder = example(tmp_path)
    change(folder / "records" / "02-code-audit.json", edit)
    code, out = cli(folder)
    assert code == 1 and out["ok"] is False
    assert any(problem in p for p in out["problems"]), out["problems"]
    assert not (folder / "report.md").exists() and not (folder / "report.html").exists()


def test_a_folder_that_is_not_a_run_gives_exit_2(tmp_path: Path) -> None:
    code, out = cli(tmp_path)
    assert code == 2 and "not a run folder" in out


def test_the_same_records_give_the_same_report_byte_for_byte(tmp_path: Path) -> None:
    first = example(tmp_path / "a")
    second = example(tmp_path / "somewhere else")
    rendered(first, "--html", "yes")
    reports = {name: (first / name).read_bytes() for name in ("report.md", "report.html")}
    rendered(first, "--html", "yes")
    rendered(second, "--html", "yes")
    for name, content in reports.items():
        assert (first / name).read_bytes() == content, name
        assert (second / name).read_bytes() == content, name  # nothing in it depends on where the folder lies
        assert str(tmp_path) not in content.decode()


def test_the_summary_is_drawn_on_top_and_its_absence_said(tmp_path: Path) -> None:
    folder = example(tmp_path)
    _, markdown = rendered(folder)
    assert "> **Verdict (note):** The summary and the recommendation are not written yet." in markdown
    summary = tmp_path / "summary.md"
    summary.write_text("Fix re-index and parsing first.\n\nThen run `test-gap`.\n", encoding="utf-8")
    _, markdown = rendered(folder, "--summary", str(summary))
    assert "> **Verdict (risk):** Fix re-index and parsing first.\n> \n> Then run `test-gap`." in markdown
    out, rerendered = rendered(folder, "--html", "yes")
    assert rerendered == markdown
    page = Path(out["html"]).read_text(encoding="utf-8")
    assert '<div class="verdict plate v-bad">' in page and "Fix re-index and parsing first." in page


def test_the_summary_comes_on_standard_input_and_is_kept_as_summary_md(tmp_path: Path) -> None:
    """A subagent hands the summary over through a shell command, because Claude Code refuses it the Write tool for a
    report file (the workflow script's first real run): --summary - reads standard input, and report.py keeps the text
    as summary.md in the run folder, whichever way it came, and leaves the folder's own summary.md as it is."""
    folder = example(tmp_path)
    text = "Fix re-index and parsing first.\n\nThen run `test-gap`.\n"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), str(folder), "--summary", "-"],
        input=text.encode("utf-8"),
        capture_output=True,
        check=False,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    out = json.loads(proc.stdout)
    kept = folder / "summary.md"
    assert out["summary"] == str(kept.resolve()) and kept.read_text(encoding="utf-8") == text
    assert "> **Verdict (risk):** Fix re-index and parsing first." in (folder / "report.md").read_text(encoding="utf-8")
    elsewhere = tmp_path / "summary.txt"
    elsewhere.write_text("Another summary.", encoding="utf-8")
    assert rendered(folder, "--summary", str(elsewhere))[0]["summary"] == str(kept.resolve())
    assert kept.read_text(encoding="utf-8") == "Another summary.\n"
    before = kept.stat().st_mtime_ns
    rendered(folder, "--summary", str(kept))
    assert kept.stat().st_mtime_ns == before  # its own summary.md is read, not written again
    code, err = cli(tmp_path / "not-a-run", "--summary", str(elsewhere))
    assert code == 2 and "not a run folder" in err and not (tmp_path / "not-a-run").exists()


def test_the_report_page_matches_the_page_schema(tmp_path: Path) -> None:
    folder = example(tmp_path)
    add(folder, record("05", "test-gap", findings=[CONFLICTING]))
    add(folder, record("06", "implement", findings=[], work=WORK))
    blocked(folder)
    gates(folder, 3, "fail")
    run = report.Run(folder, render)
    page = report.Report(run, TEMPLATES, render, "Summary.").page()
    jsonschema.validate(page, PAGE_SCHEMA)
    assert render.validate(page) == [] and render.schema_problems(page, PAGE_SCHEMA) == []


# ---------------------------------------------------------------------------- the templates


def test_every_base_opens_with_the_problem_and_closes_with_the_records() -> None:
    for name, base in [*TEMPLATES["bases"].items(), ("single", TEMPLATES["single"])]:
        parts = [entry["part"] for entry in base["sections"]]
        assert parts[0] == "problem" and parts[-1] == "records", name
        assert set(parts) <= set(TEMPLATES["parts"]), name
        assert len(parts) == len(set(parts)), name
        assert all(entry["when"] in ("always", "data") for entry in base["sections"]), name
    assert set(TEMPLATES["bases"]) == {"assessment", "decision-and-plan", "execution", "documentation"}


def test_every_archetype_starts_a_base_and_has_a_chapter() -> None:
    archetypes = json.loads((ROOT / "shared" / "page-archetypes.json").read_text(encoding="utf-8"))["archetypes"]
    starts = {name for base in TEMPLATES["bases"].values() for name in base["from"]}
    assert starts == set(archetypes)
    assert set(TEMPLATES["chapters"]) == set(archetypes) and TEMPLATES["default_chapter"] in archetypes
    known = {"verdict", "blocks", "findings", "decisions", "work", "open", "next"}
    for name, chapter in TEMPLATES["chapters"].items():
        assert sorted(chapter["parts"]) == sorted(known), name
        assert set(chapter["always"]) <= {"findings", "decisions"}, name


def test_the_section_template_of_every_skill_is_the_archetype_its_skill_md_names() -> None:
    named = {}
    for skill in PAGE_SKILLS:
        found = re.findall(r"^Page archetype: `([a-z]+)`", (skill / "SKILL.md").read_text(encoding="utf-8"), re.M)
        named[skill.name] = found[0]
    for skill in SECTION_SKILLS:  # a skill on records names its section template; the planner and the runner none
        named[skill.name] = SECTION_LINE.findall((skill / "SKILL.md").read_text(encoding="utf-8"))[0]
    assert TEMPLATES["skills"] == dict(sorted(named.items()))
    for level, areas in TEMPLATES["levels"].items():
        for area in areas:
            where = f"{level}.{area['id']}"
            assert set(area["skills"]) <= set(named), where
            assert area["when"] in ("always", "data") and area["covered_by"] in ("skills", "data"), where
            assert area["families"] and set(area["families"]) <= set(TEMPLATES["bases"]), where
            assert area["covered_by"] == "data" or area["skills"], where  # an area covered by skills names them
            for field in area["reads"]:  # every field it reads is a fact table or a view report.py draws
                assert field in TEMPLATES["reads"] or field in report.WORK_VIEWS, (where, field)
    assert [a["id"] for a in TEMPLATES["levels"]["architecture"]] == [
        "services", "development", "security", "data", "cloud", "ai"
    ]  # fmt: skip
    assert {
        level: [a["id"] for a in areas] for level, areas in TEMPLATES["levels"].items() if level != "architecture"
    } == {
        "epic": ["features", "dependencies"],
        "feature": ["criteria", "contracts"],
        "task": ["change", "tests", "pull-request"],
    }
    for field, table in TEMPLATES["reads"].items():
        if field == "description":
            continue
        assert field.startswith("facts.") and table["columns"], field
        assert all(("key" in c) != ("result_of" in c) for c in table["columns"]), field


def test_the_legend_uses_the_page_s_tones() -> None:
    assert all(item.get("tone", "info") in render.TONES for item in TEMPLATES["legend"])


def pairs(value: Any, path: str = "") -> list[tuple[str, dict[str, str]]]:
    """Every en/sr pair in the templates, with where it is."""
    if isinstance(value, dict) and set(value) == {"en", "sr"} and all(isinstance(v, str) for v in value.values()):
        return [(path, value)]
    if isinstance(value, dict):
        return [p for k, v in value.items() for p in pairs(v, f"{path}.{k}")]
    if isinstance(value, list):
        return [p for i, v in enumerate(value) for p in pairs(v, f"{path}[{i}]")]
    return []


def test_every_word_the_report_writes_is_an_en_sr_pair_with_the_same_placeholders() -> None:
    assert TEMPLATES["languages"] == list(report.LANGUAGES)
    found = pairs(TEMPLATES)
    assert len(found) > 250
    for path, pair in found:
        assert pair["en"].strip() and pair["sr"].strip(), path
        assert set(re.findall(r"{(\w+)}", pair["en"])) == set(re.findall(r"{(\w+)}", pair["sr"])), path
    for name, part in TEMPLATES["parts"].items():
        assert "title" not in part or set(part["title"]) == {"en", "sr"}, name
    for level, areas in TEMPLATES["levels"].items():
        for area in areas:
            assert all(set(area[k]) == {"en", "sr"} for k in ("title", "intro")), f"{level}.{area['id']}"
            assert all(set(item) == {"en", "sr"} for item in area["not_covered"]), f"{level}.{area['id']}"
    assert all(set(item["label"]) == set(item["text"]) == {"en", "sr"} for item in TEMPLATES["legend"])
    assert set(TEMPLATES["labels"]) == {k for k, v in TEMPLATES["labels"].items() if set(v) == {"en", "sr"}}
    assert set(TEMPLATES["renderer"]) == set(render.WORDS)  # every word render_page.py writes itself
    for name, forms in TEMPLATES["nouns"].items():
        assert len(forms["en"]) == 2 and len(forms["sr"]) == 3, name


def test_every_label_is_used_and_every_label_used_exists() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    used = set(re.findall(r'w\(\s*"([a-z_.]+)"', source)) | set(
        re.findall(r"""\bw\.count\(.*?, ["']([a-z_]+)["']\)""", source)
    )
    used |= {f"col.{c}" for call in re.findall(r"self\.col\(([^)]*)\)", source) for c in re.findall(r'"(\w+)"', call)}
    built = {"chosen.name", "chosen.rule", "chosen.person", "dev.drop.done", "dev.drop.blocked", "dev.drop.cancelled",
             "kind.plan", "kind.step", "waiting.one", "waiting.many"}  # fmt: skip
    labels = set(TEMPLATES["labels"]) | set(TEMPLATES["nouns"])
    assert used - labels == set()
    assert labels - used - built == set()


@pytest.mark.parametrize(
    ("count", "en", "sr"),
    [(0, "records", "zapisa"), (1, "record", "zapis"), (2, "records", "zapisa"), (4, "records", "zapisa"),
     (5, "records", "zapisa"), (11, "records", "zapisa"), (21, "records", "zapis"), (22, "records", "zapisa"),
     (112, "records", "zapisa")],
)  # fmt: skip
def test_counted_words_take_their_language_s_plural(count: int, en: str, sr: str) -> None:
    assert report.Words(TEMPLATES, "en").count(count, "record") == f"{count} {en}"
    assert report.Words(TEMPLATES, "sr").count(count, "record") == f"{count} {sr}"
    assert report.Words(TEMPLATES, "sr").count(3, "guess") == "3 pretpostavke"
    assert report.Words(TEMPLATES, "sr").count(5, "high_finding") == "5 visokih nalaza"


# ---------------------------------------------------------------------------- the index and the copy a skill gets


def test_the_index_lists_a_run_and_links_its_report(tmp_path: Path) -> None:
    folder = example(tmp_path)
    pages = tmp_path / "pages"
    rendered(folder)
    write(pages / "acme-index" / "codebase-map-2026-11-20.json", {
        "skill": "codebase-map", "title": "acme-index, mapped", "meta": {"date": "2026-11-20"},
        "sections": [{"title": "Map", "blocks": [{"type": "text", "text": "Hi."}]}],
    })  # fmt: skip
    plain = pages / "acme-index" / "runs" / "2026-11-28-0900-code-audit"
    run = read(EXAMPLE / "run.json")
    run.update(run=plain.name, process="code-audit", started="2026-11-28T09:00:00+01:00", status="planned")
    del run["level"]
    write(plain / "run.json", run)
    legacy = plain.with_name("2026-11-27-0900-code-audit")
    write(legacy / "run.json", {**run, "run": legacy.name, "started": "2026-11-27T09:00:00+01:00"})
    (legacy / "report.md").write_text("# Existing report\n", encoding="utf-8")
    (legacy / "report.html").write_text("<h1>Existing report</h1>", encoding="utf-8")
    assert render.main(["--index", str(pages)]) == 0
    index = (pages / "index.html").read_text(encoding="utf-8")
    link = f'<a href="acme-index/runs/{RUN_ID}/report.md">{RUN_ID}</a>'
    assert f'<a href="acme-index/runs/{legacy.name}/report.html">{legacy.name}</a>' in index
    assert link in index
    row = index.split(link, 1)[1].split("</tr>", 1)[0]
    assert all(f">{cell}<" in row for cell in ("architecture-assessment", "architecture", "running")), row
    assert "2026-11-28-0900-code-audit (no report yet)" in index and ">not set<" in index
    assert '<a href="acme-index/codebase-map-2026-11-20.html">acme-index, mapped</a>' in index
    assert "02-code-audit" not in index and "00-plan" not in index  # a run's records are not pages
    assert '<div class="l">Runs</div><div class="v">3</div>' in index


def test_the_sync_ships_the_report_with_what_it_imports_and_it_works_from_a_skill(tmp_path: Path) -> None:
    files = sync.SHARED["scripts/report.py"]
    assert files == {
        "shared/report.py": "scripts/report.py",
        "shared/report-templates.json": "references/report-templates.json",
        **sync.SHARED["render_page.py"],
        **sync.SHARED["record_check.py"],
    }
    skill = tmp_path / "skill"
    for source, target in files.items():
        (skill / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / source, skill / target)
    folder = example(tmp_path)
    code, out = cli(folder, "--html", "yes", script=skill / "scripts" / "report.py")
    assert code == 0, out
    other = example(tmp_path / "b")
    rendered(other, "--html", "yes")
    assert Path(out["html"]).read_bytes() == (other / "report.html").read_bytes()  # the same page as from shared/


def test_the_security_section_names_only_the_security_skills_the_run_did_not_use(tmp_path: Path) -> None:
    """`expects`: a skill of the catalogue the area needs is named until its record is in the run, but not while the
    plan still waits for it."""
    folder = example(tmp_path)
    records = folder / "records"
    record = read(records / "02-code-audit.json")
    record["skill"] = "security-audit"
    (records / "02-code-audit.json").unlink()
    write(records / "02-security-audit.json", record)

    def plan(data: Any) -> None:
        data["steps"][1]["skill"] = "security-audit"
        for step in data["steps"]:
            step["reads"] = [r.replace("02-code-audit", "02-security-audit") for r in step["reads"]]
        data["steps"].append({"step": "06", "skill": "threat-model", "phase": "assess", "reads": ["00-plan.json"]})

    change(records / "00-plan.json", plan)
    change(folder / "run.json", lambda r: r.update(records=["00-plan.json", "02-security-audit.json"]))
    _, markdown = rendered(folder)
    security = markdown.split(". Security\n", 1)[1].split("\n## ", 1)[0]
    assert "| `security-audit` |" in security
    assert "Still to run: the plan's steps 03 `dependency-audit`, 06 `threat-model` have not run." in security
    assert "What this run did not cover" not in security  # security-audit ran and threat-model is still planned
    change(folder / "run.json", lambda r: r.update(status="done"))
    _, markdown = rendered(folder)
    security = markdown.split(". Security\n", 1)[1].split("\n## ", 1)[0]
    assert "### What this run did not cover\n\n- A threat model (`threat-model`)" in security
    assert "A security review of the code" not in security


# ---------------------------------------------------------------------------- the example record of a skill on records


@pytest.mark.parametrize("skill", SECTION_SKILLS, ids=[s.name for s in SECTION_SKILLS])
def test_standalone_run_closes_with_its_summary_and_renders_on_request(tmp_path: Path, skill: Path) -> None:
    """Exercise both hand-backs with the skill's own scripts and its declared level."""
    scripts = skill / "scripts"
    record = read(skill / "references" / "example-record.json")
    assert (record["skill"], record["step"], record["input"]["reads"]) == (skill.name, "01", [])
    version = read(skill.parent.parent / ".claude-plugin" / "plugin.json")["version"]
    assert record["version"] == version, "the example names the pack's version"
    env = {"CLAUDE_PAGES_DIR": str(tmp_path / "pages"), "PATH": "/usr/bin:/bin"}

    def run(*args: str) -> Any:
        proc = subprocess.run([sys.executable, *args], capture_output=True, text=True, check=True, timeout=120, env=env)
        return json.loads(proc.stdout)

    found = re.search(rf"new <repo> {skill.name} --level ([a-z]+)", (skill / "SKILL.md").read_text(encoding="utf-8"))
    assert found
    level = found.group(1)
    made = run(str(scripts / "run_folder.py"), "new", "acme", skill.name, "--level", level)
    folder = Path(made["folder"])
    # The run id is new, and an executor's branch and publish commands carry it (run/<run-id>), so it moves everywhere.
    record = in_the_past(json.loads(json.dumps(record).replace(record["run"], made["run"])))
    source = write(folder / "records" / f"01-{skill.name}.json", record)
    assert run(str(scripts / "run_folder.py"), "add", str(folder), str(source))["warnings"] == []
    summary = folder / "summary.md"
    summary.write_text("A summary.\n", encoding="utf-8")
    assert run(str(scripts / "run_folder.py"), "close", str(folder), "--status", "done")["status"] == "done"
    assert read(folder / "run.json")["status"] == "done"
    assert source.is_file() and summary.read_text(encoding="utf-8") == "A summary.\n"
    assert not (folder / "report.md").exists() and not (folder / "report.html").exists()

    out = run(str(scripts / "report.py"), str(folder), "--summary", str(summary))
    assert out["html"] is None and not (folder / "report.html").exists()
    markdown = Path(out["md"]).read_text(encoding="utf-8")
    assert markdown.startswith(f"# {record['section']['title']} of acme\n")
    assert "A summary." in markdown
    for block in record["section"]["blocks"]:
        assert f"### {block['title']}" in markdown, block["title"]
    for finding in record["findings"]:
        assert finding["title"] in markdown
    assert all(item in markdown for item in record["open"])


def test_the_c4_example_carries_its_mermaid_diagrams_whole_and_checked(tmp_path: Path) -> None:
    """arch-c4 puts each diagram file into its record as a code block; each passes doc_check against its template."""
    skill = ROOT / "plugins" / "software-architect" / "skills" / "arch-c4"
    record = read(skill / "references" / "example-record.json")
    codes = [b for b in record["section"]["blocks"] if b["type"] == "code"]
    places = [b["where"] for b in codes]
    assert places[:2] == ["docs/diagrams/context.md", "docs/diagrams/container.md"] and len(places) == 3
    assert places == record["facts"]["diagrams"]
    for block in codes:
        name = block["where"].rsplit("/", 1)[1]
        template = "diagram-flow" if name.startswith("flow-") else f"diagram-{name.removesuffix('.md')}"
        path = tmp_path / name
        path.write_text(block["code"], encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(skill / "scripts" / "doc_check.py"), str(path), "--template", template],
            capture_output=True, text=True, check=False, timeout=60,
        )  # fmt: skip
        result = json.loads(proc.stdout)
        assert result["ok"] and result["warnings"] == [], (name, result)
    nested = [b for b in record["section"]["blocks"] if b["type"] == "nested"]
    assert len(nested) == 1


ADR_SKILLS = [
    ROOT / "plugins" / p / "skills" / s
    for p, s in (
        ("ai-architect", "ai-pattern"),
        ("data-architect", "data-platform"),
        ("software-architect", "arch-style"),
        ("software-architect", "arch-evolve"),
        ("cloud-architect", "cloud-design"),
    )
]


@pytest.mark.parametrize("skill", ADR_SKILLS, ids=[s.name for s in ADR_SKILLS])
def test_a_decision_example_carries_its_adr_drafts_whole_and_checked(tmp_path: Path, skill: Path) -> None:
    """The deciding skills put each ADR draft into their record as one code block from the `adr` template
    (record-format.md, "A document for the repository"; arch-evolve has three): its place is under docs/adr/ with the
    number its title carries, a decision names it, and it passes doc_check."""
    record = read(skill / "references" / "example-record.json")
    codes = [
        b for b in record["section"]["blocks"] if b["type"] == "code" and b.get("where", "").startswith("docs/adr/")
    ]
    places = [b["where"] for b in codes]
    assert places and len(set(places)) == len(places)
    assert {d["adr"] for d in record["decisions"] if "adr" in d} == set(places)
    for block in codes:
        number = re.fullmatch(r"docs/adr/(\d{4})-[a-z0-9-]+\.md", block["where"])
        assert number and block["code"].startswith(f"# {number.group(1)}. "), block["where"]
        path = tmp_path / block["where"].rsplit("/", 1)[1]
        path.write_text(block["code"], encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(skill / "scripts" / "doc_check.py"), str(path), "--template", "adr"],
            capture_output=True, text=True, check=False, timeout=60,
        )  # fmt: skip
        result = json.loads(proc.stdout)
        assert result["ok"] and result["warnings"] == [], (path.name, result)


MAP_SKILLS = [
    s for s in SECTION_SKILLS if SECTION_LINE.findall((s / "SKILL.md").read_text(encoding="utf-8")) == ["map"]
]


@pytest.mark.parametrize("skill", MAP_SKILLS, ids=[s.name for s in MAP_SKILLS])
def test_a_map_record_keeps_its_drawing_in_the_section(skill: Path) -> None:
    """A skill whose section template is `map` draws what exists: the drawing is a block of its section, which the
    report renderer draws (the map archetype asks for one), never a page of the skill's own."""
    record = read(skill / "references" / "example-record.json")
    drawings = {"graph", "flowchart", "architecture", "model", "nested"}
    assert drawings & {b["type"] for b in record["section"]["blocks"]}, skill.name
    assert record["facts"].get("components"), "a map names its components for the report's level sections"
