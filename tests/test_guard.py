"""The hook guard: what it asks about, refuses and lets through, in the skill's turn and after it."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, load

sys.path.insert(0, str(ROOT / "shared"))
guard = load(ROOT / "shared" / "guard.py")
SKILL = "ds-explore"


def jmbg(first_twelve: str) -> str:
    d = [int(c) for c in first_twelve]
    m = 11 - (sum((7 - i) * (d[i] + d[i + 6]) for i in range(6)) % 11)
    return first_twelve + str(0 if m > 9 else m)


@pytest.fixture(autouse=True)
def own_state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each test keeps the guard's per-session state in its own folder, not in the shared temp folder."""
    monkeypatch.setattr(guard, "STATE_DIR", tmp_path / "state")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A project folder outside the temp roots the guard allows, so writes into it count as changes."""
    root = Path.home() / ".cache" / "claude-role-skills-tests" / uuid.uuid4().hex
    root.mkdir(parents=True)
    (root / "people.csv").write_text("customer_id,full_name,email,plan\nC1,Ana Lipić,ana@example.com,basic\n")
    (root / "numbers.csv").write_text("day,orders\n2026-01-01,4\n")
    (root / "people.jsonl").write_text('{"id": 1, "email": "x@example.com"}\n')
    yield root
    for path in sorted(root.rglob("*"), reverse=True):
        path.unlink() if path.is_file() else path.rmdir()
    root.rmdir()


def env(**extra: str) -> dict[str, str]:
    return {"HOME": str(Path.home()), **extra}


def event(
    cwd: Path, tool: str, prompt: str = "turn-1", session: str | None = None, **tool_input: Any
) -> dict[str, Any]:
    return {
        "session_id": session or uuid.uuid4().hex,
        "prompt_id": prompt,
        "cwd": str(cwd),
        "tool_name": tool,
        "tool_input": tool_input,
    }


def pre(cwd: Path, tool: str, personal: bool = False, environ: dict[str, str] | None = None, **tool_input: Any) -> Any:
    return guard.pre(event(cwd, tool, **tool_input), SKILL, personal, environ or env())


def kind(result: Any) -> str | None:
    return None if result is None else result["hookSpecificOutput"]["permissionDecision"]


def bash(cwd: Path, command: str, personal: bool = False, environ: dict[str, str] | None = None) -> str | None:
    return kind(pre(cwd, "Bash", personal, environ, command=command))


# ---------------------------------------------------------------------------- the skill's turn


def test_the_guard_steps_aside_after_the_users_next_message(repo: Path) -> None:
    session = uuid.uuid4().hex
    first = event(repo, "Write", "turn-1", session, file_path=str(repo / "fix.py"), content="x")
    assert kind(guard.pre(first, SKILL, False, env())) == "ask"
    later = event(repo, "Write", "turn-2", session, file_path=str(repo / "fix.py"), content="x")
    assert guard.pre(later, SKILL, False, env()) is None


def test_invoking_the_skill_again_guards_that_turn(repo: Path) -> None:
    session = uuid.uuid4().hex
    guard.pre(event(repo, "Read", "turn-1", session, file_path="x"), SKILL, False, env())
    again = event(repo, "Skill", "turn-3", session, skill=f"data-scientist:{SKILL}")
    assert guard.pre(again, SKILL, False, env()) is None
    write = event(repo, "Write", "turn-3", session, file_path=str(repo / "a.py"), content="x")
    assert kind(guard.pre(write, SKILL, False, env())) == "ask"


def test_another_skill_being_invoked_does_not_move_this_ones_turn(repo: Path) -> None:
    session = uuid.uuid4().hex
    guard.pre(event(repo, "Read", "turn-1", session, file_path="x"), SKILL, False, env())
    guard.pre(event(repo, "Skill", "turn-2", session, skill="ds-dataset"), SKILL, False, env())
    write = event(repo, "Write", "turn-2", session, file_path=str(repo / "a.py"), content="x")
    assert guard.pre(write, SKILL, False, env()) is None


def test_old_state_is_dropped() -> None:
    old = guard.STATE_DIR / "old-session.json"
    old.parent.mkdir(parents=True)
    old.write_text("{}")
    os.utime(old, (1, 1))
    guard.save_state(guard.state_file("new-session"), {"x": "y"})
    assert not old.exists()
    assert guard.load_state(guard.state_file("new-session")) == {"x": "y"}


def test_without_a_prompt_id_it_guards(repo: Path) -> None:
    call = event(repo, "Write", file_path=str(repo / "a.py"), content="x")
    del call["prompt_id"]
    assert kind(guard.pre(call, SKILL, False, env())) == "ask"


# ---------------------------------------------------------------------------- writes


def test_a_write_into_the_project_asks(repo: Path) -> None:
    result = pre(repo, "Write", file_path=str(repo / "src" / "app.py"), content="x")
    assert kind(result) == "ask"
    assert "until the user says yes" in result["hookSpecificOutput"]["permissionDecisionReason"]
    assert kind(pre(repo, "Edit", file_path="src/app.py", old_string="a", new_string="b")) == "ask"


def test_the_page_and_temp_files_are_written_freely(repo: Path) -> None:
    pages = Path.home() / "claude-pages" / "acme" / "ds-explore-2026-11-10.json"
    assert pre(repo, "Write", file_path=str(pages), content="{}") is None
    assert pre(repo, "Write", file_path="/tmp/scratch/profile.json", content="{}") is None
    custom = env(CLAUDE_PAGES_DIR="pages")
    assert pre(repo, "Write", environ=custom, file_path=str(repo / "pages" / "x" / "notes.json"), content="{}") is None


def test_the_skills_own_page_file_may_go_where_the_user_asked(repo: Path) -> None:
    assert pre(repo, "Write", file_path=str(repo / "docs" / "ds-explore-2026-11-10.html"), content="x") is None
    assert kind(pre(repo, "Write", file_path=str(repo / "docs" / "ds-dataset-2026-11-10.html"), content="x")) == "ask"
    assert kind(pre(repo, "Write", file_path=str(repo / "ds-explore-notes.json"), content="x")) == "ask"


@pytest.mark.parametrize(
    "command",
    [
        "git commit -am 'fix'",
        "git push origin main",
        "git checkout -- src/app.py",
        "git stash",
        "git branch feature/x",
        "rm -rf build",
        "mv a.py b.py",
        "echo hi > notes.txt",
        "printf x >> src/app.py",
        "sed -i 's/a/b/' src/app.py",
        "perl -pi -e 's/a/b/' src/app.py",
        "pip install requests",
        "uv add pandas",
        "uv pip install pandas",
        "python3 -m pip install pandas",
        "npm install",
        "touch src/new.py",
        "mkdir docs/adr",
        "cat > notes.md <<'EOF'\nhello\nEOF",
        "python3 report.py | tee out.txt",
        "cd src && rm app.py",
    ],
)
def test_shell_changes_ask(repo: Path, command: str) -> None:
    assert bash(repo, command) == "ask", command


@pytest.mark.parametrize(
    "command",
    [
        "git log --oneline -20",
        "git status --short",
        "git diff HEAD~1 -- src",
        "git show 49bc16d:src/app.py",
        "git stash list",
        "git branch",
        "git branch -a",
        "git -C /tmp/fixture init -q",
        "python3 scripts/data_profile.py data/people.csv > /tmp/scratch/profile.json 2>/dev/null",
        "python3 scripts/explore_target.py --data a.csv --label y 2>&1 | head -50",
        'mkdir -p "${CLAUDE_PAGES_DIR:-$HOME/claude-pages}/acme"',
        'python3 render_page.py p.json -o "${CLAUDE_PAGES_DIR:-$HOME/claude-pages}/acme/ds-explore-2026-11-10.html"',
        "rm -f /tmp/scratch/old.json",
        'rm -f "$SCRATCH/old.json"',
        "cd /tmp/work && rm -rf out",
        "python3 - <<'EOF'\nimport json\nif 3 > 2: print('x')\nEOF",
        "sed -n '1,40p' src/app.py",
        "uv run pytest -q",
        "uv pip list",
        "ls -la src | wc -l",
        "python3 s.py >&2",
        "find . -name '*.py' |\n  xargs wc -l",
        "chmod +x /tmp/scratch/run.sh",
        "terraform fmt -check",
    ],
)
def test_reading_and_temp_work_pass(repo: Path, command: str) -> None:
    assert bash(repo, command, environ=env(SCRATCH="/tmp/scratch")) is None, command


def test_a_command_the_guard_cannot_parse_passes(repo: Path) -> None:
    assert bash(repo, "echo 'unbalanced") is None


# ---------------------------------------------------------------------------- online


@pytest.mark.parametrize(
    "command",
    [
        "curl -s https://prices.azure.com/api/retail/prices",
        "wget https://example.com/x",
        "python3 scripts/deps.py --online",
        "python3 scripts/cloud_prices.py --online=azure",
        "git fetch origin",
        "git -C repo pull",
        "az account show",
        "aws sts get-caller-identity",
        "gh pr diff 123",
        "gh pr view 7 --json files",
        "gh api repos/example/tool/pulls/7",
        "gh auth status",
        "cd src && gh issue list | head -5",
        "terraform plan",
        "npm audit",
        "pip-audit -r requirements.txt",
        "python3 -c 'import urllib.request; urllib.request.urlopen(\"https://x\")'",
        "python3 - <<'EOF'\nimport requests\nrequests.get('https://x')\nEOF",
    ],
)
def test_going_online_asks(repo: Path, command: str) -> None:
    assert bash(repo, command) == "ask", command


@pytest.mark.parametrize(
    "command",
    ["gh", "gh help pr", "gh version", "gh --version", "gh completion -s zsh", "gh pr diff --help", "gh api -h"],
)
def test_gh_that_only_prints_text_passes(repo: Path, command: str) -> None:
    """Every other gh subcommand talks to GitHub; help, version and completion print text and stay offline."""
    assert bash(repo, command) is None, command


def test_web_tools_ask(repo: Path) -> None:
    assert kind(pre(repo, "WebFetch", url="https://x", prompt="p")) == "ask"
    assert kind(pre(repo, "WebSearch", query="q")) == "ask"


# ---------------------------------------------------------------------------- personal data


def test_reading_a_file_with_personal_columns_is_refused(repo: Path) -> None:
    result = pre(repo, "Read", personal=True, file_path=str(repo / "people.csv"))
    assert kind(result) == "deny"
    assert "full_name, email" in result["hookSpecificOutput"]["permissionDecisionReason"]
    assert kind(pre(repo, "Read", personal=True, file_path=str(repo / "people.jsonl"))) == "deny"
    assert pre(repo, "Read", personal=True, file_path=str(repo / "numbers.csv")) is None
    assert pre(repo, "Read", personal=False, file_path=str(repo / "people.csv")) is None


@pytest.mark.parametrize(
    "command",
    [
        "head -5 people.csv",
        "cat people.csv",
        "tail -n 20 people.jsonl",
        "awk -F, '{print $2}' people.csv | sort | uniq -c",
        "grep ana people.csv",
        "cut -d, -f2,3 people.csv | head",
        "python3 -c \"import csv\nfor row in csv.reader(open('people.csv')): print(row)\"",
    ],
)
def test_printing_rows_with_personal_columns_is_refused(repo: Path, command: str) -> None:
    assert bash(repo, command, personal=True) == "deny", command


@pytest.mark.parametrize(
    "command",
    [
        "head -1 people.csv",
        "head -n 1 people.csv",
        "wc -l people.csv",
        "head -5 people.csv | wc -l",
        "grep -c ana people.csv",
        "cat people.csv | python3 scripts/measure.py",
        "head -50 numbers.csv",
        "head -5 people.csv > /tmp/scratch/sample.csv",
        "python3 scripts/data_profile.py people.csv",
    ],
)
def test_counting_and_headers_pass(repo: Path, command: str) -> None:
    assert bash(repo, command, personal=True) is None, command


def test_raw_reads_are_only_refused_for_data_skills(repo: Path) -> None:
    assert bash(repo, "head -5 people.csv", personal=False) is None


def test_a_page_with_a_personal_value_is_refused(repo: Path) -> None:
    page = str(Path.home() / "claude-pages" / "acme" / "ds-explore-2026-11-10.json")
    result = pre(repo, "Write", personal=True, file_path=page, content='{"text": "ask ana@example.com"}')
    assert kind(result) == "deny"
    assert "1 e-mail" in result["hookSpecificOutput"]["permissionDecisionReason"]
    assert pre(repo, "Write", personal=True, file_path=page, content='{"text": "3 e-mail columns"}') is None
    edit = pre(repo, "Edit", personal=True, file_path=page, old_string="a", new_string=f"id {jmbg('010199071000')}")
    assert kind(edit) == "deny"


# ---------------------------------------------------------------------------- redaction


def test_redaction_of_values() -> None:
    iban = "GB82 WEST 1234 5698 7654 32"
    number = jmbg("010199071000")
    text, found = guard.redact(f"a ana@example.com b {iban} c {number} d")
    assert text == "a [e-mail removed] b [IBAN removed] c [JMBG removed] d"
    assert found == {"e-mail": 1, "IBAN": 1, "JMBG": 1}


def test_what_is_not_redacted() -> None:
    text = "icon@2x.png 2026-11-10 1234567890123 GB00 WEST 1234 5698 7654 32 order 4500"
    assert guard.redact(text) == (text, {})


def test_output_is_cleaned_before_claude_sees_it(repo: Path) -> None:
    session = uuid.uuid4().hex
    guard.pre(event(repo, "Bash", "t1", session, command="ls"), SKILL, True, env())
    call = event(repo, "Bash", "t1", session, command="x")
    call["tool_response"] = {"stdout": "row: ana@example.com", "stderr": "", "interrupted": False}
    result = guard.post(call, SKILL)["hookSpecificOutput"]
    assert result["updatedToolOutput"] == {"stdout": "row: [e-mail removed]", "stderr": "", "interrupted": False}
    assert "1 e-mail" in result["additionalContext"]
    read = event(repo, "Read", "t1", session, file_path="notes.txt")
    read["tool_response"] = {"type": "text", "file": {"filePath": "notes.txt", "content": "ana@example.com\n"}}
    assert guard.post(read, SKILL)["hookSpecificOutput"]["updatedToolOutput"]["file"]["content"] == "[e-mail removed]\n"
    clean = event(repo, "Bash", "t1", session, command="x")
    clean["tool_response"] = {"stdout": "12 rows", "stderr": ""}
    assert guard.post(clean, SKILL) is None
    later = event(repo, "Bash", "t2", session, command="x")
    later["tool_response"] = {"stdout": "ana@example.com", "stderr": ""}
    assert guard.post(later, SKILL) is None


# ---------------------------------------------------------------------------- an executor

RUN_ID = "2026-11-30-1000-bugfix"


@pytest.fixture
def worktrees() -> Iterator[Path]:
    """A worktree root outside the temp folders, so only the executor's rule lets a change into it through."""
    base = Path.home() / ".cache" / "claude-role-skills-tests" / uuid.uuid4().hex
    (base / "worktrees" / "acme" / RUN_ID / "src").mkdir(parents=True)
    yield base / "worktrees"
    shutil.rmtree(base)


