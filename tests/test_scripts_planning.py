"""The planning skills' scripts: boundary.py (shared), spec_check.py, split_check.py, estimate_facts.py and
release_facts.py, on the acme-orders fixture and on small repositories made here, and their example records."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, SKILLS, git, load, make_repo, run_json

BOUNDARY = ROOT / "shared" / "boundary.py"
SPEC = SKILLS / "feature-spec" / "scripts" / "spec_check.py"
SPLIT = SKILLS / "ticket-split" / "scripts" / "split_check.py"
TRACKER = SKILLS / "ticket-split" / "scripts" / "tracker.py"
ESTIMATE = SKILLS / "estimate" / "scripts" / "estimate_facts.py"
RELEASE = SKILLS / "release" / "scripts" / "release_facts.py"
boundary = load(BOUNDARY)


def run(path: Path, *args: str) -> tuple[int, Any]:
    done = subprocess.run([sys.executable, str(path), *args], capture_output=True, text=True, check=False, timeout=120)
    return done.returncode, json.loads(done.stdout) if done.stdout.strip() else done.stderr


def example(skill: str) -> dict[str, Any]:
    record: dict[str, Any] = json.loads((SKILLS / skill / "references" / "example-record.json").read_text("utf-8"))
    return record


def code_block(record: dict[str, Any], title: str) -> str:
    block = next(b for b in record["section"]["blocks"] if b.get("title") == title and b["type"] == "code")
    return str(block["code"])


ITEM = code_block(example("feature-spec"), "The item file")
PLAN = code_block(example("ticket-split"), "The work-item plan")
ITEM_SPLIT = code_block(example("ticket-split"), "The feature file")


def commit(repo: Path, message: str, when: str, author_when: str | None = None) -> None:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
        "GIT_AUTHOR_DATE": author_when or when,
        "GIT_COMMITTER_DATE": when,
    }
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, env=env)
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "commit", "-q", "--no-verify", "-m", message],
        cwd=repo,
        check=True,
        env=env,
    )


def write(repo: Path, rel: str, text: str) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------- boundary.py


def test_the_rules_are_the_four_levels_of_adr_0020_highest_first() -> None:
    out = run_json(BOUNDARY, "--rules")
    assert [r["level"] for r in out["rules"]] == ["architecture", "epic", "feature", "task"]
    assert out["rules"][2]["rule"] == "one capability a user sees, or a new contract (an API, a message, a schema)"
    assert out["rules"][3]["rule"] == "one pull request in one deployable, with no new contract"


def test_the_boundary_of_paths_in_the_orders_fixture(acme: Path) -> None:
    out = run_json(BOUNDARY, str(acme), "src/acme_orders/server.py", "src/acme_orders/pricing.py", "docs/api.md",
                   "tests/test_server.py")  # fmt: skip
    assert out["deployables"] == [{"folder": ".", "manifest": "pyproject.toml", "name": "acme-orders"}]
    server, pricing, doc, new = out["paths"]
    assert [(c["kind"], c["line"]) for c in server["contracts"]] == [("route", 12), ("route", 13), ("route", 15)]
    assert server["tests"] == [] and server["deployable"] == "acme-orders"
    assert pricing["tests"] == ["tests/test_pricing.py"] and pricing["contracts"] == []
    assert doc["contracts"] == [] and (new["exists"], new["test"], new["lines"]) == (False, True, 0)
    assert out["summary"] == {
        "deployables": ["acme-orders"],
        "contracts": 3,
        "untested": ["src/acme_orders/server.py"],
        "new": ["tests/test_server.py"],
        "hint": None,
    }


def test_paths_in_two_deployables_hint_an_epic(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path / "shop",
        {
            "docker-compose.yml": "services:\n  api:\n    build: ./api\n  web:\n    build:\n      context: ./web\n",
            "api/pyproject.toml": '[project]\nname = "shop-api"\n',
            "api/src/shop_api/routes.py": '@app.get("/orders")\ndef orders():\n    return []\n',
            "web/package.json": '{"name": "shop-web"}\n',
            "web/src/orders.ts": "export const x = 1;\n",
            "db/migrations/001_orders.sql": "CREATE TABLE orders (id int);\n",
        },
    )
    out = run_json(
        BOUNDARY, str(repo), "api/src/shop_api/routes.py", "web/src/orders.ts", "db/migrations/001_orders.sql"
    )
    assert {d["name"] for d in out["deployables"]} == {"shop-api", "shop-web"}
    routes, web, migration = out["paths"]
    assert (routes["deployable"], web["deployable"], migration["deployable"]) == ("shop-api", "shop-web", "shop")
    assert routes["contracts"][0]["kind"] == "route"
    assert [c["text"] for c in migration["contracts"]][:2] == ["a .sql file", "a migration"]
    assert out["summary"]["hint"] == {"level": "epic", "rule": "several features, or work across several deployables"}


def test_paths_in_a_ticket_with_their_marks() -> None:
    body = (
        "# Do it\n\n## What it touches\n\n- `src/a.py`\n- `tests/test_a.py` (new)\n- `src/b.py`, read, not changed\n"
        "- docs/a.md and more words\n- nothing here\n\n## Notes\n\n- `src/c.py` is not touched\n"
    )
    assert boundary.paths_in_ticket(body) == [
        {"path": "src/a.py", "new": False, "read_only": False},
        {"path": "tests/test_a.py", "new": True, "read_only": False},
        {"path": "src/b.py", "new": False, "read_only": True},
        {"path": "docs/a.md", "new": False, "read_only": False},
    ]
    assert boundary.paths_in_ticket("## Šta dira\n\n- `src/x.py`\n") == [
        {"path": "src/x.py", "new": False, "read_only": False}
    ]


def test_boundary_refuses_a_missing_folder(tmp_path: Path) -> None:
    code, err = run(BOUNDARY, str(tmp_path / "nope"))
    assert code == 2 and "not a folder" in err


# ---------------------------------------------------------------------------- spec_check.py


def test_the_example_item_file_passes_and_gives_the_record_its_criteria(tmp_path: Path, acme: Path) -> None:
    draft = tmp_path / "day-totals-api.md"
    draft.write_text(ITEM, encoding="utf-8")
    code, out = run(SPEC, str(draft), "--where", "docs/product/features/day-totals-api.md", "--repo", str(acme))
    assert code == 0, out
    assert (out["ok"], out["level"], out["plan_rows"], out["warnings"]) == (True, "feature", 0, [])
    record = example("feature-spec")
    assert out["criteria"] == record["facts"]["criteria"]
    assert out["rule"] == record["facts"]["level"]["rule"]
    paths = [r[0] for r in next(b for b in record["section"]["blocks"] if b.get("title") == "Boundary")["rows"]]
    facts = run_json(BOUNDARY, str(acme), *paths)
    assert facts["summary"]["contracts"] == record["facts"]["contract_surfaces"] == 5
    assert len(paths) == record["facts"]["paths_reached"]


@pytest.mark.parametrize(
    ("old", "new", "problem"),
    [
        ("Level: feature,", "Level: architecture,", "the architecture level has no item file"),
        ("Level: feature,", "Level: task,", "a task lives only in the tracker"),
        ('by the rule "one capability', 'because "one capability', "no `Level: <epic or feature>"),
        (" Tracker: not written yet.", "", "no `Tracker:`"),
        (
            ": `test_totals_for_an_empty_day` in `tests/test_server.py` (new)",
            "",
            "acceptance criterion without its test",
        ),
        ("|---|---|---|---|\n", "|---|---|---|---|\n| A task | task | - | planned |\n", "the Plan table has 1 row"),
        ("(docs/finance-export.md:3)", "(/home/someone/acme/docs/finance-export.md)", "only on one machine"),
        ("## Open\n", "## Unknowns\n", "template: missing heading: ## Open"),
    ],
)
def test_spec_check_refuses_what_the_rules_forbid(tmp_path: Path, old: str, new: str, problem: str) -> None:
    assert old in ITEM
    draft = tmp_path / "item.md"
    draft.write_text(ITEM.replace(old, new, 1), encoding="utf-8")
    code, out = run(SPEC, str(draft))
    assert code == 1 and any(problem in p for p in out["problems"]), out["problems"]


@pytest.mark.parametrize(
    ("reference", "valid"),
    [
        ("Finance signs off after reviewing the workbook (new)", False),
        ("Review `docs/guide.md` against the acceptance tests", False),
        ("`approval` in `finance.xlsx`", False),
        ("`docs/decisions.md#sign-off`", False),
        ("case `odbij duplikat` u `prijem/provere.t`", True),
        ("case `Zatvori porudžbinu` u `isporuka/Provere`", True),
        ("Manual `summary` — review the totals → sign-off", False),
        ("`LedgerTests.RejectsDuplicate` (new)", True),
        ("`orders: stored credit` in `spec/ledger.feature`", True),
        ("command `./scripts/check-ledger --sample four`", True),
        ("Manual `receipt` — load sample A twice → exactly one row remains", True),
    ],
)
def test_spec_check_validates_the_planned_test_reference(tmp_path: Path, reference: str, valid: bool) -> None:
    old = "`test_totals_for_a_day` in `tests/test_server.py` (new)"
    path = tmp_path / "item.md"
    path.write_text(ITEM.replace(old, reference, 1))
    status, result = run(SPEC, str(path))
    assert status == (0 if valid else 1)
    assert result["criteria"][0]["test"] == reference
    assert any("needs a named test" in problem for problem in result["problems"]) is not valid


def test_spec_check_warns_on_a_rule_in_other_words_and_a_place_taken(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "r", {"docs/product/features/day-totals-api.md": "# old\n"})
    draft = tmp_path / "item.md"
    draft.write_text(ITEM.replace("one capability a user sees", "a capability users see"), encoding="utf-8")
    code, out = run(SPEC, str(draft), "--where", "docs/product/features/day-totals-api.md", "--repo", str(repo))
    assert code == 0
    assert any("not the ADR 0020 rule of the feature level" in w for w in out["warnings"])
    assert any("exists already" in w for w in out["warnings"])
    code, out = run(SPEC, str(draft), "--where", "docs/features/x.md")
    assert code == 1 and any("docs/product/features/<item>.md" in p for p in out["problems"])


# ---------------------------------------------------------------------------- split_check.py


def plan_file(tmp_path: Path, plan: dict[str, Any] | None = None) -> Path:
    path = tmp_path / "work-items.json"
    path.write_text(json.dumps(plan) if plan is not None else PLAN, encoding="utf-8")
    return path


def test_the_example_split_passes_and_the_tracker_writer_accepts_it(tmp_path: Path, acme: Path) -> None:
    draft = tmp_path / "day-totals-api.md"
    draft.write_text(ITEM_SPLIT, encoding="utf-8")
    plan = plan_file(tmp_path)
    code, out = run(SPLIT, str(plan), "--repo", str(acme), "--item-draft", str(draft))
    assert code == 0, out
    record = example("ticket-split")
    assert out["order"] == ["day-totals-api", *[t["key"] for t in record["facts"]["tasks"]]]
    assert [[p["path"] for p in t["touches"]] for t in out["tasks"]] == [t["touches"] for t in record["facts"]["tasks"]]
    assert out["overlaps"] == [] and len(out["warnings"]) == 2  # the contract surfaces of storage.py and server.py
    assert sum(len(p["contracts"]) for t in out["tasks"] for p in t["touches"]) == 5
    assert record["facts"]["contract_surfaces_touched"] == 5
    # The plan is exactly what tracker.py reads: in a copy of the repository with the feature file, `plan` passes.
    repo = tmp_path / "repo"
    shutil.copytree(acme, repo)
    (repo / "docs" / "product" / "features").mkdir(parents=True)
    shutil.copy(draft, repo / "docs" / "product" / "features" / "day-totals-api.md")
    code, out = run(TRACKER, "plan", str(plan), "--repo", str(repo))
    assert code == 0 and out["status"] == "ok" and out["apply"].startswith("refused")
    assert git(repo, "status", "--porcelain").strip() == "?? docs/product/"


def task(key: str, touches: str, parent: str = "feat") -> dict[str, Any]:
    title = f"Change {key}"
    body = (
        f"# {title}\n\n## Problem\n\nSomething is missing. Someone needs it.\n\n## Acceptance criteria\n\n"
        f"- It works: `test_{key}` in `tests/test_{key}.py` (new)\n\n## Parent\n\nThe feature.\n\n## Level\n\n"
        f"task: one pull request in one deployable, with no new contract\n\n## What it touches\n\n{touches}\n"
    )
    return {"key": key, "level": "task", "title": title, "body": body, "parent": parent, "labels": [],
            "level_rule": "one pull request in one deployable, with no new contract"}  # fmt: skip


FEATURE = {"key": "feat", "level": "feature", "title": "A feature", "body": "The feature.", "labels": [],
           "level_rule": "one capability a user sees, or a new contract (an API, a message, a schema)"}  # fmt: skip


@pytest.fixture
def shop(tmp_path: Path) -> Path:
    repo = make_repo(
        tmp_path / "shop",
        {
            "api/pyproject.toml": '[project]\nname = "shop-api"\n',
            "api/src/shop_api/app.py": "x = 1\n",
            "web/package.json": '{"name": "shop-web"}\n',
            "web/src/app.ts": "export const x = 1;\n",
            "docs/product/features/a-feature.md": "# A feature\n\nLevel: feature. Tracker: none.\n\n## Plan\n\n"
            "| Child | Level | Tracker | Status |\n|---|---|---|---|\n",
        },
    )
    return repo


def split(tmp_path: Path, repo: Path, items: list[dict[str, Any]]) -> tuple[int, Any]:
    plan = {"item_file": "docs/product/features/a-feature.md", "item_key": "feat", "items": items}
    return run(SPLIT, str(plan_file(tmp_path, plan)), "--repo", str(repo))


def test_split_validates_ticket_bodies_in_read_only_storage(
    tmp_path: Path, shop: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    items = [FEATURE, task("data", "- `api/src/shop_api/app.py`")]
    plan = plan_file(tmp_path, {"item_file": "docs/product/features/a-feature.md", "item_key": "feat", "items": items})

    def deny_temporary_storage(*args: object, **kwargs: object) -> None:
        raise PermissionError("read-only storage")

    monkeypatch.setattr(tempfile, "TemporaryDirectory", deny_temporary_storage)
    result = load(SPLIT).check(plan, shop, None)
    assert result["ok"], result["problems"]


def test_split_check_refuses_a_task_across_two_deployables(tmp_path: Path, shop: Path) -> None:
    code, out = split(tmp_path, shop, [FEATURE, task("both", "- `api/src/shop_api/app.py`\n- `web/src/app.ts`")])
    assert code == 1 and any("reaches 2 deployables (shop-api, shop-web)" in p for p in out["problems"])


def test_split_check_wants_parents_first_a_feature_parent_and_a_path(tmp_path: Path, shop: Path) -> None:
    epic = {
        **FEATURE,
        "key": "big",
        "level": "epic",
        "level_rule": "several features, or work across several deployables",
    }
    items = [task("late", "- `api/src/shop_api/app.py`"), FEATURE, epic, task("orphan", "- nothing", parent="big")]
    code, out = split(tmp_path, shop, items)
    assert code == 1
    assert any("its parent 'feat' comes after it" in p for p in out["problems"])
    assert any("orphan: a task's parent is the feature" in p for p in out["problems"])
    assert any("orphan: What it touches names no file" in p for p in out["problems"])


def test_split_check_passes_on_tracker_s_checks_and_warns_on_shared_files(tmp_path: Path, shop: Path) -> None:
    broken = task("broken", "- `api/src/shop_api/app.py`")
    broken["body"] = broken["body"].replace("## Level\n", "## Stage\n")
    code, out = split(tmp_path, shop, [FEATURE, broken])
    assert code == 1 and any("missing heading: ## Level" in p for p in out["problems"]), out["problems"]
    items = [FEATURE, task("one", "- `api/src/shop_api/app.py`"), task("two", "- `api/src/shop_api/app.py`")]
    code, out = split(tmp_path, shop, items)
    assert code == 0, out
    assert out["overlaps"] == [{"path": "api/src/shop_api/app.py", "tasks": ["one", "two"]}]
    assert any("one and two both touch" in w for w in out["warnings"])


# The epic mode: an epic's split names its features, each in one deployable with its own item file, and no tasks.
EPIC = {"key": "big", "level": "epic", "title": "A shop that sells", "body": "The epic.", "labels": [], "id": 7,
        "level_rule": "several features, or work across several deployables"}  # fmt: skip


def feature(key: str, touches: str, parent: str = "big") -> dict[str, Any]:
    title = f"Offer {key}"
    body = (
        f"# {title}\n\n## Problem\n\nSomething is missing. Someone needs it.\n\n## Acceptance criteria\n\n"
        f"- It works: `test_{key}` in `tests/test_{key}.py` (new)\n\n## Parent\n\nThe epic.\n\n## Level\n\n"
        "feature: one capability a user sees, or a new contract (an API, a message, a schema)\n\n"
        f"## What it touches\n\n{touches}\n"
    )
    return {**FEATURE, "key": key, "title": title, "body": body, "parent": parent}


def epic_split(tmp_path: Path, repo: Path, items: list[dict[str, Any]]) -> tuple[int, Any]:
    (repo / "docs" / "product" / "features" / "a-shop.md").write_text(
        "# A shop that sells\n\nLevel: epic. Tracker: #7.\n\n## Plan\n\n| Child | Level | Tracker | Status |\n"
        "|---|---|---|---|\n",
        encoding="utf-8",
    )
    plan = {"item_file": "docs/product/features/a-shop.md", "item_key": "big", "items": items}
    return run(SPLIT, str(plan_file(tmp_path, plan)), "--repo", str(repo))


def test_an_epic_split_names_features_each_in_one_deployable_with_its_file(tmp_path: Path, shop: Path) -> None:
    api = feature("orders-api", "- `docs/product/features/orders-api.md` (new)\n- `api/src/shop_api/app.py`")
    page = feature("orders-page", "- `docs/product/features/orders-page.md` (new)\n- `web/src/app.ts`")
    code, out = epic_split(tmp_path, shop, [EPIC, api, page])
    assert code == 0, out
    assert out["mode"] == "epic" and out["tasks"] == [] and out["problems"] == []
    assert [(f["key"], f["item_file"], f["deployables"]) for f in out["features"]] == [
        ("orders-api", "docs/product/features/orders-api.md", ["shop-api"]),
        ("orders-page", "docs/product/features/orders-page.md", ["shop-web"]),
    ]
    # the tracker writer takes the same plan: the epic exists, so its features are created and linked to it
    code, plan = run(TRACKER, "plan", str(tmp_path / "work-items.json"), "--repo", str(shop))
    assert code == 0 and plan["status"] == "ok", plan


def test_an_epic_split_refuses_tasks_two_deployables_a_missing_file_and_another_parent(
    tmp_path: Path, shop: Path
) -> None:
    both = feature("both", "- `docs/product/features/both.md` (new)\n- `api/src/shop_api/app.py`\n- `web/src/app.ts`")
    nofile = feature("nofile", "- `api/src/shop_api/app.py`")
    stray = feature("stray", "- `docs/product/features/stray.md` (new)\n- `api/src/shop_api/app.py`", parent="other")
    other = {**EPIC, "key": "other", "id": 8}
    items = [EPIC, other, both, nofile, stray, task("early", "- `api/src/shop_api/app.py`", parent="both")]
    code, out = epic_split(tmp_path, shop, items)
    assert code == 1 and out["mode"] == "epic"
    problems = " | ".join(out["problems"])
    assert "both: it reaches 2 deployables (shop-api, shop-web)" in problems
    assert "nofile: What it touches names no item file" in problems
    assert "stray: a feature's parent is the epic it belongs to, big" in problems
    assert "early: an epic's split names its features, not tasks" in problems
    broken = feature("broken", "- `docs/product/features/broken.md` (new)")
    broken["body"] = broken["body"].replace("## Parent\n", "## Owner\n")
    code, out = epic_split(tmp_path, shop, [EPIC, broken])
    assert code == 1 and any("broken].body: missing heading: ## Parent" in p for p in out["problems"]), out


def test_a_feature_split_is_the_feature_mode(tmp_path: Path, shop: Path) -> None:
    code, out = split(tmp_path, shop, [FEATURE, task("one", "- `api/src/shop_api/app.py`")])
    assert code == 0 and out["mode"] == "feature" and out["features"] == []


# ---------------------------------------------------------------------------- estimate_facts.py


def test_the_example_estimate_is_what_the_script_counts(tmp_path: Path, acme: Path) -> None:
    out = run_json(ESTIMATE, str(acme), "--plan", str(plan_file(tmp_path)))
    record = example("estimate")
    assert out["history"] == {"months": 24, "changes_from_git": 13, "merges": 0, "pull_requests": 0,
                              "known_durations": 0}  # fmt: skip
    ranges = [(t["title"], t["range"]["low"], t["range"]["high"], t["range"]["from"]) for t in out["tasks"]]
    assert [(r[0], r[1], r[2]) for r in ranges] == [(r["task"], r["low"], r["high"]) for r in record["facts"]["ranges"]]
    assert {r[3] for r in ranges} == {"size"}
    assert (out["total"]["low"], out["total"]["high"]) == (1.75, 5.5) == tuple(record["facts"]["total"].values())[:2]
    route = out["tasks"][1]
    assert [u["kind"] for u in route["unknowns"]] == ["no test", "contract"] and record["facts"]["unknowns"] == 2
    assert route["size"]["bucket"] == "one or two code files" and route["size"]["lines_now"] == 53
    storage = out["tasks"][0]["touches"][1]
    assert (storage["read_only"], storage["fan_in"]) == (True, 3)  # read only, so its importers do not widen it
    assert out["cannot_say"] == record["open"]


def merged_repo(path: Path) -> Path:
    """Three branches merged with --no-ff, each changing src/app.py over one, two and four days."""
    repo = make_repo(path, {"pyproject.toml": '[project]\nname = "app"\n', "src/app.py": "x = 0\n"})
    for n, days in enumerate((1, 2, 4), 1):
        subprocess.run(["git", "checkout", "-q", "-b", f"b{n}"], cwd=repo, check=True)
        write(repo, "src/app.py", f"x = {n}\n")
        commit(repo, f"work {n}", f"2026-0{n}-01T09:00:00+00:00")
        write(repo, f"src/part{n}.py", "y = 1\n")
        commit(repo, f"more {n}", f"2026-0{n}-0{1 + days}T08:00:00+00:00")
        subprocess.run(["git", "checkout", "-q", "main"], cwd=repo, check=True)
        env = {**os.environ, "GIT_COMMITTER_DATE": f"2026-0{n}-0{1 + days}T09:00:00+00:00",
               "GIT_AUTHOR_DATE": f"2026-0{n}-0{1 + days}T09:00:00+00:00"}  # fmt: skip
        who = ["-c", "user.name=T", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *who, "merge", "-q", "--no-ff", "-m", f"m{n}", f"b{n}"], cwd=repo, check=True, env=env)
    return repo


def test_merges_give_durations_and_the_range_is_their_middle_half(tmp_path: Path) -> None:
    repo = merged_repo(tmp_path / "app")
    out = run_json(ESTIMATE, str(repo), "--task", "t=src/app.py")
    assert out["history"]["merges"] == 3 and out["history"]["known_durations"] == 3
    (one,) = out["tasks"]
    assert one["history"]["same_files"]["days"] == {"min": 1.0, "p25": 1.5, "median": 2.0, "p75": 3.0, "max": 4.0}
    assert one["range"]["from"] == "history" and one["range"]["low"] == 1.5
    assert one["range"]["high"] == 4.5  # 3.0 widened by half: no test names src/app.py
    assert "middle half of 3 earlier changes that share a file" in one["range"]["basis"]
    assert not any("how long any change took" in c for c in out["cannot_say"])


def test_pull_requests_and_rebased_commits_give_durations(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "lib", {"lib/core.py": "a = 1\n", "tests/test_core.py": "from lib import core\n"})
    write(repo, "lib/core.py", "a = 2\n")
    commit(repo, "rebased", "2026-03-05T10:00:00+00:00", author_when="2026-03-03T10:00:00+00:00")
    prs = tmp_path / "prs.json"
    prs.write_text(json.dumps([
        {"number": 7, "createdAt": "2026-02-01T00:00:00Z", "mergedAt": "2026-02-03T00:00:00Z",
         "files": [{"path": "lib/core.py", "additions": 3, "deletions": 1}],
         "commits": [{"authoredDate": "2026-01-31T00:00:00Z"}]},
        {"number": 8, "createdAt": "2026-02-10T00:00:00Z", "mergedAt": "2026-02-11T00:00:00Z",
         "files": [{"path": "lib/core.py"}], "commits": []},
        {"number": 9, "createdAt": "2026-02-10T00:00:00Z", "mergedAt": None, "files": []},
    ]))  # fmt: skip
    out = run_json(ESTIMATE, str(repo), "--task", "t=lib/core.py", "--prs", str(prs))
    assert out["history"]["pull_requests"] == 2 and out["history"]["known_durations"] == 3
    same = out["tasks"][0]["history"]["same_files"]
    assert same["known"] == 3 and same["days"]["min"] == 1.0 and same["days"]["max"] == 3.0
    assert out["tasks"][0]["touches"][0]["tests"] == ["tests/test_core.py"]
    assert not any("pull requests: none were read" in c for c in out["cannot_say"])


def test_estimate_refuses_bad_input(tmp_path: Path, acme: Path) -> None:
    assert run(ESTIMATE, str(acme))[0] == 2
    assert run(ESTIMATE, str(acme), "--task", "nopaths")[0] == 2
    empty = plan_file(tmp_path, {"item_file": "x.md", "items": [FEATURE]})
    code, err = run(ESTIMATE, str(acme), "--plan", str(empty))
    assert code == 2 and "no task to estimate" in err


# ---------------------------------------------------------------------------- release_facts.py


def test_the_example_release_is_what_the_script_finds(acme: Path) -> None:
    out = run_json(RELEASE, str(acme), "--date", "2026-11-30")
    facts = example("release")["facts"]
    assert out["last_tag"] == facts["last_tag"] and out["range"] == facts["range"] == "v0.4.0..HEAD"
    assert [c["sha"] for c in out["commits"]] == ["f36ec1c", "c376ea1", "49bc16d"]
    assert (out["counts"]["commits"], out["counts"]["conventional"], out["counts"]["unclassified"]) == (3, 1, 2)
    assert out["bump"]["unclassified"] == ["c376ea1", "49bc16d"] and out["bump"]["certain"] is False
    assert [c["prefix"] for c in out["commits"]] == [None, "report", "importer"]
    assert out["tests_removed"] == [{"commit": "49bc16d", "subject": "importer: simplify amount parsing",
                                     "file": "tests/test_importer.py", "test": "test_decimal_comma"}]  # fmt: skip
    assert out["counts"]["tests_removed"] == facts["tests_removed"] == 1
    assert out["version"]["current"] == facts["bump"]["current"] and out["version"]["agree"] is True
    assert [f["file"] for f in out["version"]["files"]] == facts["version_files"]
    assert [c["command"] for c in out["checks"]] == facts["checks"][:2]
    assert out["changelog"]["format"] == "none" and out["changelog"]["draft_format"] == "keep-a-changelog"
    assert out["rollback"]["previous"]["name"] == "v0.4.0"
    assert all(out["rollback"][k] == [] for k in ("schema_changes", "dependency_changes", "settings_added",
                                                  "deploy_changes"))  # fmt: skip
    assert git(acme, "tag", "--list").split() == ["v0.4.0"] and git(acme, "status", "--porcelain") == ""


@pytest.fixture
def conventional(tmp_path: Path) -> Path:
    repo = make_repo(
        tmp_path / "svc",
        {
            "pyproject.toml": '[project]\nname = "svc"\nversion = "1.2.3"\n',
            "src/svc/__init__.py": '__version__ = "1.2.3"\n',
            "CHANGELOG.md": "# Changelog\n\n## [Unreleased]\n\n## [1.2.3] - 2026-01-02\n\n### Added\n\n- x\n",
            "Makefile": "test:\n\tpytest\nlint:\n\truff check .\nhelp:\n\techo\n",
            "tests/test_svc.py": "def test_old():\n    pass\n",
        },
    )
    subprocess.run(["git", "tag", "v1.2.3"], cwd=repo, check=True)
    write(repo, "src/svc/api.py", 'import os\nURL = os.environ.get("SVC_NEW_URL")\n')
    commit(repo, "feat(api): add the orders route", "2026-02-01T10:00:00+00:00")
    write(repo, "src/svc/fix.py", "y = 1\n")
    commit(repo, "fix: round once per order (#12)", "2026-02-02T10:00:00+00:00")
    write(repo, "db/migrations/002.sql", "ALTER TABLE orders ADD COLUMN note text;\n")
    commit(repo, "feat!: drop the old export", "2026-02-03T10:00:00+00:00")
    write(repo, "tests/test_svc.py", "x = 1\n")
    write(repo, "pyproject.toml", '[project]\nname = "svc"\nversion = "1.2.3"\ndependencies = ["requests"]\n')
    commit(repo, "chore: tidy", "2026-02-04T10:00:00+00:00")
    return repo


def test_conventional_commits_set_the_bump_the_changelog_and_the_rollback_facts(conventional: Path) -> None:
    out = run_json(RELEASE, str(conventional), "--date", "2026-11-30")
    assert out["bump"]["level"] == "major" and out["bump"]["next"] == "2.0.0" and out["bump"]["certain"] is True
    assert out["counts"]["breaking"] == 1 and out["pull_requests"]["from_history"] == [12]
    draft = out["changelog"]["draft"]
    assert out["changelog"]["format"] == "keep-a-changelog" and draft.startswith("## [2.0.0] - 2026-11-30\n")
    assert "### Breaking\n\n- drop the old export" in draft and "### Added\n\n- add the orders route" in draft
    assert "### Fixed\n\n- round once per order (#12)" in draft and "tidy" not in draft
    assert [c["command"] for c in out["checks"]] == ["make test", "make lint"]
    assert [t["test"] for t in out["tests_removed"]] == ["test_old"]
    rollback = out["rollback"]
    assert rollback["schema_changes"][0]["path"] == "db/migrations/002.sql"
    assert rollback["dependency_changes"] == ["pyproject.toml"] and rollback["settings_added"] == ["SVC_NEW_URL"]
    assert rollback["previous"]["name"] == "v1.2.3"


def test_before_1_0_a_breaking_change_raises_the_minor_and_headings_keep_their_shape(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "tool", {"CHANGES.md": "# Changes\n\n## v0.3.0 (2026-01-02)\n\n- first\n"})
    subprocess.run(["git", "tag", "v0.3.0"], cwd=repo, check=True)
    write(repo, "a.py", "x = 1\n")
    commit(repo, "refactor!: rename the flag", "2026-03-01T10:00:00+00:00")
    out = run_json(RELEASE, str(repo), "--date", "2026-11-30")
    assert (out["bump"]["level"], out["bump"]["next"]) == ("minor", "0.4.0")
    assert "before 1.0.0" in out["bump"]["rule"]
    assert out["changelog"]["format"] == "version-headings"
    assert out["changelog"]["draft"].startswith("## v0.4.0 (2026-11-30)\n")


def test_a_first_release_and_a_pull_request_export(tmp_path: Path) -> None:
    repo = make_repo(tmp_path / "new", {"a.py": "x = 1\n"})
    out = run_json(RELEASE, str(repo), "--date", "2026-11-30")
    assert out["first_release"] is True and out["last_tag"] is None and out["range"] == "HEAD"
    assert out["bump"]["next"] is None and out["rollback"]["previous"] is None
    subprocess.run(["git", "tag", "v1.0.0"], cwd=repo, check=True)
    prs = tmp_path / "prs.json"
    prs.write_text(json.dumps([
        {"number": 1, "title": "old", "mergedAt": "2000-01-01T00:00:00Z", "labels": []},
        {"number": 2, "title": "new", "mergedAt": "2999-01-01T00:00:00Z", "labels": [{"name": "feature"}]},
    ]))  # fmt: skip
    out = run_json(RELEASE, str(repo), "--prs", str(prs), "--date", "2026-11-30")
    assert out["pull_requests"]["from_export"] == [
        {"number": 2, "title": "new", "merged": "2999-01-01T00:00:00Z", "labels": ["feature"]}
    ]


def test_release_refuses_a_folder_without_git_and_a_bad_date(tmp_path: Path, acme: Path) -> None:
    code, err = run(RELEASE, str(tmp_path))
    assert code == 2 and "git" in err
    assert run(RELEASE, str(acme), "--date", "30.11.2026")[0] == 2
