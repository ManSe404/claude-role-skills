"""The worktree helper: one git worktree per run, on run/<run-id>, outside the repositories (ADRs 0013, 0019)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from conftest import ROOT, load

SCRIPT = ROOT / "shared" / "worktree.py"
RUN = "2026-11-29-1200-bug-fix"
OTHER = "2026-11-29-1300-implement"
IDENTITY = ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]


@dataclass
class Box:
    """A repository in a projects folder, a worktree root beside it and an environment that reads nothing of the
    machine's: its own home, no user git config, no process configuration."""

    tmp: Path
    repo: Path
    root: Path
    env: dict[str, str]

    def run(self, *args: str | Path, script: Path = SCRIPT, root: Path | None = None) -> tuple[int, dict[str, Any]]:
        env = self.env | {"CLAUDE_WORKTREES_DIR": str(root or self.root)}
        proc = subprocess.run(
            [sys.executable, str(script), *map(str, args)],
            capture_output=True,
            text=True,
            check=False,
            env=env,
            timeout=120,
        )
        return proc.returncode, (json.loads(proc.stdout) if proc.stdout.strip() else {"stderr": proc.stderr})

    def git(self, cwd: Path, *args: str) -> str:
        done = subprocess.run(["git", *IDENTITY, *args], cwd=cwd, env=self.env, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def commit(self, cwd: Path, name: str, text: str = "x\n") -> str:
        (cwd / name).write_text(text, encoding="utf-8")
        self.git(cwd, "add", "-A")
        self.git(cwd, "commit", "-q", "--no-verify", "-m", f"add {name}")
        return self.git(cwd, "rev-parse", "HEAD")

    def worktree(self, run_id: str = RUN) -> Path:
        return self.root / self.repo.name / run_id

    def branch_exists(self, run_id: str = RUN) -> bool:
        return bool(self.git(self.repo, "branch", "--list", f"run/{run_id}"))


def make_box(tmp: Path) -> Box:
    home = tmp / "home"
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "CLAUDE_"))}
    env |= {
        "HOME": str(home),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "CLAUDE_PROCESS_DIR": str(home / "no-config"),
        "CLAUDE_PAGES_DIR": str(tmp / "pages"),
    }
    repo = tmp / "projects" / "acme-orders"
    repo.mkdir(parents=True)
    box = Box(tmp=tmp, repo=repo, root=tmp / "worktrees", env=env)
    box.git(repo, "init", "-q", "-b", "main")
    box.commit(repo, "README.md", "# acme-orders\n")
    return box


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return make_box(tmp_path)


def test_create_then_status_then_remove(box: Box) -> None:
    run_folder = box.tmp / "pages" / "acme-orders" / "runs" / RUN
    run_folder.mkdir(parents=True)
    (run_folder / "run.json").write_text("{}", encoding="utf-8")
    head = box.git(box.repo, "rev-parse", "HEAD")

    code, created = box.run("create", box.repo, RUN)
    assert code == 0, created
    assert created["status"] == "created"
    assert Path(created["path"]) == box.worktree().resolve()
    assert (created["branch"], created["base"], created["base_from"], created["commit"]) == (
        f"run/{RUN}",
        "main",
        "profile",
        head,
    )
    assert (box.worktree() / "README.md").is_file()
    assert box.git(box.worktree(), "branch", "--show-current") == f"run/{RUN}"
    assert box.git(box.repo, "branch", "--show-current") == "main", "the person's working copy stays on its branch"

    code, state = box.run("status", box.repo, RUN)
    assert code == 0
    assert state["exists"] and state["branch_exists"] and state["merged"]
    assert (state["ahead"], state["behind"], state["dirty"], state["base_from"]) == (0, 0, [], "recorded")

    code, removed = box.run("remove", box.repo, RUN)
    assert code == 0, removed
    assert removed["worktree_removed"] and removed["branch_deleted"]
    assert not box.worktree().exists()
    assert not box.worktree().parent.exists(), "the repository's folder under the root goes when it is left empty"
    assert not box.branch_exists()
    assert (run_folder / "run.json").is_file(), "the run folder and its records stay"

    code, state = box.run("status", box.repo, RUN)
    assert code == 0
    assert (state["exists"], state["branch_exists"], state["ahead"]) == (False, False, None)


def test_status_counts_commits_and_lists_uncommitted_files(box: Box) -> None:
    box.run("create", box.repo, RUN)
    box.commit(box.worktree(), "fix.py")
    box.commit(box.repo, "other.py")
    (box.worktree() / "README.md").write_text("changed\n", encoding="utf-8")
    (box.worktree() / "notes.txt").write_text("new\n", encoding="utf-8")

    code, state = box.run("status", box.repo, RUN)
    assert code == 0
    assert (state["ahead"], state["behind"], state["merged"]) == (1, 1, False)
    assert sorted(state["dirty"]) == ["README.md", "notes.txt"]