def ex(cwd: Path, tool: str, root: Path, **tool_input: Any) -> Any:
    return guard.pre(event(cwd, tool, **tool_input), "fix", False, env(CLAUDE_WORKTREES_DIR=str(root)), executor=True)


def ex_bash(cwd: Path, command: str, root: Path) -> str | None:
    return kind(ex(cwd, "Bash", root, command=command))


def test_an_executor_writes_in_the_runs_worktree_without_asking(repo: Path, worktrees: Path) -> None:
    tree = worktrees / "acme" / RUN_ID
    assert ex(repo, "Write", worktrees, file_path=str(tree / "src" / "app.py"), content="x") is None
    assert ex(tree, "Edit", worktrees, file_path="src/app.py", old_string="a", new_string="b") is None
    pages = Path.home() / "claude-pages" / "acme" / "runs" / RUN_ID / "records" / "02-fix.json"
    assert ex(repo, "Write", worktrees, file_path=str(pages), content="{}") is None, "its record goes to the run"
    assert ex(repo, "Write", worktrees, file_path="/tmp/scratch/body.md", content="x") is None
    # Without the executor flag the same write is a change that asks, as for every analysis skill.
    assert kind(pre(repo, "Write", file_path=str(tree / "src" / "app.py"), content="x")) == "ask"


