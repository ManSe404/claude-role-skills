#!/usr/bin/env python3
"""Make, inspect and remove the git worktree of a run, on its own branch, outside the folder that holds repositories.

Usage: python3 worktree.py create REPO RUN_ID [--base BRANCH]
       python3 worktree.py status REPO RUN_ID [--base BRANCH]
       python3 worktree.py remove REPO RUN_ID [--force] [--keep-branch | --delete-branch] [--base BRANCH]
       python3 worktree.py list REPO

Single source: shared/worktree.py; never edit a copy under a skill (tools/sync_shared.py).

This is the first shared script that writes. It changes git state, but only the worktree it creates and that
worktree's branch: `create` adds the worktree and the branch run/<run-id> and records the base in the branch's
config (branch.run/<run-id>.runBase, which git drops together with the branch); `remove` removes that worktree, the
repository's folder under the root when that is left empty, and, when it is merged or asked for, that branch. It
never commits, pushes, fetches or prunes, never changes the person's working copy, and never touches the run folder
($CLAUDE_PAGES_DIR/<repo>/runs/<run-id>/): the records stay (ADRs 0013, 0019, 0023).

The worktree is $CLAUDE_WORKTREES_DIR/<repo>/<run-id>/, where <repo> is the folder name of the repository's main
working tree and the root defaults to ~/.local/share/claude-worktrees. A run id is <YYYY-MM-DD-HHMM>-<process>.

- create refuses when the folder or the branch exists, and refuses a target inside the repository, inside any other
  git working tree, or inside the folder that holds the repository (its parent, unless that is the home folder). The
  base defaults to the repository profile's git.target when profile.py sits beside this script, else main; a base
  that exists only as origin/<base>, or whose local branch is behind origin/<base> (an ancestor of it, so the person
  has fetched but not pulled), is taken from origin/<base>, which is only as fresh as the last fetch. Prints the
  path, branch, base and commit.
- status says whether the worktree and the branch exist, the commits ahead of and behind the base, whether the branch
  is merged into the base, and the files not committed in the worktree.
- remove refuses a worktree with uncommitted changes unless --force. It deletes the branch when the branch is merged
  into the base (an ancestor of it, so a squash-merged branch is kept), always with --delete-branch, never with
  --keep-branch.
- list gives the run worktrees of the repository and the run branches left without a worktree.

status and remove compare with the base recorded at create, unless --base names another.

Exit 0 with JSON on stdout; 1 when refused, with a status ("exists", "refused", "dirty", "not-found" or "error") and a
message; 2 on a usage error. Standard library only; every git call has a timeout.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT_VARIABLE = "CLAUDE_WORKTREES_DIR"
DEFAULT_ROOT = Path(".local") / "share" / "claude-worktrees"
BRANCH_PREFIX = "run/"
BASE_KEY = "runBase"
FALLBACK_BASE = "main"
PROFILE_SCRIPT = "profile.py"
RUN_ID = re.compile(r"^(\d{4}-\d{2}-\d{2}-\d{4})-([A-Za-z0-9][A-Za-z0-9_-]*)$")
GIT_TIMEOUT = 30
CHECKOUT_TIMEOUT = 300
EXIT_REFUSED = 1


class Refused(Exception):
    """The command did not do what was asked: a status word, a message, and what else the caller needs to know."""

    def __init__(self, status: str, message: str, **extra: Any) -> None:
        super().__init__(message)
        self.status, self.extra = status, extra

    def as_json(self) -> dict[str, Any]:
        return {"status": self.status, "message": str(self), **self.extra}


@dataclass(frozen=True)
class Tree:
    """One entry of `git worktree list --porcelain`."""

    path: Path
    head: str | None
    branch: str | None  # without refs/heads/; None when detached or bare
    bare: bool


@dataclass(frozen=True)
class Repo:
    main: Path  # the main working tree
    name: str  # the <repo> of the worktree path
    trees: list[Tree]  # the main working tree first


def git(cwd: Path, *args: str, timeout: int = GIT_TIMEOUT) -> subprocess.CompletedProcess[str]:
    """Run git in cwd; a missing git or a timeout is refused as an error."""
    try:
        return subprocess.run(
            ["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired as exc:
        raise Refused("error", f"git {args[0]} took longer than {timeout} s") from exc
    except OSError as exc:
        raise Refused("error", f"cannot run git: {exc.strerror or exc}") from exc


def git_line(cwd: Path, *args: str) -> str | None:
    """The stripped output of a git query, or None when it fails."""
    done = git(cwd, *args)
    out = done.stdout.strip()
    return out if done.returncode == 0 and out else None


def git_must(cwd: Path, *args: str, timeout: int = GIT_TIMEOUT) -> str:
    """The raw output of a git command that has to succeed."""
    done = git(cwd, *args, timeout=timeout)
    if done.returncode != 0:
        raise Refused("error", f"git {' '.join(args)}: {done.stderr.strip() or 'failed'}")
    return done.stdout


def run_id_type(value: str) -> str:
    """argparse type: a run id <YYYY-MM-DD-HHMM>-<process>, safe as a folder and a branch name."""
    match = RUN_ID.match(value)
    try:
        if match is None:
            raise ValueError
        datetime.strptime(match.group(1), "%Y-%m-%d-%H%M")
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{value!r} is not a run id <YYYY-MM-DD-HHMM>-<process> (letters, digits, - and _ in the process)"
        ) from None
    return value


def base_type(value: str) -> str:
    if not value or value.startswith("-"):
        raise argparse.ArgumentTypeError(f"{value!r} is not a branch name")
    return value


def worktrees_root() -> Path:
    """$CLAUDE_WORKTREES_DIR, else ~/.local/share/claude-worktrees; the one place that reads the variable."""
    value = os.environ.get(ROOT_VARIABLE)
    return (Path(value).expanduser() if value else Path.home() / DEFAULT_ROOT).resolve()


def inside(path: Path, folder: Path) -> bool:
    return path == folder or folder in path.parents


def parse_trees(text: str) -> list[Tree]:
    trees = []
    for block in text.strip().split("\n\n"):
        fields: dict[str, str] = {}
        for line in block.splitlines():
            key, _, value = line.partition(" ")
            fields[key] = value
        if "worktree" not in fields:
            continue
        branch = fields.get("branch")
        trees.append(
            Tree(
                path=Path(fields["worktree"]).resolve(),
                head=fields.get("HEAD"),
                branch=branch.removeprefix("refs/heads/") if branch else None,
                bare="bare" in fields,
            )
        )
    return trees


def open_repo(path: Path) -> Repo:
    if not path.is_dir():
        raise Refused("refused", f"{path} is not a folder")
    if git_line(path, "rev-parse", "--is-inside-work-tree") != "true":
        raise Refused("refused", f"{path} is not inside a git working tree")
    trees = parse_trees(git_must(path, "worktree", "list", "--porcelain"))
    if not trees:
        raise Refused("error", f"git lists no working tree for {path}")
    main = trees[0].path
    return Repo(main=main, name=main.name.removesuffix(".git"), trees=trees)


def run_paths(repo: Repo, run_id: str) -> tuple[Path, str]:
    return worktrees_root() / repo.name / run_id, BRANCH_PREFIX + run_id


def registered(repo: Repo, path: Path) -> Tree | None:
    return next((t for t in repo.trees if t.path == path), None)


def branch_exists(repo: Repo, branch: str) -> bool:
    return git(repo.main, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0


def check_target(target: Path, repo: Repo) -> None:
    """Refuse a worktree inside the repository, inside another working tree, or beside the repository."""
    advice = f"set {ROOT_VARIABLE} to a folder outside the repositories"
    for tree in repo.trees:
        if inside(target, tree.path):
            raise Refused("refused", f"{target} is inside the repository's working tree {tree.path}; {advice}")
    holder = repo.main.parent
    if holder not in (Path.home().resolve(), Path(holder.anchor)) and inside(target, holder):
        raise Refused("refused", f"{target} is inside {holder}, the folder that holds the repository; {advice}")
    existing = next(p for p in (target, *target.parents) if p.exists())
    top = git_line(existing, "rev-parse", "--show-toplevel")
    if top is not None:
        raise Refused("refused", f"{target} is inside the git working tree {top}; {advice}")


def load_profile() -> Any | None:
    """profile.py beside this script as a module, or None when it is not there or cannot be imported."""
    path = Path(__file__).resolve().parent / PROFILE_SCRIPT
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_worktree_profile", path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception:
        return None
    return module


def default_base(repo: Repo) -> tuple[str, str]:
    """The profile's git.target when profile.py sits beside this script, else main; and where it came from."""
    module = load_profile()
    if module is None:
        return FALLBACK_BASE, "fallback"
    try:
        target = module.resolve(repo.main)["profile"]["git"]["target"]
    except Exception as exc:
        detail = exc.as_json()["message"] if hasattr(exc, "as_json") else str(exc)
        raise Refused(
            "refused", f"the repository profile gives no target branch: {detail}; pass --base BRANCH"
        ) from exc
    return str(target), "profile"


