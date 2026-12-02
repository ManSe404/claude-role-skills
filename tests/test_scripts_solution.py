"""join_facts.py, on the acme-solution fixture and on small cases of its own."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, load, run_json
from test_fixture_acme_solution import (
    AI_STACK,
    BUDGET,
    COSTS,
    FORBIDDEN_SUM,
    PAGES,
    PLANTED_CONFLICTS,
    STALE_THRESHOLD_DAYS,
    TODAY,
)

JOIN = ROOT / "plugins" / "solutions-architect" / "skills" / "solution-blueprint" / "scripts" / "join_facts.py"
join_facts = load(JOIN)
BASE_PAGE: dict[str, Any] = {
    "skill": "x",
    "title": "T",
    "sections": [{"title": "S", "blocks": [{"type": "text", "text": "plain"}]}],
}


def cost(item: str, monthly: float, currency: str = "EUR", **extra: Any) -> dict[str, Any]:
    return {"item": item, "monthly": monthly, "currency": currency, "as_of": "2026-11-01", "source": "s", **extra}


def write_page(folder: Path, skill: str, facts: dict[str, Any] | None, name: str | None = None) -> Path:
    page = dict(BASE_PAGE, skill=skill)
    if facts is not None:
        page["facts"] = {"version": 1, **facts}
    path = folder / (name or f"{skill}-2026-11-01.json")
    path.write_text(json.dumps(page), encoding="utf-8")
    return path


def join(folder: Path, *args: str) -> dict[str, Any]:
    result: dict[str, Any] = run_json(JOIN, str(folder), "--today", TODAY, *args)
    return result


def of_type(result: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    return [c for c in result["conflicts"] if c["type"] == kind]


@pytest.fixture(scope="module")
def result(solution_repo: Path) -> dict[str, Any]:
    joined: dict[str, Any] = run_json(JOIN, str(solution_repo / "pages"), "--today", TODAY)
    return joined


def test_every_page_is_read_and_nothing_is_missing(result: dict[str, Any]) -> None:
    assert sorted(p["file"] for p in result["pages"]["read"]) == sorted(PAGES)
    assert result["pages"]["missing_skills"] == [] and result["pages"]["no_facts"] == []
    assert result["pages"]["brief_page"] is None


@pytest.mark.parametrize(
    ("kind", "pages", "value"), PLANTED_CONFLICTS, ids=[c[0] + "-" + c[2] for c in PLANTED_CONFLICTS]
)
def test_every_planted_conflict_is_found(result: dict[str, Any], kind: str, pages: tuple[str, ...], value: str) -> None:
    candidates = [c for c in result["conflicts"] if c["type"] == kind and value in json.dumps(c["values"])]
    assert candidates, kind
    assert any(set(pages) <= set(c["pages"]) for c in candidates), [c["pages"] for c in candidates]


def test_a_conflict_says_where_to_read_it(result: dict[str, Any]) -> None:
    assert all(c["read"] and c["pages"] and c["values"] for c in result["conflicts"])
    assert result["conflict_counts"]["region_forbidden"] == 2


def test_the_forbidden_region_names_the_component_and_the_rule(result: dict[str, Any]) -> None:
    east = next(c for c in of_type(result, "region_forbidden") if c["values"]["region"] == "East US")
    assert {comp["id"] for comp in east["values"]["components"]} == {"llm", "search"}
    assert east["values"]["area"] == "US" and any(r["rule"] == "EU only" for r in east["values"]["rules"])
    west = next(c for c in of_type(result, "region_forbidden") if c["values"]["region"] == "West US 2")
    assert west["values"]["components"][0]["kind"] == "store"
    assert west["values"]["components"][0]["named_in_rule"] is True


def test_costs_per_currency_and_cloud_match_the_pages(result: dict[str, Any]) -> None:
    groups = {(g["currency"], g["cloud"]): g for g in result["costs"]["groups"]}
    assert {k: g["total"] for k, g in groups.items()} == {(c, cl, t)[:2]: t for c, cl, t in COSTS}
    azure = groups[("EUR", "Azure")]
    assert sorted(azure["added_across_pages"]) == sorted(p for p in PAGES if p.startswith(("cloud", "data")))
    # The stated total stands for its page: the line items beside it are not added again.
    assert next(p for p in azure["per_page"] if p["page"].startswith("cloud"))["total"] == 6180.0
    assert azure["oldest_as_of"] == "2026-11-02" and azure["newest_as_of"] == "2026-11-07"
    assert all(i["source"] and i["as_of"] for g in groups.values() for i in g["items"])


def test_mixed_currencies_are_never_summed(result: dict[str, Any]) -> None:
    assert FORBIDDEN_SUM not in {g["total"] for g in result["costs"]["groups"]}
    assert str(FORBIDDEN_SUM) not in json.dumps(result)
    assert result["costs"]["currencies"] == ["EUR", "USD"]
    assert all(len({i["currency"] for i in g["items"]}) == 1 for g in result["costs"]["groups"])


def test_mixed_currencies_are_never_summed_in_a_small_case(tmp_path: Path) -> None:
    write_page(tmp_path, "cloud-design", {"costs": [cost("a", 100.0, "EUR"), cost("b", 100.0, "EUR")]})
    write_page(tmp_path, "ai-stack", {"costs": [cost("c", 50.0, "USD")]})
    joined = join(tmp_path)
    assert sorted((g["currency"], g["total"]) for g in joined["costs"]["groups"]) == [("EUR", 200.0), ("USD", 50.0)]
    assert len(of_type(joined, "mixed_currencies")) == 1
    assert "250" not in json.dumps(joined["costs"])


def test_the_budget_is_compared_in_its_currency_only(result: dict[str, Any]) -> None:
    over = of_type(result, "over_budget")
    assert len(over) == 1 and over[0]["values"]["cloud"] == "Azure"
    assert over[0]["values"]["budget"] == BUDGET[0] and over[0]["values"]["over_by"] == 1360.0
    other = of_type(result, "budget_other_currency")
    assert len(other) == 1 and other[0]["values"]["other_currency"] == "USD"


def test_the_stale_cost_uses_the_named_threshold(result: dict[str, Any]) -> None:
    stale = of_type(result, "stale_cost")[0]
    assert stale["pages"] == [AI_STACK] and stale["values"]["age_days"] == 253
    assert result["thresholds"]["stale_cost_days"] == STALE_THRESHOLD_DAYS == join_facts.STALE_COST_DAYS


def test_stale_days_can_be_changed_and_is_printed(tmp_path: Path) -> None:
    write_page(tmp_path, "ai-stack", {"costs": [cost("a", 1.0, as_of="2026-10-01")]})
    assert of_type(join(tmp_path, "--stale-days", "30"), "stale_cost")
    assert join(tmp_path, "--stale-days", "90")["thresholds"]["stale_cost_days"] == 90
    assert not of_type(join(tmp_path, "--stale-days", "90"), "stale_cost")


def test_a_budget_cost_with_cloud_and_variant_keeps_alternatives_apart(tmp_path: Path) -> None:
    facts = {
        "budget": {"monthly": 100, "currency": "EUR", "source": "brief"},
        "costs": [
            cost("compute", 80.0, cloud="Azure", variant="A"),
            cost("compute", 90.0, cloud="Azure", variant="B"),
        ],
    }
    write_page(tmp_path, "cloud-design", facts)
    joined = join(tmp_path)
    assert {g["variant"]: g["total"] for g in joined["costs"]["groups"]} == {"A": 80.0, "B": 90.0}
    assert not of_type(joined, "over_budget")


def test_unlabelled_alternatives_are_not_added(tmp_path: Path) -> None:
    write_page(
        tmp_path,
        "ai-stack",
        {"costs": [cost("Variant A, models", 10.0), cost("Variant B, models", 20.0)]},
    )
    group = join(tmp_path)["costs"]["groups"][0]
    assert group["total"] is None and "variants" in group["not_added_because"]


def test_two_stated_totals_on_one_page_are_not_added(tmp_path: Path) -> None:
    write_page(tmp_path, "cloud-design", {"costs": [cost("AWS, total", 10.0), cost("Azure, total", 20.0)]})
    group = join(tmp_path)["costs"]["groups"][0]
    assert group["total"] is None and "2 lines say total" in group["not_added_because"]


@pytest.mark.parametrize(
    ("name", "areas"),
    [
        ("West Europe", {"EU"}),
        ("westeurope", {"EU"}),
        ("eu-central-1", {"EU"}),
        ("Germany West Central", {"EU"}),
        ("East US", {"US"}),
        ("eastus2", {"US"}),
        ("us-east-1", {"US"}),
        ("uksouth", {"UK"}),
        ("ap-southeast-1", {"APAC"}),
        ("global", {"GLOBAL"}),
        ("Mars Base", set()),
    ],
)
def test_regions_are_placed_by_name(name: str, areas: set[str]) -> None:
    assert join_facts.areas_of(name) == areas


@pytest.mark.parametrize(
    ("rule", "confined", "refused"),
    [
        ("EU only", {"EU"}, set()),
        ("EU only; masked at the gate before served", {"EU"}, set()),
        ("stays in the EU", {"EU"}, set()),
        ("HelpLine must be in the EU; its location is not known", {"EU"}, set()),
        ("must not leave the EU", {"EU"}, set()),
        ("not to the US", set(), {"US"}),
        ("no rule found in the repository", set(), set()),
        ("hashed in gold", set(), set()),
        ("only in the export", set(), set()),
        ("let us know", set(), set()),
        ("stays in the United States", {"US"}, set()),
        ("kept for comparison only", set(), set()),
    ],
)
def test_data_rules_are_read(rule: str, confined: set[str], refused: set[str]) -> None:
    assert join_facts.rule_areas(rule) == (confined, refused)


def test_a_region_nobody_can_place_is_listed_not_passed(tmp_path: Path) -> None:
    write_page(tmp_path, "cloud-design", {"regions": [{"name": "Mars Base"}]})
    write_page(tmp_path, "data-platform", {"data": [{"name": "d", "class": "personal", "rule": "EU only"}]})
    joined = join(tmp_path)
    assert joined["regions_not_placed"] == [{"region": "Mars Base", "page": "cloud-design-2026-11-01.json"}]
    assert not of_type(joined, "region_forbidden")


def test_a_wide_region_does_not_disagree_with_a_named_one_inside_it(tmp_path: Path) -> None:
    write_page(tmp_path, "data-platform", {"regions": [{"name": "EU"}]})
    write_page(tmp_path, "cloud-design", {"regions": [{"name": "West Europe"}]})
    assert not of_type(join(tmp_path), "regions_disagree")


def test_the_same_region_named_differently_does_not_disagree(tmp_path: Path) -> None:
    write_page(tmp_path, "data-platform", {"regions": [{"name": "West Europe"}]})
    write_page(tmp_path, "cloud-design", {"regions": [{"name": "westeurope"}]})
    assert not of_type(join(tmp_path), "regions_disagree")


def test_a_technology_named_at_two_levels_of_detail_is_not_a_conflict(tmp_path: Path) -> None:
    write_page(tmp_path, "cloud-design", {"components": [{"id": "db", "label": "DB", "tech": "PostgreSQL, 4 vCore"}]})
    write_page(
        tmp_path, "ai-stack", {"components": [{"id": "db", "label": "DB", "tech": "Azure Database for PostgreSQL"}]}
    )
    write_page(tmp_path, "data-platform", {"components": [{"id": "db", "label": "DB", "tech": "not chosen"}]})
    assert not of_type(join(tmp_path), "component_technology")


def test_decision_titles_match_loosely_and_only_across_pages(tmp_path: Path) -> None:
    write_page(tmp_path, "arch-style", {"decisions": [{"title": "Hosting", "chosen": "A"}]})
    write_page(tmp_path, "cloud-design", {"decisions": [{"title": "hosting.", "chosen": "B"}]})
    joined = join(tmp_path)
    assert len(of_type(joined, "decision_differs")) == 1
    write_page(tmp_path, "cloud-design", {"decisions": [{"title": "hosting.", "chosen": "a"}]})
    assert not of_type(join(tmp_path), "decision_differs")


def test_assumptions_are_compared_only_where_a_pattern_can_tell(tmp_path: Path) -> None:
    write_page(tmp_path, "arch-style", {"assumptions": ["Team of 5 engineers.", "The shop is busy on Fridays."]})
    write_page(tmp_path, "cloud-design", {"assumptions": ["We have 12 developers.", "The shop is quiet on Fridays."]})
    numbers = of_type(join(tmp_path), "assumption_numbers")
    assert len(numbers) == 1 and {s["number"] for s in numbers[0]["values"]["said"]} == {5.0, 12.0}


def test_the_newest_page_of_a_skill_wins(tmp_path: Path) -> None:
    write_page(
        tmp_path, "cloud-design", {"decisions": [{"title": "Hosting", "chosen": "old"}]}, "cloud-design-2026-10-01.json"
    )
    write_page(
        tmp_path, "cloud-design", {"decisions": [{"title": "Hosting", "chosen": "new"}]}, "cloud-design-2026-11-01.json"
    )
    joined = join(tmp_path)
    assert joined["pages"]["superseded"] == [
        {"file": "cloud-design-2026-10-01.json", "by": "cloud-design-2026-11-01.json", "skill": "cloud-design"}
    ]
    assert [d["chosen"] for d in joined["merged"]["decisions"]] == ["new"]


def test_an_earlier_blueprint_and_other_files_are_skipped(tmp_path: Path) -> None:
    write_page(tmp_path, "solution-blueprint", {"regions": [{"name": "Mars Base"}]})
    (tmp_path / "SITE.json").write_text('{"title": "x", "pages": []}', encoding="utf-8")
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    write_page(tmp_path, "arch-style", None)
    joined = join(tmp_path)
    assert [p["file"] for p in joined["pages"]["read"]] == ["arch-style-2026-11-01.json"]
    assert joined["pages"]["no_facts"] == ["arch-style-2026-11-01.json"]
    assert {s["file"] for s in joined["pages"]["skipped"]} == {"SITE.json", "solution-blueprint-2026-11-01.json"}
    assert [i["file"] for i in joined["pages"]["invalid"]] == ["broken.json"]
    assert joined["regions_not_placed"] == []


def test_expected_skills_come_from_the_brief_page(tmp_path: Path) -> None:
    write_page(tmp_path, "solution-brief", {"specialists": ["arch-style", "cloud-design"]})
    write_page(tmp_path, "arch-style", {"decisions": []})
    joined = join(tmp_path)
    assert joined["pages"]["missing_skills"] == ["cloud-design"]
    assert joined["pages"]["brief_page"] == "solution-brief-2026-11-01.json"
    assert "specialists on" in joined["pages"]["expected_from"]


def test_expect_overrides_and_the_default_is_the_deciding_skills(tmp_path: Path) -> None:
    write_page(tmp_path, "arch-style", {})
    assert join(tmp_path, "--expect", "arch-style")["pages"]["missing_skills"] == []
    default = join(tmp_path)
    assert set(default["pages"]["missing_skills"]) == set(join_facts.DECIDING_SKILLS) - {"arch-style"}
    assert default["pages"]["expected_from"] == "the deciding skills"


def test_it_is_read_only_and_refuses_a_bad_input(solution_repo: Path) -> None:
    before = {p: p.read_bytes() for p in (solution_repo / "pages").iterdir()}
    run_json(JOIN, str(solution_repo / "pages"), "--today", TODAY)
    assert before == {p: p.read_bytes() for p in (solution_repo / "pages").iterdir()}
    done = subprocess.run([sys.executable, str(JOIN), "/no/such/folder"], capture_output=True, text=True, timeout=120)
    assert done.returncode == 2 and "not found" in done.stderr
    bad = subprocess.run(
        [sys.executable, str(JOIN), ".", "--today", "soon"], capture_output=True, text=True, timeout=120
    )
    assert bad.returncode == 2


def write_record(folder: Path, run: str, skill: str, ended: str, **fields: Any) -> Path:
    """A step record of a run, as a specialist on records writes it (record-format.md)."""
    record = {"schema": "record/1", "run": run, "step": "01", "skill": skill, "ended": ended, "section": {}}
    record.update({"facts": {}, "decisions": [], "open": [], **fields})
    path = folder / "runs" / run / "records" / f"01-{skill}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


def test_a_step_record_stands_in_for_a_page(tmp_path: Path) -> None:
    """ai-pattern, ai-stack and data-platform write step records, not pages: the join reads the records in the
    folder's runs, their facts with the record's own decisions and open items."""
    run = "2026-11-08-0940-ai-stack"
    write_record(
        tmp_path,
        run,
        "ai-stack",
        "2026-11-08T10:05:00+01:00",
        facts={
            "costs": [cost("Variant A: total", 100.0, "USD", cloud="Azure", variant="A")],
            "regions": [{"name": "EU"}],
        },
        decisions=[{"title": "Stack", "chosen": "Variant A", "because": "the brief"}],
        open=["Confirm the prices."],
    )
    (tmp_path / "runs" / run / "records" / "00-plan.json").write_text('{"schema": "record/1"}', encoding="utf-8")
    write_page(tmp_path, "data-platform", {"regions": [{"name": "EU"}]})
    joined = join(tmp_path)
    read = {p["file"]: p for p in joined["pages"]["read"]}
    assert set(read) == {f"{run}/01-ai-stack.json", "data-platform-2026-11-01.json"}
    assert (
        read[f"{run}/01-ai-stack.json"]["kind"] == "record" and read[f"{run}/01-ai-stack.json"]["date"] == "2026-11-08"
    )
    assert read["data-platform-2026-11-01.json"]["kind"] == "page"
    assert [d["chosen"] for d in joined["merged"]["decisions"]] == ["Variant A"]
    assert [o["text"] for o in joined["merged"]["open"]] == ["Confirm the prices."]
    assert [g["total"] for g in joined["costs"]["groups"]] == [100.0]
    assert "ai-stack" not in joined["pages"]["missing_skills"]
    assert joined["pages"]["skipped"] == [] and joined["pages"]["invalid"] == []


def test_join_preserves_all_client_requirements_even_without_a_specialist_decision(tmp_path: Path) -> None:
    run = "rehearsal-rooms"
    requirements = [
        {"id": "C1", "hard": True, "text": "Print tactile labels for each room.", "source": "room brief, line 4"},
        {"text": "Show the rehearsal schedule while disconnected.", "source": "room brief, line 8"},
    ]
    brief = write_record(tmp_path, run, "solution-brief", "2031-05-14", facts={"requirements": requirements})
    write_record(
        tmp_path,
        run,
        "arch-style",
        "2031-05-14",
        facts={"requirements": [{"text": "Use a ribbon printer.", "source": "vendor suggestion"}]},
        decisions=[{"title": "Room labels", "chosen": "Emboss a label at each door."}],
    )
    merged = join(tmp_path)["merged"]
    assert merged["requirements"] == [
        {**requirement, "page": f"{run}/{brief.name}", "skill": "solution-brief"} for requirement in requirements
    ]
    assert [decision["title"] for decision in merged["decisions"]] == ["Room labels"]


def test_blueprint_review_compares_the_brief_with_only_the_saved_reply_fields(tmp_path: Path) -> None:
    run = "pottery-studio"
    requirements = [
        {"text": "Print a mixing card for each glaze batch.", "source": "studio brief, line 2"},
        {"text": "Label every shelf in both kilns.", "source": "studio brief, line 3"},
    ]
    brief = write_record(tmp_path, run, "solution-brief", "2032-03-11", facts={"requirements": requirements})
    verdict = "The firing schedule and mixing station share a batch number. The printer issues a card for each batch."
    finding = {"title": "Batch references agree", "severity": "low", "status": "declined", "reason": "Same batch key."}
    record = write_record(
        tmp_path,
        run,
        "solution-blueprint",
        "2032-03-11",
        facts={"requirements": requirements[:1]},
        findings=[finding],
        decisions=[{"title": "Shelf labels", "chosen": "Mark shelves in the larger kiln."}],
        verdict={"text": verdict, "tone": "warn"},
        open=["Choose a label."],
    )
    review = join(tmp_path, "--review-blueprint", str(record))
    assert review == {
        "brief": f"{run}/{brief.name}",
        "requirements": [{**r, "page": f"{run}/{brief.name}", "skill": "solution-brief"} for r in requirements],
        "constraint_review": {"counts": {"met": 0, "open": 0, "conflict": 0}, "problems": []},
        "conflict_findings": [finding],
        "verdict": verdict,
        "open": ["Choose a label."],
    }
    kiln_question = (
        "Every shelf in both kilns needs a label. The potter must choose a heatproof mark for the small kiln."
    )
    saved = json.loads(record.read_text())
    saved["open"] = [kiln_question]
    record.write_text(json.dumps(saved))
    assert join(tmp_path, "--review-blueprint", str(record))["open"] == [kiln_question]


def test_example_blueprint_accounts_for_each_hard_constraint(tmp_path: Path) -> None:
    skills = JOIN.parents[2]
    brief_path = skills / "solution-brief/references/example-record.json"
    blueprint_path = skills / "solution-blueprint/references/example-record.json"
    brief = json.loads(brief_path.read_text())
    blueprint = json.loads(blueprint_path.read_text())
    constraints = [r for r in brief["facts"]["requirements"] if r.get("hard")]
    rows = next(b for b in blueprint["section"]["blocks"] if b["title"] == "Hard constraints")["rows"]
    assert all(r["source"] for r in constraints)
    assert len({r["id"] for r in constraints}) == len(constraints)
    assert sorted(row[:2] for row in rows) == sorted([r["id"], r["text"]] for r in constraints)
    reviewed = join(brief_path, "--review-blueprint", str(blueprint_path))
    assert reviewed["constraint_review"] == {"counts": {"met": 1, "open": 3, "conflict": 3}, "problems": []}
    assert "1 met, 3 open and 3 in conflict" in reviewed["verdict"]

    # The verdict stays correct even when the saved table loses, alters or repeats a constraint.
    missing = rows.pop(0)[0]
    changed = rows[0][0]
    rows[0][1] = "Only some cases require this."
    duplicate = rows[-1][0]
    rows.append(rows[-1])
    damaged = tmp_path / "01-solution-blueprint.json"
    damaged.write_text(json.dumps(blueprint))
    result = subprocess.run(
        [sys.executable, str(JOIN), str(brief_path), "--review-blueprint", str(damaged)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 1
    problems = json.loads(result.stdout)["constraint_review"]["problems"]
    assert {p.split(":")[0] for p in problems} == {missing, changed, duplicate}


def test_a_record_and_a_page_of_one_skill_the_newer_wins_and_the_record_on_the_same_day(tmp_path: Path) -> None:
    write_page(
        tmp_path, "ai-pattern", {"decisions": [{"title": "Pattern", "chosen": "page"}]}, "ai-pattern-2026-11-08.json"
    )
    write_record(
        tmp_path, "2026-11-08-0900-ai-pattern", "ai-pattern", "2026-11-08T09:30:00+01:00",
        decisions=[{"title": "Pattern", "chosen": "record"}],
    )  # fmt: skip
    joined = join(tmp_path)
    assert [d["chosen"] for d in joined["merged"]["decisions"]] == ["record"]
    assert joined["pages"]["superseded"] == [
        {
            "file": "ai-pattern-2026-11-08.json",
            "by": "2026-11-08-0900-ai-pattern/01-ai-pattern.json",
            "skill": "ai-pattern",
        }
    ]
    write_page(
        tmp_path, "ai-pattern", {"decisions": [{"title": "Pattern", "chosen": "later"}]}, "ai-pattern-2026-11-09.json"
    )
    assert [d["chosen"] for d in join(tmp_path)["merged"]["decisions"]] == ["later"]


def test_a_run_folder_joins_its_own_records_and_no_earlier_blueprint(tmp_path: Path) -> None:
    """In a process the blueprint joins the run it is a step of: given one run folder, the script reads that run's
    step records alone (not the plan, not another run of the same project), and a blueprint's record is never an
    input. The brief's record names who had to run."""
    run = "2026-11-30-0900-new-solution"
    brief = write_record(
        tmp_path,
        run,
        "solution-brief",
        "2026-11-30T09:20:00+01:00",
        facts={"specialists": ["ai-pattern", "cloud-design"]},
    )
    write_record(tmp_path, run, "ai-pattern", "2026-11-30T09:40:00+01:00", facts={"regions": [{"name": "EU"}]})
    folder = brief.parent.parent
    (folder / "run.json").write_text('{"schema": "record/1"}', encoding="utf-8")
    (folder / "records" / "00-plan.json").write_text('{"schema": "record/1", "skill": "plan"}', encoding="utf-8")
    write_record(tmp_path, "2026-11-29-0900-cloud-design", "cloud-design", "2026-11-29T09:30:00+01:00")
    write_record(tmp_path, "2026-11-29-1000-solution-blueprint", "solution-blueprint", "2026-11-29T10:30:00+01:00")
    joined = join(folder)
    assert sorted(p["skill"] for p in joined["pages"]["read"]) == ["ai-pattern", "solution-brief"]
    assert joined["pages"]["brief_page"] == f"{run}/01-solution-brief.json"
    assert joined["pages"]["missing_skills"] == ["cloud-design"]
    assert joined["pages"]["skipped"] == [] and joined["pages"]["invalid"] == []
    whole = join(tmp_path)  # the project's pages folder reads every run, and skips the earlier blueprint
    assert {p["skill"] for p in whole["pages"]["read"]} == {"ai-pattern", "cloud-design", "solution-brief"}
    assert whole["pages"]["skipped"] == [
        {
            "file": "2026-11-29-1000-solution-blueprint/01-solution-blueprint.json",
            "why": "an earlier blueprint is not an input",
        }
    ]