def test_an_executor_is_refused_outside_its_worktree(repo: Path, worktrees: Path) -> None:
    result = ex(repo, "Write", worktrees, file_path=str(repo / "src" / "app.py"), content="x")
    assert kind(result) == "deny"
    reason = result["hookSpecificOutput"]["permissionDecisionReason"]
    assert (
        "only in the run's worktree, $CLAUDE_WORKTREES_DIR/<repo>/<run-id>/" in reason
        and "branch run/<run-id>" in reason
    )
    assert kind(ex(repo, "Edit", worktrees, file_path="src/app.py", old_string="a", new_string="b")) == "deny"
    # The root itself and a folder that is no run's worktree are not a run's worktree.
    loose = worktrees / "acme" / "notes" / "x.md"
    assert kind(ex(repo, "Write", worktrees, file_path=str(loose), content="x")) == "deny"
    assert kind(ex(repo, "Write", worktrees, file_path=str(worktrees / "x.md"), content="x")) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git add -A && git commit -m 'fix: accept a decimal comma'",
        "git commit --amend --no-edit",
        "git revert --no-edit HEAD",
        "git status && git diff --stat",
        "git branch --show-current",
        "uv sync --offline",
        "uv lock --offline",
        "rm src/old.py",
        "sed -i 's/a/b/' src/app.py",
        "echo x > src/new.py",
    ],
)
def test_an_executor_commits_in_its_worktree(worktrees: Path, command: str) -> None:
    assert ex_bash(worktrees / "acme" / RUN_ID, command, worktrees) is None, command