def test_create_refuses_an_existing_worktree_folder_or_branch(box: Box) -> None:
    assert box.run("create", box.repo, RUN)[0] == 0
    code, again = box.run("create", box.repo, RUN)
    assert (code, again["status"]) == (1, "exists")

    box.git(box.repo, "branch", f"run/{OTHER}")
    code, branch = box.run("create", box.repo, OTHER)
    assert (code, branch["status"]) == (1, "exists")
    assert f"run/{OTHER}" in branch["message"]
    assert not box.worktree(OTHER).exists()

    third = "2026-11-29-1400-write-tests"
    box.worktree(third).mkdir(parents=True)
    code, folder = box.run("create", box.repo, third)
    assert (code, folder["status"]) == (1, "exists")
    assert not box.branch_exists(third)


def test_remove_refuses_a_worktree_with_uncommitted_changes(box: Box) -> None:
    box.run("create", box.repo, RUN)
    (box.worktree() / "README.md").write_text("changed\n", encoding="utf-8")
    (box.worktree() / "draft.py").write_text("print(1)\n", encoding="utf-8")

    code, refused = box.run("remove", box.repo, RUN)
    assert (code, refused["status"]) == (1, "dirty")
    assert sorted(refused["dirty"]) == ["README.md", "draft.py"]
    assert (box.worktree() / "draft.py").is_file()
    assert box.branch_exists()


def test_force_removes_a_worktree_with_uncommitted_changes(box: Box) -> None:
    box.run("create", box.repo, RUN)
    (box.worktree() / "draft.py").write_text("print(1)\n", encoding="utf-8")

    code, removed = box.run("remove", box.repo, RUN, "--force")
    assert code == 0, removed
    assert removed["worktree_removed"]
    assert not box.worktree().exists()


def test_the_branch_is_kept_unless_it_is_merged(box: Box) -> None:
    box.run("create", box.repo, RUN)
    box.commit(box.worktree(), "fix.py")

    code, removed = box.run("remove", box.repo, RUN)
    assert code == 0, removed
    assert removed["worktree_removed"] and not removed["branch_deleted"]
    assert "not merged into main" in removed["branch_kept_because"]
    assert box.branch_exists()
    assert box.run("list", box.repo)[1]["branches"] == [f"run/{RUN}"]

    box.git(box.repo, "merge", "-q", "--ff-only", f"run/{RUN}")
    code, removed = box.run("remove", box.repo, RUN)
    assert code == 0, removed
    assert not removed["worktree_removed"] and removed["branch_deleted"]
    assert not box.branch_exists()


def test_delete_branch_and_keep_branch_override_the_merge_check(box: Box) -> None:
    box.run("create", box.repo, RUN)
    box.commit(box.worktree(), "fix.py")
    code, removed = box.run("remove", box.repo, RUN, "--delete-branch")
    assert code == 0 and removed["branch_deleted"]
    assert not box.branch_exists()

    box.run("create", box.repo, OTHER)
    code, removed = box.run("remove", box.repo, OTHER, "--keep-branch")
    assert code == 0 and not removed["branch_deleted"]
    assert removed["branch_kept_because"] == "--keep-branch"
    assert box.branch_exists(OTHER)


def test_the_default_base_is_the_profile_target(box: Box) -> None:
    box.git(box.repo, "checkout", "-q", "-b", "development")
    development = box.commit(box.repo, "dev.py")
    box.git(box.repo, "checkout", "-q", "main")
    (box.repo / ".claude").mkdir()
    (box.repo / ".claude" / "process.toml").write_text('[git]\ntarget = "development"\n', encoding="utf-8")

    code, created = box.run("create", box.repo, RUN)
    assert code == 0, created
    assert (created["base"], created["base_from"], created["commit"]) == ("development", "profile", development)
    assert box.run("status", box.repo, RUN)[1]["base"] == "development"

    code, chosen = box.run("create", box.repo, OTHER, "--base", "main")
    assert code == 0, chosen
    assert (chosen["base"], chosen["base_from"]) == ("main", "option")


def test_the_default_base_is_main_without_the_profile_beside_the_script(box: Box) -> None:
    alone = box.tmp / "skill" / "scripts"
    alone.mkdir(parents=True)
    shutil.copy(SCRIPT, alone / "worktree.py")
    (box.repo / ".claude").mkdir()
    (box.repo / ".claude" / "process.toml").write_text('[git]\ntarget = "development"\n', encoding="utf-8")

    code, created = box.run("create", box.repo, RUN, script=alone / "worktree.py")
    assert code == 0, created
    assert (created["base"], created["base_from"]) == ("main", "fallback")