def test_a_run_over_the_real_example_pages_and_records_does_not_crash() -> None:
    pages = sorted(str(p) for p in ROOT.glob("plugins/*/skills/*/references/example.json"))
    records = sorted(str(p) for p in ROOT.glob("plugins/*/skills/*/references/example-record.json"))
    assert len(pages) + len(records) >= 19
    joined: dict[str, Any] = run_json(JOIN, *pages, *records, "--today", TODAY)
    kinds = {p["skill"]: p["kind"] for p in joined["pages"]["read"]}
    assert {kinds[s] for s in join_facts.DECIDING_SKILLS} == {"record"}, "every deciding skill writes records"
    assert joined["pages"]["invalid"] == []
    assert all(p["has_facts"] for p in joined["pages"]["read"] if p["kind"] == "record")
    assert all(c["type"] and c["pages"] for c in joined["conflicts"])
    json.dumps(joined)


def test_the_pack_depends_on_the_four_specialists() -> None:
    manifest = json.loads((ROOT / "plugins" / "solutions-architect" / ".claude-plugin" / "plugin.json").read_text())
    assert manifest["dependencies"] == ["ai-architect", "data-architect", "software-architect", "cloud-architect"]
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    names = {entry["name"] for entry in market["plugins"]}
    assert set(manifest["dependencies"]) <= names