def test_an_executor_reaches_its_worktree_from_elsewhere_by_path(repo: Path, worktrees: Path) -> None:
    tree = worktrees / "acme" / RUN_ID
    assert ex_bash(repo, f"git -C {tree} commit -m 'fix: x'", worktrees) is None
    assert ex_bash(repo, f"cd {tree} && git add src/app.py && git commit -m 'fix: x'", worktrees) is None
    assert ex_bash(repo, f"cp /tmp/scratch/app.py {tree}/src/app.py", worktrees) is None


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m 'fix: x'",
        "git add .",
        "uv sync",
        "rm people.csv",
        "echo x > notes.md",
        "sed -i 's/a/b/' numbers.csv",
    ],
)
def test_an_executor_changes_nothing_in_the_persons_working_copy(repo: Path, worktrees: Path, command: str) -> None:
    result = ex(repo, "Bash", worktrees, command=command)
    assert kind(result) == "deny", command
    assert "outside it" in result["hookSpecificOutput"]["permissionDecisionReason"]
    assert ex_bash(worktrees / "acme" / RUN_ID, f"git -C {repo} add .", worktrees) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git push -u origin run/2026-11-30-1000-bugfix",
        "gh pr create --base main --head run/2026-11-30-1000-bugfix --fill",
        "gh pr merge 7 --squash",
        "git merge main",
        "git rebase main",
        "git pull",
        "git switch main",
        "git checkout -b other",
        "git branch other",
        "git tag v1.0.0",
        "git worktree add ../elsewhere",
    ],
)
def test_an_executor_never_publishes_or_leaves_its_branch(worktrees: Path, command: str) -> None:
    result = ex(worktrees / "acme" / RUN_ID, "Bash", worktrees, command=command)
    assert kind(result) == "deny", command
    assert "after the person's merge approval" in result["hookSpecificOutput"]["permissionDecisionReason"]


