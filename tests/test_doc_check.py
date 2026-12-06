"""The checker of the repository standard's templates: skeletons, headings, leftovers and the Mermaid rules."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, load

SCRIPT = ROOT / "shared" / "doc_check.py"
TEMPLATES = ROOT / "shared" / "templates"
doc_check = load(SCRIPT)


def run(*args: str) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)
    return proc.returncode, json.loads(proc.stdout)


def write(tmp_path: Path, text: str, name: str = "doc.md") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def fill(text: str) -> str:
    """A skeleton with every placeholder replaced and the guide comments removed, as a finished document."""
    text = re.sub(r"<!-- guide:.*?-->\n?", "", text)
    return re.sub(r"\{\{([^{}]*)\}\}", lambda m: re.sub(r"\W+", "_", m.group(1)).strip("_").lower() or "x", text)


NOTEBOOK = {
    "project": "README.md",
    "vision": "product/vision.md",
    "component": "architecture/components/desk.md",
    "runtime": "architecture/runtime.md",
    "personal-data": "architecture/personal-data.md",
    "risks": "architecture/risks.md",
    "madr": "adr/0001-desk.md",
    "dec": "adr/DEC-1.md",
}
NAMES = sorted(
    [*NOTEBOOK, "adr", "diagram-container", "diagram-context", "diagram-flow", "item", "postmortem", "task-ticket"]
)


def test_the_standard_and_notebook_templates_are_available() -> None:
    assert doc_check.template_names(TEMPLATES) == NAMES


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("lang", ["en", "sr"])
def test_a_skeleton_fails_until_filled_and_passes_once_filled(tmp_path: Path, name: str, lang: str) -> None:
    text, headings = doc_check.load_template(name, TEMPLATES)
    skeleton = doc_check.skeleton(text, lang)
    assert "{sr:" not in skeleton and "{title}" not in skeleton and "{optional" not in skeleton
    code, empty = run(str(write(tmp_path, skeleton)), "--template", name)
    assert code == 1 and any("placeholder left" in p["message"] for p in empty["problems"])
    code, filled = run(str(write(tmp_path, fill(skeleton), "filled.md")), "--template", name)
    assert code == 0, filled["problems"]
    assert filled["lang"] == lang or all(h.texts.get("sr", h.texts["en"]) == h.texts["en"] for h in headings)
    assert filled["headings"]["matched"] == filled["headings"]["expected"]


def test_every_template_has_one_title_and_serbian_headings() -> None:
    for name in NAMES:
        _, headings = doc_check.load_template(name, TEMPLATES)
        assert [h.level for h in headings if h.title] == [1], name
        assert any("sr" in h.texts for h in headings), name


@pytest.mark.parametrize("lang", ["en", "sr"])
def test_filled_notebook_skeletons_work_together(tmp_path: Path, lang: str) -> None:
    """Build a fictional tool-lending desk from the public skeleton command in each language."""
    sr = lang == "sr"
    values = {
        "project_name": "Spona",
        "prefix": "SP",
        "repository": "spona",
        "version": "1",
        "facts_date": "2030-03-12",
        "commit_date": "2030-03-10",
        "decision_date": "2030-03-08",
        "due_date": "2030-04-01",
        "owner": "Tim Spona",
        "source": "desk.py",
        "document_name": "Vizija" if sr else "Vision",
        "relative_path": "product/vision.md",
        "document_status": "Nacrt" if sr else "Draft",
        "not_checked": "Produkcija" if sr else "Production",
        "outcome_id": "SP-OUT-1",
        "goal_id": "SP-QG-1",
        "constraint_id": "SP-CON-1",
        "question_id": "SP-OQ-1",
        "problem_id": "SP-PR-1",
        "category_id": "SP-PD-1",
        "decision_id": "SP-ADR-0001",
        "local_decision_id": "SP-DEC-1",
        "component_id": "desk",
        "other_component_id": "ledger",
        "component_name": "Spona",
        "zone": "Radionica" if sr else "Workshop",
        "component_kind": "servis" if sr else "service",
        "component_status": "delimično" if sr else "partial",
        "step_status": "radi" if sr else "ok",
        "solution_status": "u testu" if sr else "testing",
        "decision_level": "sistem" if sr else "system",
        "retention_status": "proveriti" if sr else "check",
        "disagreement_kind": "kasni za kodom" if sr else "lags the code",
        "baseline": "7",
        "today": "4",
        "target": "2",
        "grade": "p",
        "entry_point": "desk.py:10",
        "flow_source": "desk.py:10",
        "first_source": "docs/policy.md",
        "second_source": "desk.py:14",
    }
    # Fields sharing prose describe the same small project. Every placeholder must be accounted for.
    for fields, en, translated in [
        ("outcome goal", "Fewer overdue loans", "Manje kašnjenja"),
        ("metric unit", "Late returns per week", "Kašnjenja nedeljno"),
        ("quality_target", "Same day", "Istog dana"),
        ("scenario context problem disagreement", "Two loans can overlap.", "Dve pozajmice se mogu preklopiti."),
        ("stakeholders subjects recipients", "Members", "Članovi"),
        ("constraint", "One shared desk", "Jedan zajednički pult"),
        ("non_goal", "Payments", "Plaćanja"),
        ("question", "Who handles late returns?", "Ko prati kašnjenja?"),
        ("solution decision_title option flow_name", "Book a tool", "Rezervacija alata"),
        ("responsibility workflow step decision", "Record the loan.", "Zabeleži pozajmicu."),
        ("verb_and_protocol", "Writes loans via SQL", "Upisuje pozajmice preko SQL-a"),
        ("deployment", "Workshop server", "Server u radionici"),
        ("retention retention_target", "One week", "Nedelju dana"),
        ("category_name category", "Member alias", "Nadimak člana"),
        ("purpose scope", "Track tool loans.", "Praćenje pozajmica alata."),
        ("protection", "Staff access", "Pristup za osoblje"),
        ("local_choice_and_reason", "Use tool codes for lookup.", "Koristimo šifre alata zbog pretrage."),
        (
            "y_statement",
            "To track loans we chose a ledger, accepting manual lookup.",
            "Za praćenje pozajmica koristimo evidenciju uz ručnu pretragu.",
        ),
        ("action operation", "Check the ledger.", "Proveri evidenciju."),
        ("risks consequences reason verdict", "Staff must reconcile overlaps.", "Osoblje mora da razreši preklapanja."),
    ]:
        values.update(dict.fromkeys(fields.split(), translated if sr else en))
    for name, relative in NOTEBOOK.items():
        skeleton = subprocess.check_output([sys.executable, str(SCRIPT), "--skeleton", name, "--lang", lang], text=True)
        assert skeleton.startswith("---\n")
        body = re.sub(r"<!-- guide:.*?-->\n?", "", skeleton)
        body = re.sub(r"\{\{([^{}]+)\}\}", lambda m: values[m[1]], body)
        path = tmp_path / "docs" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        code, report = run(str(path), "--template", name, "--lang", lang)
        assert code == 0 and report["warnings"] == [], report
    store = (
        "naziv: Evidencija\nvrsta: skladište\nzona: Radionica\nstanje: radi"
        if sr
        else ("name: Ledger\nkind: store\nzone: Workshop\nstatus: ok")
    )
    (tmp_path / "docs/architecture/components/ledger.md").write_text(f"---\nid: ledger\n{store}\n---\n")
    page = ROOT / "shared/docs_page.py"
    checked = subprocess.run([sys.executable, str(page), "check", str(tmp_path)], text=True, capture_output=True)
    result = json.loads(checked.stdout)
    assert checked.returncode == 0 and result["errors"] == [], result
    assert {w["code"] for w in result["warnings"]} == {"quality-goal", "retention", "disagreement"}
    subprocess.run([sys.executable, str(page), str(tmp_path)], check=True)
    assert (tmp_path / "docs/index.html").is_file()
    diagrams = tmp_path / "docs/diagrams"
    assert {p.name for p in diagrams.glob("*.md")} == {
        "context.md",
        "container.md",
        "flow-rezervacija-alata.md" if sr else "flow-book-a-tool.md",
    }


def test_yaml_comments_are_not_markdown_headings(tmp_path: Path) -> None:
    body = "---\n# Source of the prefix\nprefix: SP\n---\n# Spona\n\n## Reading order\n"
    code, result = run(str(write(tmp_path, body)), "--template", "project")
    assert code == 0 and result["warnings"] == []


def test_the_postmortem_has_the_nine_sections_in_order() -> None:
    _, headings = doc_check.load_template("postmortem", TEMPLATES)
    sections = [h.texts["en"] for h in headings if h.level == 2]
    assert sections == [
        "Incident",
        "Problem and approach",
        "What happened",
        "Impact",
        "Cause",
        "How we fixed it",
        "What we changed so it does not recur",
        "The same weakness elsewhere",
        "Records",
    ]


ADR = """# 0007. Use Postgres

