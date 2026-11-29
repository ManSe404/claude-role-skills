"""The repository profile: three layers, the remote that picks a named profile, and the schema (ADR 0018)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from conftest import ROOT, load

SCRIPT = ROOT / "shared" / "profile.py"
DEFAULT = ROOT / "shared" / "profile-default.toml"
EXAMPLE = ROOT / "shared" / "profiles" / "example.toml"
SCHEMA = json.loads((ROOT / "shared" / "profile-schema.json").read_text(encoding="utf-8"))
profile = load(SCRIPT)

DEFAULT_TYPES = {"epic": "epic", "feature": "feature", "task": "task"}
DEFAULT_PROFILE = {
    "git": {"target": "main", "merge": "squash", "commit": "conventional", "work_item_ref": "Closes #{n}"},
    "language": {"docs": "en", "reports": "en"},
    "code": {"standard": "repository"},
    "tracker": {"kind": "github", "project": "", "write": "locked", "types": DEFAULT_TYPES},
    "gates": {"commands": ["make lint", "make typecheck", "make test"]},
}
REMOTES = """
"https://github.com/example-user/*" = "personal"
"git@git.example.com:team/*" = "team"
"""
PERSONAL = '[git]\nmerge = "rebase"\n'
TEAM = '[git]\ntarget = "development"\nwork_item_ref = "AB#{id}"\n\n[language]\ndocs = "sr"\n'


def environment(config: Path | None, home: Path) -> dict[str, str]:
    """The test's config folder (or none), a home with no ~/.claude in it, and git without the machine's config."""
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROCESS_DIR" and not k.startswith("GIT_")}
    env |= {"HOME": str(home), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    if config is not None:
        env["CLAUDE_PROCESS_DIR"] = str(config)
    return env


@pytest.fixture
def home(tmp_path: Path) -> Path:
    path = tmp_path / "home"
    path.mkdir()
    return path


def make_repo(path: Path, home: Path, remote: str | None = None, own: str | None = None) -> Path:
    """An empty git repository with an origin remote and, when given, its own .claude/process.toml."""
    env = environment(None, home)
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True, env=env, capture_output=True)
    if remote:
        subprocess.run(["git", "-C", str(path), "remote", "add", "origin", remote], check=True, env=env)
    if own is not None:
        (path / ".claude").mkdir()
        (path / ".claude" / "process.toml").write_text(own, encoding="utf-8")
    return path


def make_config(path: Path, profiles: dict[str, str], remotes: str | None = REMOTES) -> Path:
    (path / "profiles").mkdir(parents=True)
    for name, text in profiles.items():
        (path / "profiles" / f"{name}.toml").write_text(text, encoding="utf-8")
    if remotes is not None:
        (path / "remotes.toml").write_text(remotes, encoding="utf-8")
    return path


def run(*args: str | Path, config: Path | None, home: Path) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
        env=environment(config, home),
    )
    return proc.returncode, json.loads(proc.stdout)


def messages(result: dict[str, Any]) -> str:
    return "\n".join(e["message"] for e in result["errors"])


def test_with_no_user_configuration_the_default_applies(tmp_path: Path, home: Path) -> None:
    repo = make_repo(tmp_path / "repo", home, "https://github.com/example-user/tool.git")
    code, result = run(repo, config=None, home=home)
    assert code == 0, result
    assert result["name"] == "default" and result["chosen_by"] == "none"
    assert result["profile"] == DEFAULT_PROFILE
    assert set(result["sources"].values()) == {"default"}
    assert [layer["layer"] for layer in result["layers"]] == ["default"]


def test_without_remotes_toml_the_default_applies(tmp_path: Path, home: Path) -> None:
    config = make_config(tmp_path / "config", {"team": TEAM}, remotes=None)
    repo = make_repo(tmp_path / "repo", home, "https://git.example.com/team/service.git")
    code, result = run(repo, config=config, home=home)
    assert code == 0 and result["profile"] == DEFAULT_PROFILE


@pytest.mark.parametrize(
    ("remote", "name"),
    [
        ("https://github.com/example-user/tool.git", "personal"),
        ("git@github.com:example-user/tool.git", "personal"),
        ("ssh://git@github.com/Example-User/tool", "personal"),
        ("git@git.example.com:team/service.git", "team"),
        ("https://someone@git.example.com/team/service.git", "team"),
        ("ssh://git@git.example.com:2222/team/service.git", "team"),
    ],
)
def test_the_remote_picks_the_named_profile_in_https_or_ssh_form(
    tmp_path: Path, home: Path, remote: str, name: str
) -> None:
    config = make_config(tmp_path / "config", {"personal": PERSONAL, "team": TEAM})
    repo = make_repo(tmp_path / "repo", home, remote)
    code, result = run(repo, config=config, home=home)
    assert code == 0, result
    assert result["name"] == name and result["chosen_by"] == "remote" and result["remote"] == remote
    assert [layer["layer"] for layer in result["layers"]] == ["default", f"profile:{name}"]


def test_the_team_profile_overrides_the_default_and_reports_follow_its_documents(tmp_path: Path, home: Path) -> None:
    config = make_config(tmp_path / "config", {"team": TEAM})
    repo = make_repo(tmp_path / "repo", home, "git@git.example.com:team/service.git")
    code, result = run(repo, config=config, home=home)
    assert code == 0, result
    assert result["profile"]["git"] == {**DEFAULT_PROFILE["git"], "target": "development", "work_item_ref": "AB#{id}"}
    assert result["profile"]["language"] == {"docs": "sr", "reports": "sr"}


def test_the_longest_matching_pattern_wins(tmp_path: Path, home: Path) -> None:
    remotes = '"github.com/*" = "broad"\n"github.com/example-user/*" = "narrow"\n'
    config = make_config(tmp_path / "config", {"broad": "", "narrow": ""}, remotes)
    narrow = make_repo(tmp_path / "a", home, "git@github.com:example-user/tool.git")
    broad = make_repo(tmp_path / "b", home, "git@github.com:someone-else/tool.git")
    assert run(narrow, config=config, home=home)[1]["name"] == "narrow"
    assert run(broad, config=config, home=home)[1]["name"] == "broad"


def test_extends_chains_merge_base_first(tmp_path: Path, home: Path) -> None:
    profiles = {
        "base": '[tracker]\nkind = "none"\n\n[code]\nstandard = "house style"\n',
        "middle": 'extends = "base"\n\n[tracker]\nkind = "azure-devops"\nproject = "<project>"\n',
        "top": 'extends = "middle"\n\n[git]\ntarget = "trunk"\n',
    }
    config = make_config(tmp_path / "config", profiles, '"github.com/example-user/*" = "top"\n')
    repo = make_repo(tmp_path / "repo", home, "git@github.com:example-user/tool.git")
    code, result = run(repo, config=config, home=home)
    assert code == 0, result
    assert [layer["layer"] for layer in result["layers"]] == [
        "default",
        "profile:base",
        "profile:middle",
        "profile:top",
    ]
    assert result["profile"]["tracker"] == {
        "kind": "azure-devops",
        "project": "<project>",
        "write": "locked",
        "types": DEFAULT_TYPES,
    }
    assert result["profile"]["code"]["standard"] == "house style"
    assert result["profile"]["git"]["target"] == "trunk"


def test_an_extends_cycle_is_refused(tmp_path: Path, home: Path) -> None:
    profiles = {"one": 'extends = "two"\n', "two": 'extends = "one"\n'}
    config = make_config(tmp_path / "config", profiles, '"github.com/*" = "one"\n')
    repo = make_repo(tmp_path / "repo", home, "git@github.com:example-user/tool.git")
    code, result = run(repo, config=config, home=home)
    assert code == 1 and "extends cycle: one -> two -> one" in messages(result)


def test_the_repository_file_overrides_one_field(tmp_path: Path, home: Path) -> None:
    config = make_config(tmp_path / "config", {"personal": PERSONAL})
    own = '[gates]\ncommands = ["make check"]\n'
    repo = make_repo(tmp_path / "repo", home, "https://github.com/example-user/tool.git", own)
    code, result = run(repo, config=config, home=home)
    assert code == 0, result
    assert result["profile"]["gates"]["commands"] == ["make check"]  # a list is replaced whole
    assert result["profile"]["git"]["merge"] == "rebase"
    assert [layer["layer"] for layer in result["layers"]] == ["default", "profile:personal", "repository"]


def test_sources_name_the_layer_that_set_each_field(tmp_path: Path, home: Path) -> None:
    config = make_config(tmp_path / "config", {"team": TEAM})
    repo = make_repo(tmp_path / "repo", home, "git@git.example.com:team/service.git", '[git]\ntarget = "release"\n')
    code, result = run(repo, config=config, home=home)
    assert code == 0, result
    assert result["sources"] == {
        "git.target": "repository",
        "git.merge": "default",
        "git.commit": "default",
        "git.work_item_ref": "profile:team",
        "language.docs": "profile:team",
        "language.reports": "default",
        "code.standard": "default",
        "tracker.kind": "default",
        "tracker.project": "default",
        "tracker.write": "default",
        "tracker.types.epic": "default",
        "tracker.types.feature": "default",
        "tracker.types.task": "default",
        "gates.commands": "default",
    }


def test_the_item_types_merge_key_by_key_and_name_their_layer(tmp_path: Path, home: Path) -> None:
    team = '[tracker]\nkind = "azure-devops"\nproject = "<project>"\n\n'
    team += '[tracker.types]\nepic = "Epic"\nfeature = "Feature"\n'
    config = make_config(tmp_path / "config", {"team": team})
    own = '[tracker.types]\ntask = "Product Backlog Item"\n'
    repo = make_repo(tmp_path / "repo", home, "git@git.example.com:team/service.git", own)
    code, result = run(repo, config=config, home=home)
    assert code == 0, result
    assert result["profile"]["tracker"]["types"] == {
        "epic": "Epic",
        "feature": "Feature",
        "task": "Product Backlog Item",
    }
    assert {k: v for k, v in result["sources"].items() if k.startswith("tracker.types.")} == {
        "tracker.types.epic": "profile:team",
        "tracker.types.feature": "profile:team",
        "tracker.types.task": "repository",
    }
    assert "tracker.types" not in result["sources"]


def test_the_example_maps_the_agile_types() -> None:
    default = tomllib.loads(DEFAULT.read_text(encoding="utf-8"))
    example = tomllib.loads(EXAMPLE.read_text(encoding="utf-8"))
    merged, sources = profile.merge([("default", DEFAULT, default), ("profile:example", EXAMPLE, example)])
    assert merged["tracker"]["types"] == {"epic": "Epic", "feature": "Feature", "task": "User Story"}
    assert sources["tracker.types.task"] == "profile:example"
    assert default["tracker"]["types"] == DEFAULT_TYPES


def test_an_unknown_remote_stops_with_the_known_profiles(tmp_path: Path, home: Path) -> None:
    config = make_config(tmp_path / "config", {"team": TEAM, "personal": PERSONAL})
    repo = make_repo(tmp_path / "repo", home, "https://gitlab.example.org/group/tool.git")
    code, result = run(repo, config=config, home=home)
    assert code == 3
    assert result["status"] == "unknown-remote"
    assert result["remote"] == "https://gitlab.example.org/group/tool.git"
    assert result["normalized"] == "gitlab.example.org/group/tool"
    assert result["known_profiles"] == ["personal", "team"]
    assert "--profile NAME" in result["message"]


def test_a_repository_without_a_remote_stops_too(tmp_path: Path, home: Path) -> None:
    config = make_config(tmp_path / "config", {"team": TEAM})
    code, result = run(make_repo(tmp_path / "repo", home), config=config, home=home)
    assert code == 3 and result["remote"] is None and "no remote origin" in result["message"]


def test_a_named_profile_answers_the_unknown_remote(tmp_path: Path, home: Path) -> None:
    config = make_config(tmp_path / "config", {"team": TEAM})
    repo = make_repo(tmp_path / "repo", home, "https://gitlab.example.org/group/tool.git")
    code, result = run(repo, "--profile", "team", config=config, home=home)
    assert code == 0 and result["name"] == "team" and result["chosen_by"] == "option"
    code, result = run(repo, "--profile", "default", config=config, home=home)
    assert code == 0 and result["profile"] == DEFAULT_PROFILE
    code, result = run(repo, "--profile", "missing", config=config, home=home)
    assert code == 1 and "no profile 'missing' (known: team)" in messages(result)


def test_extends_in_the_repository_file_names_the_profile(tmp_path: Path, home: Path) -> None:
    config = make_config(tmp_path / "config", {"team": TEAM})
    own = 'extends = "team"\n\n[language]\nreports = "en"\n'
    repo = make_repo(tmp_path / "repo", home, "https://gitlab.example.org/group/tool.git", own)
    (repo / "src").mkdir()
    code, result = run(repo / "src", config=config, home=home)  # from a subfolder: the file is at the top
    assert code == 0, result
    assert result["chosen_by"] == "repository" and result["name"] == "team"
    assert result["profile"]["language"] == {"docs": "sr", "reports": "en"}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('[git]\nbranch = "main"\n', "git.branch: unknown key"),
        ('[deploy]\ntarget = "prod"\n', "deploy: unknown key"),
        ('extend = "team"\n', "extend: unknown key"),
    ],
)
def test_an_unknown_key_is_refused(tmp_path: Path, home: Path, text: str, expected: str) -> None:
    path = tmp_path / "bad.toml"
    path.write_text(text, encoding="utf-8")
    code, result = run("--check", path, config=None, home=home)
    assert code == 1 and expected in messages(result)
    config = make_config(tmp_path / "config", {"team": text})
    repo = make_repo(tmp_path / "repo", home, "git@git.example.com:team/service.git")
    code, result = run(repo, config=config, home=home)
    assert code == 1 and expected in messages(result)
    assert result["errors"][0]["file"].endswith("team.toml")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('[git]\nmerge = "fast-forward"\n', "git.merge: 'fast-forward' is not one of squash, merge, rebase"),
        ('[tracker]\nkind = "jira"\n', "tracker.kind: 'jira' is not one of github, azure-devops, none"),
        ('[tracker]\nwrite = "open"\n', "tracker.write: 'open' is not one of locked, approved"),
        ('[language]\ndocs = "de"\n', "language.docs: 'de' is not one of en, sr"),
        ('[language]\nreports = "de"\n', "language.reports: 'de' is not one of en, sr, docs"),
        ("[gates]\ncommands = []\n", "gates.commands: at least 1 item(s)"),
        ('[gates]\ncommands = "make test"\n', "gates.commands: must be a list"),
        ('git = "main"\n', "git: must be a table"),
        ('extends = "../other"\n', "extends: '../other' must match"),
        ('[tracker.types]\ntask = ""\n', "tracker.types.task: must not be empty"),
        ('[tracker.types]\nstory = "User Story"\n', "tracker.types.story: unknown key"),
        ('[tracker.types]\narchitecture = "Epic"\n', "tracker.types.architecture: unknown key"),
        ('[tracker]\ntypes = "User Story"\n', "tracker.types: must be a table"),
    ],
)
def test_a_bad_value_is_refused(tmp_path: Path, home: Path, text: str, expected: str) -> None:
    repo = make_repo(tmp_path / "repo", home, "https://github.com/example-user/tool.git", text)
    code, result = run(repo, config=None, home=home)
    assert code == 1 and expected in messages(result), result
    path = repo / ".claude" / "process.toml"
    code, result = run("--check", path, config=None, home=home)
    assert code == 1 and expected in messages(result)


def test_a_file_that_is_not_toml_is_refused(tmp_path: Path, home: Path) -> None:
    path = tmp_path / "broken.toml"
    path.write_text("[git\n", encoding="utf-8")
    code, result = run("--check", path, config=None, home=home)
    assert code == 1 and "not valid TOML" in messages(result)


def test_the_default_and_the_example_pass_the_schema() -> None:
    jsonschema.Draft202012Validator.check_schema(SCHEMA)
    default = tomllib.loads(DEFAULT.read_text(encoding="utf-8"))
    jsonschema.validate(default, SCHEMA)
    assert profile.schema_problems(default, SCHEMA) == []
    example = tomllib.loads(EXAMPLE.read_text(encoding="utf-8"))
    merged, _ = profile.merge([("default", DEFAULT, default), ("profile:example", EXAMPLE, example)])
    jsonschema.validate(merged, SCHEMA)
    assert profile.schema_problems(example, SCHEMA, partial=True) == []
    assert profile.check_file(EXAMPLE)["status"] == "ok"


@pytest.mark.parametrize(
    "change",
    [
        {"git": {"merge": "fast-forward"}},
        {"tracker": {"kind": "jira"}},
        {"tracker": {"write": "open"}},
        {"language": {"docs": "de"}},
        {"gates": {"commands": []}},
        {"gates": {"commands": [""]}},
        {"git": {"target": ""}},
        {"git": {"branch": "main"}},
        {"deploy": {}},
        {"tracker": {"types": {"epic": "epic", "feature": "feature"}}},
        {"tracker": {"types": {**DEFAULT_TYPES, "task": ""}}},
    ],
)
def test_the_scripts_check_agrees_with_jsonschema(change: dict[str, dict[str, Any]]) -> None:
    merged = json.loads(json.dumps(DEFAULT_PROFILE))
    for section, fields in change.items():
        merged.setdefault(section, {}).update(fields)
    assert profile.schema_problems(merged, SCHEMA) != []
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(merged, SCHEMA)


def test_a_missing_section_is_refused_only_in_the_merged_profile() -> None:
    partial = {"git": {"target": "trunk"}}
    assert profile.schema_problems(partial, SCHEMA, partial=True) == []
    problems = profile.schema_problems(partial, SCHEMA)
    assert "git.merge: missing" in problems and "language: missing" in problems


@pytest.mark.parametrize(
    "remote",
    [
        "https://github.com/example-user/tool.git",
        "https://someone@github.com/example-user/tool",
        "git@github.com:example-user/tool.git",
        "ssh://git@github.com:22/example-user/tool.git/",
        "github.com/Example-User/tool",
    ],
)
def test_every_form_of_a_remote_normalizes_the_same(remote: str) -> None:
    assert profile.normalize(remote) == "github.com/example-user/tool"


def test_the_sync_ships_the_default_and_the_schema_with_the_script() -> None:
    sync = load(ROOT / "tools" / "sync_shared.py")
    assert sync.SHARED["scripts/profile.py"] == {
        "shared/profile.py": "scripts/profile.py",
        "shared/profile-default.toml": "references/profile-default.toml",
        "shared/profile-schema.json": "references/profile-schema.json",
    }
    # A skill that runs data_profile.py must not take the profile loader with it.
    assert "scripts/profile.py" not in "Run `${CLAUDE_SKILL_DIR}/scripts/data_profile.py` on the sample."