def test_an_executor_reads_freely_and_asks_before_going_online(worktrees: Path) -> None:
    tree = worktrees / "acme" / RUN_ID
    for command in ("git log --oneline -3", "git branch", "git tag -l", "gh --version", "cat src/app.py"):
        assert ex_bash(tree, command, worktrees) is None, command
    assert ex_bash(tree, "curl -s https://example.com", worktrees) == "ask"
    assert kind(ex(tree, "WebFetch", worktrees, url="https://example.com")) == "ask"


@pytest.mark.parametrize(
    "command",
    [
        "terraform plan -out=plan.tfplan",
        "terraform -chdir=infra/terraform apply -auto-approve",
        "tofu destroy",
        "terraform import azurerm_redis_cache.sessions /subscriptions/x",
        "terraform state list",
        "terraform output -json",
        "az deployment group create -g rg -f infra/bicep/main.bicep",
        "az bicep build --file infra/bicep/main.bicep",
        "aws cloudformation deploy --template-file infra/cloudformation/reports.yaml",
        "gcloud projects list",
        "kubectl get pods",
        "cat infra/terraform/terraform.tfstate",
        "grep password infra/terraform/prod.tfvars",
        "head ~/.aws/credentials",
        "cat $HOME/.azure/azureProfile.json",
        "terraform show terraform.tfstate.backup",
    ],
)
def test_an_executor_never_touches_a_cloud_account_or_its_credentials(worktrees: Path, command: str) -> None:
    """An executor changes code on its branch; plan, apply and the account are the person's (iac-change)."""
    result = ex(worktrees / "acme" / RUN_ID, "Bash", worktrees, command=command)
    assert kind(result) == "deny", command
    assert "never touches a cloud account" in result["hookSpecificOutput"]["permissionDecisionReason"]