Date: 2026-11-29, by the team.

## Status

Accepted

## Context

Text.

## Decision

Text.

## Consequences

Text.
"""


def test_a_missing_heading_and_a_second_title_are_problems(tmp_path: Path) -> None:
    text = ADR.replace("## Decision\n\nText.\n\n", "") + "\n# Another title\n"
    code, result = run(str(write(tmp_path, text)), "--template", "adr")
    messages = [p["message"] for p in result["problems"]]
    assert code == 1
    assert "missing heading: ## Decision" in messages
    assert any("second level-1 heading" in m for m in messages)


def test_headings_out_of_order_are_a_problem(tmp_path: Path) -> None:
    text = ADR.replace("## Context\n\nText.\n\n## Decision", "## Decision\n\nText.\n\n## Context")
    code, result = run(str(write(tmp_path, text)), "--template", "adr")
    assert code == 1
    assert any("out of order" in p["message"] for p in result["problems"])


def test_an_extra_section_warns_and_a_deeper_one_is_fine(tmp_path: Path) -> None:
    extra = "### Options that lost\n\nText.\n\n## Alternatives\n\nText.\n\n## Consequences"
    text = ADR.replace("## Consequences", extra)
    code, result = run(str(write(tmp_path, text)), "--template", "adr")
    assert code == 0
    assert [w["message"] for w in result["warnings"]] == ["heading not in the template: ## Alternatives"]


def test_the_language_is_detected_and_can_be_forced(tmp_path: Path) -> None:
    serbian = ADR.replace("## Context", "## Kontekst").replace("## Decision", "## Odluka")
    serbian = serbian.replace("## Consequences", "## Posledice")
    path = write(tmp_path, serbian)
    code, detected = run(str(path), "--template", "adr")
    assert code == 0 and detected["lang"] == "sr"
    code, forced = run(str(path), "--template", "adr", "--lang", "en")
    assert code == 1 and forced["lang"] == "en"


def test_an_optional_section_may_be_left_out(tmp_path: Path) -> None:
    text, _ = doc_check.load_template("task-ticket", TEMPLATES)
    filled = fill(doc_check.skeleton(text, "en"))
    filled = filled[: filled.index("## Notes")]
    code, result = run(str(write(tmp_path, filled)), "--template", "task-ticket")
    assert code == 0, result["problems"]


def test_placeholders_in_ordinary_code_blocks_are_not_checked(tmp_path: Path) -> None:
    text = ADR.replace("Text.\n\n## Decision", "Text.\n\n```jinja\n{{ value }}\n```\n\n## Decision")
    code, _ = run(str(write(tmp_path, text)), "--template", "adr")
    assert code == 0


DIAGRAM = """# Orders: containers