def test_a_base_only_on_origin_is_taken_from_there(box: Box) -> None:
    head = box.git(box.repo, "rev-parse", "HEAD")
    box.git(box.repo, "update-ref", "refs/remotes/origin/development", head)
    code, created = box.run("create", box.repo, RUN, "--base", "development")
    assert code == 0, created
    assert created["base"] == "origin/development"
    tracking = subprocess.run(
        ["git", "config", "--get", f"branch.run/{RUN}.remote"], cwd=box.repo, env=box.env, capture_output=True
    )
    assert tracking.returncode == 1, "the run branch tracks nothing, so a push cannot land on the base"

    code, missing = box.run("create", box.repo, OTHER, "--base", "release")
    assert (code, missing["status"]) == (1, "refused")
    assert not box.branch_exists(OTHER)


def test_a_local_base_behind_origin_is_taken_from_origin(box: Box) -> None:
    old = box.git(box.repo, "rev-parse", "HEAD")
    newer = box.commit(box.repo, "newer.py")  # what the remote holds, fetched but not pulled
    box.git(box.repo, "update-ref", "refs/remotes/origin/main", newer)
    box.git(box.repo, "reset", "-q", "--hard", old)
    code, created = box.run("create", box.repo, RUN)
    assert code == 0, created
    assert (created["base"], created["commit"]) == ("origin/main", newer)

    ahead = box.commit(box.repo, "local.py")  # a local commit not on origin: the person's branch wins
    code, created = box.run("create", box.repo, OTHER)
    assert code == 0, created
    assert (created["base"], created["commit"]) == ("main", ahead)


@pytest.mark.parametrize("where", ["inside the repository", "inside another working tree", "beside the repository"])
def test_a_root_inside_the_projects_is_refused(box: Box, where: str) -> None:
    other = box.tmp / "elsewhere" / "notes"
    other.mkdir(parents=True)
    box.git(other, "init", "-q", "-b", "main")
    root = {
        "inside the repository": box.repo / ".worktrees",
        "inside another working tree": other / "worktrees",
        "beside the repository": box.repo.parent / "worktrees",
    }[where]

    code, refused = box.run("create", box.repo, RUN, root=root)
    assert (code, refused["status"]) == (1, "refused"), refused
    assert "CLAUDE_WORKTREES_DIR" in refused["message"]
    assert not (root / box.repo.name / RUN).exists()
    assert not box.branch_exists()


def test_list_gives_the_run_worktrees(box: Box) -> None:
    box.run("create", box.repo, RUN)
    box.run("create", box.repo, OTHER)
    code, listed = box.run("list", box.repo)
    assert code == 0
    assert [w["run_id"] for w in listed["worktrees"]] == [RUN, OTHER]
    assert {w["branch"] for w in listed["worktrees"]} == {f"run/{RUN}", f"run/{OTHER}"}
    assert listed["branches"] == []


def test_remove_of_an_unknown_run_is_refused(box: Box) -> None:
    code, refused = box.run("remove", box.repo, RUN)
    assert (code, refused["status"]) == (1, "not-found")


@pytest.mark.parametrize("run_id", ["bug-fix", "2026-13-01-1200-x", "2026-11-29-1200-", "2026-11-29-1200-../x"])
def test_a_run_id_is_checked(box: Box, run_id: str) -> None:
    code, _ = box.run("create", box.repo, run_id)
    assert code == 2
    assert not box.root.exists()


def test_the_root_defaults_to_local_share(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    worktree = load(SCRIPT)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("CLAUDE_WORKTREES_DIR", raising=False)
    assert worktree.worktrees_root() == (tmp_path / ".local" / "share" / "claude-worktrees").resolve()
    monkeypatch.setenv("CLAUDE_WORKTREES_DIR", "~/runs")
    assert worktree.worktrees_root() == (tmp_path / "runs").resolve()


def test_a_git_call_that_hangs_is_refused(box: Box, monkeypatch: pytest.MonkeyPatch, capsys: Any) -> None:
    worktree = load(SCRIPT)

    def hang(*args: Any, **kwargs: Any) -> None:
        assert kwargs.get("timeout"), "every git call has a timeout"
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(worktree.subprocess, "run", hang)
    assert worktree.main(["list", str(box.repo)]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "error" and "longer than" in out["message"]


def test_the_sync_marker_names_only_this_script() -> None:
    sync = load(ROOT / "tools" / "sync_shared.py")
    assert sync.SHARED["scripts/worktree.py"] == {"shared/worktree.py": "scripts/worktree.py"}
    others = [f"scripts/{p.name}" for p in (ROOT / "shared").glob("*.py") if p.name != "worktree.py"]
    assert not [o for o in others if "scripts/worktree.py" in o]
