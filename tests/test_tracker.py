"""The tracker writer: plan, apply and status against fake gh and az on PATH, with no network (ADRs 0021, 0025)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from conftest import ROOT, load

SCRIPT = ROOT / "shared" / "tracker.py"
SCHEMA = json.loads((ROOT / "shared" / "work-items-schema.json").read_text(encoding="utf-8"))
tracker = load(SCRIPT)

# A fake gh or az: it logs each call (its arguments, its JSON stdin, its folder) and answers from recorded JSON, the
# first rule whose words all occur in the arguments, each answer of a rule in turn and the last one again after that.
FAKE = """#!@PYTHON@
import json, os, sys
from pathlib import Path

folder = Path(os.environ["FAKE_TRACKER_DIR"])
tool, args = Path(sys.argv[0]).name, sys.argv[1:]
stdin = sys.stdin.read()
with (folder / "calls.jsonl").open("a", encoding="utf-8") as log:
    entry = {"tool": tool, "argv": args, "stdin": json.loads(stdin) if stdin else None, "cwd": os.getcwd()}
    log.write(json.dumps(entry) + "\\n")
used_file = folder / "used.json"
used = json.loads(used_file.read_text(encoding="utf-8")) if used_file.exists() else {}
line = " ".join(args)
for n, rule in enumerate(json.loads((folder / "answers.json").read_text(encoding="utf-8"))):
    if rule["tool"] == tool and all(word in line for word in rule["match"]):
        turn = used.get(str(n), 0)
        used[str(n)] = turn + 1
        used_file.write_text(json.dumps(used), encoding="utf-8")
        answer = rule["answers"][min(turn, len(rule["answers"]) - 1)]
        sys.stdout.write(answer.get("stdout", ""))
        sys.stderr.write(answer.get("stderr", ""))
        sys.exit(answer.get("exit", 0))
sys.stderr.write("fake " + tool + ": no recorded answer for " + line + "\\n")
sys.exit(1)
"""

ITEM_FILE = "docs/product/features/tracker-writer.md"
FEATURE = "Write the approved work items to the tracker"
TASK_RULE = "one pull request in one deployable, with no new contract"
FEATURE_RULE = "one capability a user sees"
ITEM_TEXT = f"""# {FEATURE}

Level: feature, by the rule "{FEATURE_RULE}". Tracker: {{{{link to the work item}}}}.

## Problem

Work items are typed by hand from the approved plan.

## Plan

| Child | Level | Tracker | Status |
|---|---|---|---|
| {{{{Child}}}} | {{{{feature or task}}}} | {{{{link}}}} | {{{{planned, in progress, done}}}} |
| Plan the calls without writing | task |  | planned |

## Decisions

- None yet.
"""
TYPES = {"epic": "epic", "feature": "feature", "task": "task"}
AZURE_TYPES = {"epic": "Epic", "feature": "Feature", "task": "User Story"}


def task_body(title: str) -> str:
    return f"""# {title}

## Problem

A person approving a plan of work items cannot see the calls. They approve blind.

## Acceptance criteria

- The calls are printed and nothing is written: tests/test_tracker.py

## Parent

{FEATURE}

## Level

task: {TASK_RULE}

## What it touches