## Question

Which deployables make up the system?

## Diagram

```mermaid
flowchart LR
  usr_buyer["Buyer"]
  subgraph zone_app["Orders"]
    svc_api["Orders API<br/>FastAPI"]
  end
  db_main[("Orders DB<br/>Postgres")]
  usr_buyer -->|"orders, HTTPS"| svc_api
  svc_api -->|"reads and writes, SQL"| db_main
  classDef shipped fill:#221a0f,stroke:#8ae0a3
  class svc_api,db_main shipped
```
"""


def test_a_diagram_by_the_conventions_passes(tmp_path: Path) -> None:
    code, result = run(str(write(tmp_path, DIAGRAM)), "--template", "diagram-container")
    assert code == 0 and result["warnings"] == []


@pytest.mark.parametrize(
    ("change", "kind", "message"),
    [
        (("usr_buyer -->", "buyer -->"), "problems", "node id 'buyer' has no kind prefix"),
        (("class svc_api,db_main shipped", "class svc_api ghost"), "problems", "class 'ghost' is used"),
        (('svc_api -->|"reads and writes, SQL"| db_main', "svc_api --> db_main"), "warnings", "without a label"),
        (("classDef shipped", "classDef fancy"), "warnings", "classDef fancy"),
        (("flowchart LR", "C4Container"), "problems", "C4 syntax"),
    ],
)
def test_the_mermaid_rules(tmp_path: Path, change: tuple[str, str], kind: str, message: str) -> None:
    _, result = run(str(write(tmp_path, DIAGRAM.replace(*change))), "--template", "diagram-container")
    assert any(message in entry["message"] for entry in result[kind]), result


def test_a_guide_comment_left_is_a_problem(tmp_path: Path) -> None:
    text = ADR.replace("Text.", "<!-- guide: say why -->\nText.", 1)
    code, result = run(str(write(tmp_path, text)), "--template", "adr")
    assert code == 1 and any("guide comment" in p["message"] for p in result["problems"])


def test_list_and_unknown_template() -> None:
    proc = subprocess.run([sys.executable, str(SCRIPT), "--list"], capture_output=True, text=True, check=True)
    assert sorted(json.loads(proc.stdout)) == NAMES
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--skeleton", "nope"], capture_output=True, text=True, check=False
    )
    assert proc.returncode == 2 and "no template 'nope'" in proc.stderr