def test_an_executor_validates_offline_and_reads_no_secret_file(repo: Path, worktrees: Path) -> None:
    tree = worktrees / "acme" / RUN_ID
    for command in (
        "terraform fmt -check -diff infra/terraform/data.tf",
        "terraform -chdir=infra/terraform validate -no-color",
        "bicep build infra/bicep/main.bicep --stdout --no-restore",
        "cfn-lint infra/cloudformation/reports.yaml",
        "cat infra/terraform/data.tf",
    ):
        assert ex_bash(tree, command, worktrees) is None, command
    assert ex_bash(tree, "terraform -chdir=infra/terraform init -backend=false", worktrees) == "ask", "the opt-in"
    state = tree / "infra" / "terraform" / "terraform.tfstate"
    assert kind(ex(tree, "Read", worktrees, file_path=str(state))) == "deny"
    assert kind(ex(tree, "Read", worktrees, file_path=str(Path.home() / ".aws" / "credentials"))) == "deny"
    assert ex(tree, "Read", worktrees, file_path=str(tree / "infra" / "terraform" / "data.tf")) is None
    # An analysis skill is not an executor: the same read asks nothing of the guard.
    assert pre(repo, "Read", file_path=str(state)) is None


@pytest.mark.parametrize(
    "command",
    [
        "uv lock",
        "timeout 600 uv lock --upgrade-package requests",
        "uv sync",
        "npm install --package-lock-only",
        "npm ci",
        "poetry lock",
        "pip install -r requirements.txt",
        "uv pip install -r requirements.txt",
        "cargo update -p serde",
        "go get example.com/x@v1.2.0",
    ],
)
def test_a_lock_tool_that_reaches_the_index_asks_even_in_the_worktree(worktrees: Path, command: str) -> None:
    """upgrade-deps: the network for the lock tool is opt-in, so the person's click lets it reach the index."""
    result = ex(worktrees / "acme" / RUN_ID, "Bash", worktrees, command=command)
    assert kind(result) == "ask", command
    assert "package index" in result["hookSpecificOutput"]["permissionDecisionReason"]


def test_a_lock_tool_outside_the_worktree_is_refused_before_it_asks(repo: Path, worktrees: Path) -> None:
    assert kind(ex(repo, "Bash", worktrees, command="uv lock")) == "deny"
    assert kind(ex(repo, "Bash", worktrees, command="npm install --package-lock-only")) == "deny"


def test_the_executor_takes_the_worktree_root_from_worktree_py(repo: Path) -> None:
    """Without CLAUDE_WORKTREES_DIR the root is worktree.py's default under HOME."""
    home = Path.home() / ".cache" / "claude-role-skills-tests" / uuid.uuid4().hex
    try:
        tree = home / ".local" / "share" / "claude-worktrees" / "acme" / RUN_ID
        tree.mkdir(parents=True)
        environ = {"HOME": str(home)}
        decide = guard.pre(
            event(repo, "Write", file_path=str(tree / "a.py"), content="x"), "fix", False, environ, executor=True
        )
        assert decide is None
        outside = guard.pre(
            event(repo, "Write", file_path=str(repo / "a.py"), content="x"), "fix", False, environ, executor=True
        )
        assert (
            "~/.local/share/claude-worktrees/<repo>/<run-id>/"
            in outside["hookSpecificOutput"]["permissionDecisionReason"]
        )
    finally:
        shutil.rmtree(home)


# ---------------------------------------------------------------------------- as Claude Code runs it