- `shared/tracker.py`
"""


def task(key: str, title: str, parent: str = "writer", **extra: Any) -> dict[str, Any]:
    item = {"key": key, "level": "task", "title": title, "body": task_body(title), "parent": parent, "labels": []}
    return {**item, "level_rule": TASK_RULE, **extra}


def feature(**extra: Any) -> dict[str, Any]:
    body = f"The plan of this feature is {ITEM_FILE}.\n"
    item = {"key": "writer", "level": "feature", "title": FEATURE, "body": body, "labels": []}
    return {**item, "level_rule": FEATURE_RULE, **extra}


def github_plan() -> dict[str, Any]:
    """A feature and two tasks, a task first: the writer puts parents first."""
    return {
        "item_file": ITEM_FILE,
        "item_key": "writer",
        "items": [
            task("plan-calls", "Plan the calls without writing"),
            feature(),
            task("write-ids", "Write the ids back"),
        ],
    }


def issue(number: int) -> dict[str, Any]:
    return {"id": 9000 + number, "number": number, "html_url": f"https://github.com/example-user/tool/issues/{number}"}


def work_item(number: int) -> dict[str, Any]:
    return {
        "id": number,
        "url": f"https://dev.azure.com/example-org/_apis/wit/workItems/{number}",
        "_links": {"html": {"href": f"https://dev.azure.com/example-org/example-project/_workitems/edit/{number}"}},
    }


def gh_answers(issues: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    created = issues or [{"stdout": json.dumps(issue(n))} for n in (1, 2, 3)]
    return [
        {"tool": "gh", "match": ["/labels", "--paginate"], "answers": [{"stdout": "bug\nfeature\n"}]},
        {"tool": "gh", "match": ["POST", "/labels"], "answers": [{"stdout": "{}"}]},
        {"tool": "gh", "match": ["POST", "/sub_issues"], "answers": [{"stdout": "{}"}]},
        {"tool": "gh", "match": ["POST", "/issues"], "answers": created},
    ]


class Fakes:
    """The fake gh and az, the folder they log to, and how the tracker writer runs with them first on PATH."""

    def __init__(self, root: Path) -> None:
        self.folder = root / "fake"
        self.bin = root / "bin"
        self.home = root / "home"
        for folder in (self.folder, self.bin, self.home):
            folder.mkdir()
        for tool in ("gh", "az"):
            path = self.bin / tool
            path.write_text(FAKE.replace("@PYTHON@", sys.executable), encoding="utf-8")
            path.chmod(0o755)
        self.answer([])

    def answer(self, answers: list[dict[str, Any]]) -> None:
        (self.folder / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
        (self.folder / "used.json").unlink(missing_ok=True)

    def calls(self) -> list[dict[str, Any]]:
        log = self.folder / "calls.jsonl"
        lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
        return [json.loads(line) for line in lines]

    def forget(self) -> None:
        (self.folder / "calls.jsonl").unlink(missing_ok=True)

    def run(self, *args: str | Path) -> tuple[int, dict[str, Any]]:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GH_", "AZURE_", "CLAUDE_PROCESS"))}
        env |= {
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.home),
            "FAKE_TRACKER_DIR": str(self.folder),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
            env=env,
        )
        return proc.returncode, json.loads(proc.stdout) if proc.stdout.strip() else {"stderr": proc.stderr}


@pytest.fixture
def fakes(tmp_path: Path) -> Fakes:
    return Fakes(tmp_path)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    path = tmp_path / "repo"
    (path / "docs" / "product" / "features").mkdir(parents=True)
    (path / ITEM_FILE).write_text(ITEM_TEXT, encoding="utf-8")
    return path


def write_plan(folder: Path, plan: dict[str, Any], name: str = "work-items.json") -> Path:
    path = folder / name
    path.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    return path


def write_profile(folder: Path, **tracker_fields: Any) -> Path:
    settings = {"kind": "github", "project": "", "write": "approved", "types": TYPES, **tracker_fields}
    path = folder / "profile.json"
    path.write_text(json.dumps({"tracker": settings}), encoding="utf-8")
    return path


def calls_of(fakes: Fakes, tool: str = "gh") -> list[list[str]]:
    return [c["argv"] for c in fakes.calls() if c["tool"] == tool]


def test_plan_prints_the_calls_parents_first_and_writes_nothing(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    plan = write_plan(tmp_path, github_plan())
    code, result = fakes.run("plan", plan, "--repo", repo, "--profile-json", write_profile(tmp_path))
    assert code == 0, result
    assert [s["key"] for s in result["steps"]] == ["writer", "plan-calls", "write-ids"]
    assert [s["action"] for s in result["steps"]] == ["create", "create", "create"]
    writer, plan_calls, _ = result["steps"]
    assert writer["calls"] == [
        {
            "argv": ["gh", "api", "--method", "POST", "repos/{owner}/{repo}/issues", "--input", "-"],
            "stdin": {"title": FEATURE, "body": f"The plan of this feature is {ITEM_FILE}.\n\n"
                      f'Level: feature, by the rule "{FEATURE_RULE}".\n', "labels": ["feature"]},
        }
    ]  # fmt: skip
    link = plan_calls["calls"][1]
    assert link["argv"][4] == "repos/{owner}/{repo}/issues/<number of writer>/sub_issues"
    assert link["stdin"] == {"sub_issue_id": "<id of plan-calls>"}
    assert result["labels"][0]["argv"] == ["gh", "api", "repos/{owner}/{repo}/labels", "--paginate", "--jq", ".[].name"]
    assert [c["stdin"]["name"] for c in result["labels"][1:]] == ["feature", "task"]
    assert result["apply"].startswith("allowed")
    assert fakes.calls() == []
    assert not (tmp_path / "work-items.state.json").exists()
    assert (repo / ITEM_FILE).read_text(encoding="utf-8") == ITEM_TEXT


def test_apply_on_github_creates_labels_issues_and_sub_issues(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    fakes.answer(gh_answers())
    plan = write_plan(tmp_path, github_plan())
    code, result = fakes.run(
        "apply", plan, "--repo", repo, "--profile-json", write_profile(tmp_path), "--approved-by", "Ana"
    )
    assert code == 0, result
    calls = fakes.calls()
    assert [c["argv"][1:4] if c["argv"][1] == "--method" else c["argv"][1:2] for c in calls] == [
        ["repos/{owner}/{repo}/labels"],
        ["--method", "POST", "repos/{owner}/{repo}/labels"],
        ["--method", "POST", "repos/{owner}/{repo}/issues"],
        ["--method", "POST", "repos/{owner}/{repo}/issues"],
        ["--method", "POST", "repos/{owner}/{repo}/issues/1/sub_issues"],
        ["--method", "POST", "repos/{owner}/{repo}/issues"],
        ["--method", "POST", "repos/{owner}/{repo}/issues/1/sub_issues"],
    ]
    assert calls[1]["stdin"] == {"name": "task"}  # bug and feature exist already
    assert calls[2]["stdin"]["labels"] == ["feature"] and calls[3]["stdin"]["labels"] == ["task"]
    assert calls[3]["stdin"]["title"] == "Plan the calls without writing"
    assert calls[3]["stdin"]["body"].startswith("## Problem\n")  # the H1 is the title, not the body
    assert "Level: task, by the rule" not in calls[3]["stdin"]["body"]  # the body quotes its rule already
    assert calls[4]["stdin"] == {"sub_issue_id": 9002} and calls[6]["stdin"] == {"sub_issue_id": 9003}
    assert {Path(c["cwd"]).resolve() for c in calls} == {repo.resolve()}  # gh fills in {owner}/{repo} from here
    state = json.loads((tmp_path / "work-items.state.json").read_text(encoding="utf-8"))
    assert state["tracker"] == "github" and state["approvals"][0]["by"] == "Ana"
    assert {k: (v["id"], v["api_id"], v["linked"]) for k, v in state["items"].items()} == {
        "writer": (1, 9001, True),
        "plan-calls": (2, 9002, True),
        "write-ids": (3, 9003, True),
    }
    assert result["status"] == "done" and result["left"] == {}


def test_the_ids_are_written_back_to_the_item_file(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    fakes.answer(gh_answers())
    plan = write_plan(tmp_path, github_plan())
    code, result = fakes.run(
        "apply", plan, "--repo", repo, "--profile-json", write_profile(tmp_path), "--approved-by", "Ana"
    )
    assert code == 0, result
    text = (repo / ITEM_FILE).read_text(encoding="utf-8")
    url = "https://github.com/example-user/tool/issues"
    assert f'by the rule "{FEATURE_RULE}". Tracker: [#1]({url}/1).\n' in text
    assert f"| Plan the calls without writing | task | [#2]({url}/2) | planned |" in text  # the row it had
    assert f"| Write the ids back | task | [#3]({url}/3) | planned |" in text  # a row it lacked
    assert "{{" not in text.split("## Plan")[1].split("## Decisions")[0]  # the template's placeholder row is gone
    assert text.endswith("## Decisions\n\n- None yet.\n")
    assert result["item_file"] == {"file": ITEM_FILE, "changed": True, "written": ["writer", "plan-calls", "write-ids"]}


def test_links_later_writes_the_items_and_links_fills_the_file_on_the_run_branch(
    tmp_path: Path, fakes: Fakes, repo: Path
) -> None:
    """ADR 0013: the item file reaches the repository through write-docs on the run's branch, after the level yes.
    apply --links-later runs before it, with no item file in --repo; links fills the file afterwards and calls nothing."""
    text = (repo / ITEM_FILE).read_text(encoding="utf-8")
    (repo / ITEM_FILE).unlink()
    fakes.answer(gh_answers())
    plan = write_plan(tmp_path, github_plan())
    profile = write_profile(tmp_path)
    code, result = fakes.run("apply", plan, "--repo", repo, "--profile-json", profile, "--approved-by", "Ana")
    assert code == 1 and "is not a file in the repository" in result["problems"][0]  # without the flag: refused
    code, result = fakes.run(
        "apply", plan, "--repo", repo, "--profile-json", profile, "--approved-by", "Ana", "--links-later"
    )
    assert code == 0, result
    assert result["item_file"] == {"file": ITEM_FILE, "changed": False, "written": [], "later": True}
    assert not (repo / ITEM_FILE).exists()
    fakes.forget()
    code, result = fakes.run("links", plan, "--repo", repo)
    assert code == 1 and "is not a file in the repository" in result["problems"][0]
    worktree = tmp_path / "worktree"
    (worktree / "docs" / "product" / "features").mkdir(parents=True)
    (worktree / ITEM_FILE).write_text(text, encoding="utf-8")  # write-docs wrote the approved file
    code, result = fakes.run("links", plan, "--repo", worktree)
    assert code == 0, result
    assert result["item_file"]["changed"] and result["item_file"]["written"] == ["writer", "plan-calls", "write-ids"]
    filled = (worktree / ITEM_FILE).read_text(encoding="utf-8")
    assert "Tracker: [#1](https://github.com/example-user/tool/issues/1)." in filled
    assert fakes.calls() == [], "links reads the state file and calls nothing"


def test_links_with_nothing_recorded_changes_nothing(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    plan = write_plan(tmp_path, github_plan())
    code, result = fakes.run("links", plan, "--repo", repo)
    assert code == 0 and result["item_file"]["changed"] is False and "nothing is recorded" in result["note"]
    assert (repo / ITEM_FILE).read_text(encoding="utf-8") == ITEM_TEXT


def test_apply_on_azure_devops_uses_the_type_mapping(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    created = [{"stdout": json.dumps(work_item(n))} for n in (101, 102, 103)]
    fakes.answer(
        [
            {"tool": "az", "match": ["relation", "add"], "answers": [{"stdout": "{}"}]},
            {"tool": "az", "match": ["work-item", "create"], "answers": created},
        ]
    )
    epic = {
        "key": "process",
        "level": "epic",
        "title": "Processes write their own work items",
        "labels": ["arhitektura"],
    }
    epic |= {
        "body": "## Problem\n\n- items typed by hand\n- **no** ids in the files\n",
        "level_rule": "several features",
    }
    items = [task("plan-calls", "Plan the calls without writing"), epic, feature(parent="process")]
    plan = {"item_file": ITEM_FILE, "item_key": "process", "items": items}
    profile = write_profile(tmp_path, kind="azure-devops", project="Example Project", types=AZURE_TYPES)
    org = "https://dev.azure.com/example-org"
    code, result = fakes.run(
        "apply",
        write_plan(tmp_path, plan),
        "--repo",
        repo,
        "--profile-json",
        profile,
        "--approved-by",
        "Ana",
        "--org",
        org,
    )
    assert code == 0, result
    calls = calls_of(fakes, "az")
    assert len(calls) == 5 and calls_of(fakes, "gh") == []
    create_epic, create_feature, link_feature, create_task, link_task = calls
    assert create_epic[:4] == ["boards", "work-item", "create", "--title"]
    assert create_epic[create_epic.index("--type") + 1] == "Epic"
    assert create_epic[create_epic.index("--project") + 1] == "Example Project"
    assert create_epic[create_epic.index("--fields") + 1] == "System.Tags=arhitektura"
    assert create_epic[-2:] == ["--org", org]
    description = create_epic[create_epic.index("--description") + 1]
    assert "<h2>Problem</h2>" in description and "<li><strong>no</strong> ids in the files</li>" in description
    assert create_feature[create_feature.index("--type") + 1] == "Feature" and "--fields" not in create_feature
    assert link_feature == ["boards", "work-item", "relation", "add", "--id", "102", "--relation-type", "parent",
                            "--target-id", "101", "--output", "json", "--org", org]  # fmt: skip
    assert create_task[create_task.index("--type") + 1] == "User Story"
    task_html = create_task[create_task.index("--description") + 1]
    assert task_html.startswith("<h2>Problem</h2>") and "Plan the calls without writing</h1>" not in task_html
    assert link_task[link_task.index("--id") + 1] == "103" and link_task[link_task.index("--target-id") + 1] == "102"
    text = (repo / ITEM_FILE).read_text(encoding="utf-8")
    edit = "https://dev.azure.com/example-org/example-project/_workitems/edit"
    assert f"Tracker: [Epic 101]({edit}/101)." in text
    assert f"| {FEATURE} | feature | [Feature 102]({edit}/102) | planned |" in text  # the epic's child
    assert "103" not in text  # the task belongs to the feature's own file; its id stays in the state file
    state = json.loads((tmp_path / "work-items.state.json").read_text(encoding="utf-8"))
    assert state["items"]["plan-calls"]["id"] == 103 and state["project"] == "Example Project"


def test_a_rerun_skips_the_items_that_have_an_id(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    fakes.answer(gh_answers())
    plan = write_plan(tmp_path, github_plan())
    args = ("apply", plan, "--repo", repo, "--profile-json", write_profile(tmp_path), "--approved-by", "Ana")
    assert fakes.run(*args)[0] == 0
    fakes.forget()
    code, result = fakes.run(*args)
    assert code == 0, result
    assert fakes.calls() == []  # nothing left to create, so not even the labels are listed
    assert [a["action"] for a in result["actions"]] == ["skip", "skip", "skip"]
    state = json.loads((tmp_path / "work-items.state.json").read_text(encoding="utf-8"))
    assert [a["by"] for a in state["approvals"]] == ["Ana", "Ana"]


def test_a_broken_run_continues_where_it_stopped(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    failing = [{"stdout": json.dumps(issue(1))}, {"stderr": "gh: Bad Gateway (HTTP 502)", "exit": 1}]
    fakes.answer(gh_answers(failing))
    plan = write_plan(tmp_path, github_plan())
    args = ("apply", plan, "--repo", repo, "--profile-json", write_profile(tmp_path), "--approved-by", "Ana")
    code, result = fakes.run(*args)
    assert code == 5 and result["status"] == "failed"
    assert "HTTP 502" in result["failed"]["message"]
    assert result["left"] == {"plan-calls": ["create", "link"], "write-ids": ["create", "link"]}
    assert "Tracker: [#1](" in (repo / ITEM_FILE).read_text(encoding="utf-8")  # what was written is linked already
    fakes.forget()
    fakes.answer(gh_answers([{"stdout": json.dumps(issue(n))} for n in (2, 3)]))
    code, result = fakes.run(*args)
    assert code == 0, result
    titles = [c["stdin"]["title"] for c in fakes.calls() if c["argv"][3] == "repos/{owner}/{repo}/issues"]
    assert titles == ["Plan the calls without writing", "Write the ids back"]  # the feature is not made twice
    assert [a["action"] for a in result["actions"] if a["action"] != "label"] == [
        "skip",
        "create",
        "link",
        "create",
        "link",
    ]


def test_a_locked_profile_refuses_the_write(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    fakes.answer(gh_answers())
    plan = write_plan(tmp_path, github_plan())
    code, result = fakes.run("apply", plan, "--repo", repo, "--approved-by", "Ana")  # the built-in default: locked
    assert code == 4 and result["status"] == "refused"
    assert "locked" in result["reason"] and result["tracker"]["from"]["from"] == "profile"
    code, result = fakes.run("apply", plan, "--repo", repo, "--profile-json", write_profile(tmp_path, write="locked"),
                             "--approved-by", "Ana")  # fmt: skip
    assert code == 4
    assert fakes.calls() == [] and not (tmp_path / "work-items.state.json").exists()
    code, result = fakes.run("plan", plan, "--repo", repo)
    assert code == 0 and result["apply"].startswith("refused: tracker.write is locked")
    code, result = fakes.run("apply", plan, "--repo", repo, "--profile-json", write_profile(tmp_path))
    assert code == 2 and "--approved-by" in result["stderr"]  # no approval named, no write


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        (task_body("Plan the calls without writing").replace("## Acceptance criteria", "## Done when"),
         "missing heading: ## Acceptance criteria"),
        (task_body("Plan the calls without writing").replace("`shared/tracker.py`", "{{File, module or contract}}"),
         "placeholder left: {{File, module or contract}}"),
        (task_body("Print the calls"), "the H1 'Print the calls' is not the title 'Plan the calls without writing'"),
        (task_body("Plan the calls without writing").split("\n", 2)[2], "no title"),
    ],
)  # fmt: skip
def test_a_bad_task_body_is_refused(tmp_path: Path, fakes: Fakes, repo: Path, body: str, expected: str) -> None:
    fakes.answer(gh_answers())
    data = github_plan()
    data["items"][0]["body"] = body
    plan = write_plan(tmp_path, data)
    profile = write_profile(tmp_path)
    code, result = fakes.run("plan", plan, "--repo", repo, "--profile-json", profile)
    assert code == 1 and result["status"] == "invalid"
    assert any(p.startswith("plan.items[plan-calls].body:") and expected in p for p in result["problems"]), result
    code, result = fakes.run("apply", plan, "--repo", repo, "--profile-json", profile, "--approved-by", "Ana")
    assert code == 1 and fakes.calls() == []


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda p: p["items"][1].update(level="architecture"), "plan.items[1].level: must be one of epic, feature"),
        (lambda p: p["items"][1].update(owner="someone"), "plan.items[1].owner: unknown field"),
        (lambda p: p["items"][0].update(parent="nobody"), "plan.items[0].parent: the plan has no item 'nobody'"),
        (lambda p: p["items"][1].update(parent="plan-calls"), "a feature is of a higher level, not the task"),
        (lambda p: p["items"][2].update(key="plan-calls"), "plan.items[2].key: 'plan-calls' appears twice"),
        (lambda p: p.update(item_key="missing"), "plan.item_key: the plan has no item 'missing'"),
        (lambda p: p.update(item_file="../elsewhere.md"), "is outside the repository"),
        (lambda p: p.update(item_file="docs/product/features/none.md"), "is not a file in the repository"),
        (lambda p: p["items"][1].pop("level_rule"), "plan.items[1].level_rule: missing"),
    ],
)  # fmt: skip
def test_a_plan_that_breaks_the_rules_is_refused(
    tmp_path: Path, fakes: Fakes, repo: Path, change: Any, expected: str
) -> None:
    data = github_plan()
    change(data)
    code, result = fakes.run(
        "plan", write_plan(tmp_path, data), "--repo", repo, "--profile-json", write_profile(tmp_path)
    )
    assert code == 1 and any(expected in p for p in result["problems"]), result


def test_an_item_with_an_id_is_neither_created_nor_linked(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    fakes.answer(gh_answers([{"stdout": json.dumps(issue(n))} for n in (8, 9)]))
    data = github_plan()
    data["items"][1]["id"] = 5  # the feature exists already as issue #5
    plan = write_plan(tmp_path, data)
    code, result = fakes.run(
        "apply", plan, "--repo", repo, "--profile-json", write_profile(tmp_path), "--approved-by", "Ana"
    )
    assert code == 0, result
    paths = [c["argv"][3] for c in fakes.calls() if c["argv"][1] == "--method"]
    assert paths.count("repos/{owner}/{repo}/issues") == 2
    assert paths.count("repos/{owner}/{repo}/issues/5/sub_issues") == 2
    assert "Tracker: #5." in (repo / ITEM_FILE).read_text(encoding="utf-8")


def test_status_says_what_exists_and_what_is_left(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    plan = write_plan(tmp_path, github_plan())
    code, result = fakes.run("status", plan)
    assert code == 0 and result["status"] == "not-started" and result["done"] == 0 and result["total"] == 3
    assert [i["left"] for i in result["items"]] == [["create"], ["create", "link"], ["create", "link"]]
    fakes.answer(gh_answers([{"stdout": json.dumps(issue(1))}, {"exit": 1, "stderr": "gh: timeout"}]))
    fakes.run("apply", plan, "--repo", repo, "--profile-json", write_profile(tmp_path), "--approved-by", "Ana")
    code, result = fakes.run("status", plan)
    assert code == 0 and result["status"] == "partial" and result["done"] == 1
    assert result["items"][0] | {"left": []} == {
        "key": "writer", "level": "feature", "title": FEATURE, "id": 1,
        "url": "https://github.com/example-user/tool/issues/1", "left": [],
    }  # fmt: skip
    assert result["approvals"][0]["by"] == "Ana"


def test_a_state_file_of_another_tracker_is_refused(tmp_path: Path, fakes: Fakes, repo: Path) -> None:
    plan = write_plan(tmp_path, github_plan())
    (tmp_path / "work-items.state.json").write_text(
        json.dumps({"tracker": "github", "project": "", "items": {"writer": {"id": 1, "linked": True}}}),
        encoding="utf-8",
    )
    profile = write_profile(tmp_path, kind="azure-devops", project="Example Project", types=AZURE_TYPES)
    code, result = fakes.run("apply", plan, "--repo", repo, "--profile-json", profile, "--approved-by", "Ana")
    assert code == 3 and "ids of one tracker mean nothing in another" in result["message"]
    assert fakes.calls() == []


@pytest.mark.parametrize(
    ("tracker_fields", "expected"),
    [
        ({"kind": "none"}, "names no tracker"),
        ({"kind": "azure-devops", "project": "", "types": AZURE_TYPES}, "tracker.project is empty"),
        ({"kind": "azure-devops", "project": "Example Project", "types": None}, "Azure DevOps needs tracker.types"),
    ],
)
def test_a_profile_without_a_usable_tracker_stops(
    tmp_path: Path, fakes: Fakes, repo: Path, tracker_fields: dict[str, Any], expected: str
) -> None:
    profile = write_profile(tmp_path, **tracker_fields)
    if tracker_fields.get("types", "") is None:
        data = json.loads(profile.read_text(encoding="utf-8"))
        del data["tracker"]["types"]
        profile.write_text(json.dumps(data), encoding="utf-8")
    code, result = fakes.run("plan", write_plan(tmp_path, github_plan()), "--repo", repo, "--profile-json", profile)
    assert code == 3 and expected in result["message"]


def test_the_plan_schema_is_valid_and_agrees_with_jsonschema() -> None:
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    jsonschema.validate(github_plan(), SCHEMA)
    bad = github_plan()
    bad["items"][0]["level"] = "architecture"
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bad, SCHEMA)


def test_markdown_becomes_the_html_azure_devops_keeps() -> None:
    text = "## What\n\nOne line\nand the next.\n\n- a `code` item\n- [a link](https://example.com/a)\n\n1. first\n\n"
    text += "| A | B |\n|---|---|\n| 1 | <2> |\n\n```\nx < y\n```\n"
    assert tracker.to_html(text) == (
        "<h2>What</h2>\n<p>One line<br>and the next.</p>\n"
        '<ul><li>a <code>code</code> item</li><li><a href="https://example.com/a">a link</a></li></ul>\n'
        "<ol><li>first</li></ol>\n<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>&lt;2&gt;</td></tr></table>\n"
        "<pre><code>x &lt; y</code></pre>"
    )


def test_every_call_is_a_list_with_a_timeout_and_never_a_shell() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert "shell=True" not in source
    runs = re.findall(r"subprocess\.run\((.*?)\n\s*\)", source, re.S)
    assert runs and all("timeout=" in r and "list(call.argv)" in r for r in runs)


def test_the_sync_ships_what_the_tracker_imports() -> None:
    sync = load(ROOT / "tools" / "sync_shared.py")
    files = sync.SHARED["scripts/tracker.py"]
    imported = set(re.findall(r'(?:needed|sibling)\("(\w+)"\)', SCRIPT.read_text(encoding="utf-8")))
    assert imported == {"record_check", "doc_check", "profile"}
    assert all(f"shared/{name}.py" in files for name in imported)
    assert files["shared/work-items-schema.json"] == "references/work-items-schema.json"
    assert "shared/templates/task-ticket.md" in files and "shared/profile-default.toml" in files
    assert [marker for marker in sync.SHARED if marker.endswith("tracker.py")] == ["scripts/tracker.py"]