def run_base(repo: Repo, branch: str, chosen: str | None) -> tuple[str, str]:
    """The base to compare a run branch with: --base, else the one recorded at create, else the default."""
    if chosen:
        return chosen, "option"
    recorded = git_line(repo.main, "config", "--get", f"branch.{branch}.{BASE_KEY}")
    return (recorded, "recorded") if recorded else default_base(repo)


def resolve_base(repo: Repo, base: str) -> tuple[str, str]:
    """The base as given, or origin/<base> when only that exists or the local branch is behind it, with its commit."""
    local = git_line(repo.main, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    remote = git_line(repo.main, "rev-parse", "--verify", "--quiet", f"origin/{base}^{{commit}}")
    if local and remote and local != remote:
        behind = git(repo.main, "merge-base", "--is-ancestor", local, remote).returncode == 0
        return (f"origin/{base}", remote) if behind else (base, local)
    if local:
        return base, local
    if remote:
        return f"origin/{base}", remote
    raise Refused("refused", f"no branch or commit {base!r} in the repository, nor origin/{base}; pass --base BRANCH")


def merged(repo: Repo, branch: str, base: str) -> bool | None:
    """Whether the branch is an ancestor of the base; None when the base cannot be found."""
    code = git(repo.main, "merge-base", "--is-ancestor", f"refs/heads/{branch}", base).returncode
    return {0: True, 1: False}.get(code)


def dirty_files(path: Path) -> list[str]:
    """The files not committed in a worktree: changed, staged and untracked (ignored files do not count)."""
    entries = git_must(path, "status", "--porcelain=v1", "-z").split("\0")
    files: list[str] = []
    i = 0
    while i < len(entries):
        entry = entries[i]
        if entry:
            files.append(entry[3:])
            if entry[0] in "RC":  # a rename or copy is followed by the path it came from
                i += 1
        i += 1
    return files


def create(path: Path, run_id: str, base: str | None) -> dict[str, Any]:
    repo = open_repo(path)
    target, branch = run_paths(repo, run_id)
    if target.exists() or registered(repo, target) is not None:
        raise Refused("exists", f"{target} exists already or is still registered as a worktree", path=str(target))
    if branch_exists(repo, branch):
        raise Refused("exists", f"the branch {branch} exists already", branch=branch)
    check_target(target, repo)
    name, base_from = (base, "option") if base else default_base(repo)
    name, commit = resolve_base(repo, name)
    git_must(repo.main, "worktree", "add", "-b", branch, str(target), commit, timeout=CHECKOUT_TIMEOUT)
    git_must(repo.main, "config", f"branch.{branch}.{BASE_KEY}", name)
    return {
        "status": "created",
        "repo": str(repo.main),
        "run_id": run_id,
        "path": str(target),
        "branch": branch,
        "base": name,
        "base_from": base_from,
        "commit": commit,
    }


def status(path: Path, run_id: str, base: str | None) -> dict[str, Any]:
    repo = open_repo(path)
    target, branch = run_paths(repo, run_id)
    tree = registered(repo, target)
    result: dict[str, Any] = {
        "status": "ok",
        "repo": str(repo.main),
        "run_id": run_id,
        "path": str(target),
        "exists": tree is not None and target.is_dir(),
        "registered": tree is not None,
        "branch": branch,
        "branch_exists": branch_exists(repo, branch),
        "head": None,
        "base": None,
        "base_from": None,
        "ahead": None,
        "behind": None,
        "merged": None,
        "dirty": [],
    }
    if result["branch_exists"]:
        name, base_from = run_base(repo, branch, base)
        result |= {"base": name, "base_from": base_from, "merged": merged(repo, branch, name)}
        result["head"] = git_line(repo.main, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}")
        counts = git_line(repo.main, "rev-list", "--left-right", "--count", f"{name}...refs/heads/{branch}")
        if counts:
            behind, ahead = counts.split()
            result |= {"ahead": int(ahead), "behind": int(behind)}
    if result["exists"]:
        result["dirty"] = dirty_files(target)
    return result


def remove(path: Path, run_id: str, *, force: bool, branch_mode: str, base: str | None) -> dict[str, Any]:
    repo = open_repo(path)
    target, branch = run_paths(repo, run_id)
    tree = registered(repo, target)
    has_branch = branch_exists(repo, branch)
    if tree is None and not has_branch:
        raise Refused("not-found", f"no worktree at {target} and no branch {branch}", path=str(target))
    if tree is not None and tree.path == repo.main:
        raise Refused("refused", f"{target} is the repository's main working tree")
    # Read the base before anything changes: it lives in the branch's config.
    name = run_base(repo, branch, base)[0] if has_branch and branch_mode == "merged" else None
    if tree is not None and target.is_dir() and not force:
        dirty = dirty_files(target)
        if dirty:
            raise Refused(
                "dirty",
                f"{target} holds changes that are not committed: commit them, or pass --force to lose them",
                path=str(target),
                dirty=dirty,
            )
    if tree is not None:
        git_must(
            repo.main, "worktree", "remove", *(["--force"] if force else []), str(target), timeout=CHECKOUT_TIMEOUT
        )
        with contextlib.suppress(OSError):  # the repository's folder under the root, when no other run is in it
            target.parent.rmdir()
    deleted, kept_because = False, None
    if has_branch:
        is_merged = merged(repo, branch, name) if name is not None else None
        if branch_mode == "keep":
            kept_because = "--keep-branch"
        elif branch_mode == "merged" and is_merged is None:
            kept_because = f"the base {name} is not found; pass --base or --delete-branch"
        elif branch_mode == "merged" and not is_merged:
            kept_because = f"not merged into {name}; pass --delete-branch to delete it"
        else:
            done = git(repo.main, "branch", "-D", branch)
            if done.returncode != 0:
                raise Refused(
                    "error",
                    f"the worktree is removed, but the branch is not: {done.stderr.strip()}",
                    worktree_removed=tree is not None,
                    branch=branch,
                )
            deleted = True
    return {
        "status": "removed",
        "repo": str(repo.main),
        "run_id": run_id,
        "path": str(target),
        "worktree_removed": tree is not None,
        "branch": branch,
        "base": name,
        "branch_deleted": deleted,
        "branch_kept_because": kept_because,
    }


def list_runs(path: Path) -> dict[str, Any]:
    repo = open_repo(path)
    folder = worktrees_root() / repo.name
    runs = []
    for tree in repo.trees[1:]:
        in_folder = tree.path.parent == folder
        on_run_branch = tree.branch is not None and tree.branch.startswith(BRANCH_PREFIX)
        if not (in_folder or on_run_branch):
            continue
        run_id = tree.path.name if in_folder or tree.branch is None else tree.branch.removeprefix(BRANCH_PREFIX)
        runs.append(
            {
                "run_id": run_id,
                "path": str(tree.path),
                "branch": tree.branch,
                "head": tree.head,
                "exists": tree.path.is_dir(),
            }
        )
    refs = git_must(repo.main, "for-each-ref", "--format=%(refname)", f"refs/heads/{BRANCH_PREFIX}").split()
    used = {t.branch for t in repo.trees}
    loose = [b for b in (r.removeprefix("refs/heads/") for r in refs) if b not in used]
    return {"status": "ok", "repo": str(repo.main), "folder": str(folder), "worktrees": runs, "branches": loose}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, words in (
        ("create", "make the run's worktree on a new branch run/<run-id>"),
        ("status", "where the run's worktree and branch stand"),
        ("remove", "remove the run's worktree, and its branch when it is merged"),
        ("list", "the run worktrees of a repository"),
    ):
        sub = commands.add_parser(name, help=words, description=words)
        sub.add_argument("repo", type=Path, help="the repository, or any folder inside it")
        if name == "list":
            continue
        sub.add_argument("run_id", type=run_id_type, metavar="RUN_ID", help="<YYYY-MM-DD-HHMM>-<process>")
        default = "the profile's git.target, else main" if name == "create" else "the base recorded at create"
        sub.add_argument("--base", type=base_type, metavar="BRANCH", help=f"the base branch (default: {default})")
        if name == "remove":
            sub.add_argument("--force", action="store_true", help="remove the worktree even with uncommitted changes")
            mode = sub.add_mutually_exclusive_group()
            mode.add_argument("--keep-branch", action="store_true", help="never delete the branch")
            mode.add_argument("--delete-branch", action="store_true", help="delete the branch even when not merged")
    args = parser.parse_args(argv)
    try:
        if args.command == "create":
            result = create(args.repo, args.run_id, args.base)
        elif args.command == "status":
            result = status(args.repo, args.run_id, args.base)
        elif args.command == "remove":
            branch_mode = "keep" if args.keep_branch else "delete" if args.delete_branch else "merged"
            result = remove(args.repo, args.run_id, force=args.force, branch_mode=branch_mode, base=args.base)
        else:
            result = list_runs(args.repo)
    except Refused as exc:
        print(json.dumps(exc.as_json(), ensure_ascii=False, indent=2))
        return EXIT_REFUSED
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