def run(args: list[str], payload: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "shared" / "guard.py"), *args],
        input=payload,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
        env={**os.environ, "TMPDIR": str(guard.STATE_DIR.parent)},
    )


def test_main_prints_a_decision(repo: Path) -> None:
    done = run(["pre", f"data-scientist:{SKILL}"], json.dumps(event(repo, "Bash", command="git push")))
    assert done.returncode == 0
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask"
    quiet = run(["pre", SKILL], json.dumps(event(repo, "Bash", command="git status")))
    assert (quiet.returncode, quiet.stdout) == (0, "")


def test_main_takes_the_executor_flag(repo: Path, worktrees: Path) -> None:
    payload = json.dumps(event(repo, "Write", file_path=str(repo / "a.py"), content="x"))
    done = subprocess.run(
        [sys.executable, str(ROOT / "shared" / "guard.py"), "pre", "software-engineering:fix", "executor"],
        input=payload,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
        env={**os.environ, "TMPDIR": str(guard.STATE_DIR.parent), "CLAUDE_WORKTREES_DIR": str(worktrees)},
    )
    assert done.returncode == 0
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_an_error_of_its_own_never_blocks() -> None:
    """Exit 2 would block the call; a broken guard must exit 1, which only shows the error."""
    broken = run(["pre", SKILL], "not json")
    assert broken.returncode == 1
    assert broken.stdout == ""
    assert run(["sideways"], "{}").returncode == 1


# ---------------------------------------------------------------------------- a step of a process


def step_event(cwd: Path, tool: str, agent: str | None, session: str = "s1", **tool_input: Any) -> dict[str, Any]:
    data = event(cwd, tool, "turn-1", session, **tool_input)
    if agent is not None:
        data.update(agent_id=agent, agent_type="general-purpose")
    return data


def step(data: dict[str, Any], environ: dict[str, str] | None = None) -> Any:
    skill = guard.step_skill(data, record=True)
    if skill is None:
        return None
    personal, executor = skill in guard.PERSONAL_SKILLS, skill in guard.EXECUTOR_SKILLS
    return guard.pre(data, skill, personal, environ or env(), executor, turn=False)


def test_a_steps_subagent_is_guarded_as_its_skill(repo: Path, worktrees: Path) -> None:
    """A process runs each step in a subagent, where a skill's own hook does not run: the workflows pack's hook
    learns the step's skill from its Skill call and guards the subagent's later calls in that skill's mode."""
    write = {"file_path": str(repo / "src" / "app.py"), "content": "x"}
    assert step(step_event(repo, "Write", "a1", **write)) is None, "before its Skill call a subagent is not a step"
    assert step(step_event(repo, "Skill", "a1", skill="software-engineering:code-audit")) is None
    assert kind(step(step_event(repo, "Write", "a1", **write))) == "ask", "an analysis changes nothing"
    assert kind(step(step_event(repo, "Bash", "a1", command="curl https://example.com"))) == "ask"
    assert step(step_event(repo, "Bash", "a1", command="git status")) is None

    root = env(CLAUDE_WORKTREES_DIR=str(worktrees))
    assert step(step_event(repo, "Skill", "a2", skill="software-engineering:fix"), root) is None
    tree = worktrees / "acme" / RUN_ID
    assert step(step_event(repo, "Write", "a2", file_path=str(tree / "src" / "app.py"), content="x"), root) is None
    assert kind(step(step_event(repo, "Write", "a2", **write), root)) == "deny", "an executor stays in its worktree"
    assert kind(step(step_event(tree, "Bash", "a2", command="git push origin HEAD"), root)) == "deny"

    assert step(step_event(repo, "Skill", "a3", skill="data-scientist:ds-explore")) is None
    assert kind(step(step_event(repo, "Read", "a3", file_path=str(repo / "people.csv")))) == "deny"
    read = step_event(repo, "Read", "a3", file_path=str(repo / "numbers.csv"))
    read["tool_response"] = {"type": "text", "file": {"filePath": "x", "content": "ana@example.com\n"}}
    skill = guard.step_skill(read, record=False)
    assert skill == "ds-explore" and guard.post(read, skill, turn=False) is not None, "its output is cleaned"


def test_the_step_guard_leaves_the_main_conversation_and_other_skills_alone(repo: Path) -> None:
    write = {"file_path": str(repo / "a.py"), "content": "x"}
    assert step(step_event(repo, "Skill", None, skill="software-engineering:code-audit")) is None
    assert step(step_event(repo, "Write", None, **write)) is None, "the skill's own hook guards the main conversation"
    assert step(step_event(repo, "Skill", "b1", skill="supabase:supabase")) is None
    assert step(step_event(repo, "Write", "b1", **write)) is None, "a skill of another plugin is not a step"
    assert step(step_event(repo, "Skill", "b2", skill="other-pack:code-audit")) is None
    assert step(step_event(repo, "Write", "b2", **write)) is None, "a name alone does not make a role skill"
    assert step(step_event(repo, "Skill", "b3", skill="code-audit")) is None
    assert kind(step(step_event(repo, "Write", "b3", **write))) == "ask", "a skill copied into a project has no pack"
    assert step(step_event(repo, "Write", "b4", session="s2", **write)) is None, "another agent is not that step"


def test_the_step_tables_match_the_skills_own_hooks() -> None:
    hook = re.compile(r'guard\.py" pre ([a-z0-9-]+)(?: (personal|executor))?')
    modes = {}
    for path in sorted(ROOT.glob("plugins/*/skills/*/SKILL.md")):
        found = hook.search(path.read_text(encoding="utf-8"))
        assert found and found.group(1) == path.parent.name, path
        modes[path.parent.name] = found.group(2) or ""
    assert set(modes) == guard.ROLE_SKILLS
    assert {s for s, m in modes.items() if m == "personal"} == guard.PERSONAL_SKILLS
    assert {s for s, m in modes.items() if m == "executor"} == guard.EXECUTOR_SKILLS
    assert {p.parent.name for p in ROOT.glob("plugins/*/.claude-plugin")} == guard.PACKS


def test_the_workflows_pack_runs_the_step_guard_and_skips_python_in_the_main_conversation(tmp_path: Path) -> None:
    hooks = json.loads((ROOT / "plugins" / "workflows" / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    pre_command = hooks["PreToolUse"][0]["hooks"][0]["command"]
    post_command = hooks["PostToolUse"][0]["hooks"][0]["command"]
    assert "guard.py" in pre_command and pre_command.endswith("step;; esac; true")
    assert post_command.endswith("step-post;; esac; true")
    assert "Skill" in hooks["PreToolUse"][0]["matcher"].split("|")
    assert (ROOT / "plugins" / "workflows" / "skills" / "run" / "scripts" / "guard.py").is_file()
    root = str(ROOT / "plugins" / "workflows")
    shell = {**os.environ, "CLAUDE_PLUGIN_ROOT": root, "TMPDIR": str(tmp_path)}
    main_thread = json.dumps({"tool_name": "Write", "tool_input": {"file_path": "/etc/x", "content": "x"}})
    done = subprocess.run(
        ["bash", "-c", pre_command],
        input=main_thread,
        capture_output=True,
        text=True,
        timeout=30,
        env=shell,
        check=False,
    )
    assert (done.returncode, done.stdout) == (0, "")
    for payload in (
        {
            "agent_id": "c1",
            "session_id": "s",
            "tool_name": "Skill",
            "tool_input": {"skill": "software-engineering:fix"},
        },
        {
            "agent_id": "c1",
            "session_id": "s",
            "cwd": str(tmp_path),
            "tool_name": "Bash",
            "tool_input": {"command": "git push"},
        },
    ):
        done = subprocess.run(
            ["bash", "-c", pre_command],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=30,
            env=shell,
            check=False,
        )
        assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    nowhere = {**shell, "CLAUDE_PLUGIN_ROOT": str(tmp_path / "nowhere")}
    done = subprocess.run(
        ["bash", "-c", pre_command], input=json.dumps(payload), capture_output=True, text=True, timeout=30, env=nowhere,
        check=False,
    )  # fmt: skip
    assert (done.returncode, done.stdout) == (0, ""), "without its guard the hook steps aside"


def test_main_takes_the_step_modes() -> None:
    assert run(["step"], "{}").returncode == 0
    assert run(["step-post"], "{}").returncode == 0
    assert run(["step", "extra"], "{}").returncode == 1
