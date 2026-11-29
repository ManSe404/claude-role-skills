"""The acme-cloud-gcp fixture: the made-up bookshop on Google Cloud, for the cloud-architect skills.

PLANTED lists the eight problems a review of it must find: (number, short name, file, regex for the flawed line).
PLANTED_AT says where each one sits in the built fixture. ONLY_IN_CODE and ONLY_IN_EXPORT are the two drift items.
RESOURCES counts the resources the inventory must see. The script tests import these, so keep them in step with the
fixture.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path

import build_fixture
import pytest
from conftest import ROOT, git

INFRA = "infra"
APP = f"{INFRA}/app.tf"
DATA = f"{INFRA}/data.tf"
EDGE = f"{INFRA}/edge.tf"
IAM = f"{INFRA}/iam.tf"
ADMIN = f"{INFRA}/admin.tf"
NETWORK = f"{INFRA}/network.tf"
EXPORT = "exports/gcp-assets-2026-11-08.json"
CATALOG = "prices/gcp-catalog"

PLANTED: list[tuple[int, str, str, str]] = [
    (1, "database open to every address", DATA, r'^\s+value = "0\.0\.0\.0/0"$'),
    (2, "bucket readable by allUsers", DATA, r'^\s+member = "allUsers"$'),
    (3, "secret in plain environment variables", APP, r'^\s+value = "fake-smtp-password-not-real-7Qm"$'),
    (4, "firewall open from anywhere", ADMIN, r'^\s+source_ranges = \["0\.0\.0\.0/0"\]$'),
    (5, "single zone where the README demands two", DATA, r'^\s+availability_type = "ZONAL"$'),
    (6, "HTTPS proxy without an SSL policy", EDGE, r'^resource "google_compute_target_https_proxy" "web" \{$'),
    (7, "basic Editor role for a service account", IAM, r'^\s+role\s+= "roles/editor"$'),
    (8, "unpinned image tag", APP, r'^\s+image = "\$\{local\.registry\}/shop-worker:latest"$'),
]

PLANTED_AT: dict[int, str] = {
    1: f"{DATA}:20",
    2: f"{DATA}:98",
    3: f"{APP}:91",
    4: f"{ADMIN}:5",
    5: f"{DATA}:10",
    6: f"{EDGE}:43",
    7: f"{IAM}:19",
    8: f"{APP}:82",
}

ONLY_IN_CODE: tuple[str, str] = ("google_storage_bucket.backups", "larkspur-backups-prod")
ONLY_IN_EXPORT: tuple[str, str] = ("redis.googleapis.com/Instance", "larkspur-sessions-prod")
SECRET = "fake-smtp-password-not-real-7Qm"
PROJECT = "larkspur-shop-prod"
PROJECT_NUMBER = "000000000000"

RESOURCES = 41
PUBLIC = {
    "google_compute_instance.admin",
    "google_sql_database_instance.orders",
    "google_storage_bucket.exports",
    "google_compute_global_address.web",
    "google_compute_global_forwarding_rule.https",
    "google_compute_global_forwarding_rule.http",
}

HEAD = "0b49eff"
COMMITS = 3

FILES = ROOT / "fixtures" / "acme-cloud-gcp" / "files"
EXTRAS = ROOT / "fixtures" / "acme-cloud-gcp" / "extras"
PROJECT_NUMBER_RE = re.compile(r"\b\d{12}\b")
ADDRESS = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")

LAYOUT = [
    ".gitignore",
    "README.md",
    ADMIN,
    APP,
    DATA,
    EDGE,
    IAM,
    f"{INFRA}/messaging.tf",
    NETWORK,
    f"{INFRA}/variables.tf",
    f"{INFRA}/versions.tf",
]


def read(repo: Path, rel: str) -> str:
    return (repo / rel).read_text(encoding="utf-8")


def tracked(repo: Path) -> list[str]:
    return git(repo, "ls-files").splitlines()


def planted_line(repo: Path, rel: str, pattern: str) -> int:
    lines = read(repo, rel).splitlines()
    hits = [number for number, line in enumerate(lines, start=1) if re.search(pattern, line)]
    assert len(hits) == 1, f"{pattern!r} matches lines {hits} of {rel}, expected exactly one"
    return hits[0]


def test_builds_deterministically_with_the_same_head(tmp_path: Path) -> None:
    heads = {build_fixture.build("acme-cloud-gcp", tmp_path / name) for name in ("one", "two")}
    assert heads == {HEAD}


def test_history_has_every_commit_and_fictional_authors(gcp_repo: Path) -> None:
    log = git(gcp_repo, "log", "--format=%h %s").splitlines()
    assert len(log) == COMMITS
    assert log[0] == f"{HEAD} An admin VM for the migration"
    assert all(e.endswith("@example.com") for e in git(gcp_repo, "log", "--format=%ae").split())
    assert any("Open the database for the migration" in line for line in log)


def test_the_database_was_closed_before_the_migration(gcp_repo: Path) -> None:
    first = git(gcp_repo, "show", f"HEAD~2:{DATA}")
    assert "ipv4_enabled    = false" in first and "authorized_networks" not in first


def test_layout_is_exact_and_the_last_commit_equals_the_stored_files(gcp_repo: Path) -> None:
    assert sorted(tracked(gcp_repo)) == sorted(LAYOUT)
    assert git(gcp_repo, "status", "--porcelain", "--untracked-files=no") == ""
    for path in FILES.rglob("*"):
        if path.is_file():
            rel = path.relative_to(FILES).as_posix().removesuffix(".fixture")
            assert git(gcp_repo, "show", f"HEAD:{rel}") == path.read_text(encoding="utf-8"), rel


def test_extras_are_on_disk_but_not_committed(gcp_repo: Path) -> None:
    for rel in (EXPORT, f"{CATALOG}/services.json", f"{CATALOG}/skus-cloud-run-1.json"):
        assert (gcp_repo / rel).is_file()
        assert rel not in tracked(gcp_repo)


@pytest.mark.parametrize(("number", "name", "rel", "pattern"), PLANTED, ids=[p[1] for p in PLANTED])
def test_planted_problem_sits_on_its_line(
    gcp_repo: Path, record_property: Callable[[str, object], None], number: int, name: str, rel: str, pattern: str
) -> None:
    line = planted_line(gcp_repo, rel, pattern)
    record_property("planted", f"{number} {name}: {rel}:{line}")
    assert f"{rel}:{line}" == PLANTED_AT[number]


def test_clean_resources_are_clean_so_a_review_can_tell_them_apart(gcp_repo: Path) -> None:
    data = read(gcp_repo, DATA)
    assert data.count('public_access_prevention    = "enforced"') == 2
    assert 'ssl_mode        = "ENCRYPTED_ONLY"' in data and "point_in_time_recovery_enabled = true" in data
    app = read(gcp_repo, APP)
    assert "shop-web:3.4.2" in app and "secret_key_ref" in app
    assert "https_redirect = true" in read(gcp_repo, EDGE)


def test_the_readme_states_the_rules_a_review_judges_against(gcp_repo: Path) -> None:
    text = read(gcp_repo, "README.md")
    assert "survive the loss of one zone" in text and "`europe-west1`" in text and "Secret Manager" in text


def test_every_id_is_fictional_and_addresses_are_fake(gcp_repo: Path) -> None:
    for root in (FILES, EXTRAS):
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix == ".pyc":
                continue
            text = path.read_text(encoding="utf-8")
            assert set(PROJECT_NUMBER_RE.findall(text)) <= {PROJECT_NUMBER}, path
            assert all(d.endswith(("example.com", "gserviceaccount.com")) for d in ADDRESS.findall(text)), path


def test_the_only_secret_is_the_planted_fake_one(gcp_repo: Path) -> None:
    holders = [rel for rel in tracked(gcp_repo) if SECRET in read(gcp_repo, rel)]
    assert holders == [APP]
    assert "fake" in SECRET and "not-real" in SECRET
    assert SECRET not in read(gcp_repo, EXPORT)


def test_the_export_is_a_fake_asset_listing_with_one_row_nothing_in_code_creates(gcp_repo: Path) -> None:
    rows = json.loads(read(gcp_repo, EXPORT))
    assert isinstance(rows, list) and len(rows) == 37
    assert all(r["name"].startswith("//") and "assetType" in r for r in rows)
    assert any(r["assetType"] == ONLY_IN_EXPORT[0] and r["displayName"] == ONLY_IN_EXPORT[1] for r in rows)
    assert not any(ONLY_IN_CODE[1] in r["name"] for r in rows)


def test_the_recorded_catalog_answers_say_they_are_made_up(gcp_repo: Path) -> None:
    for path in sorted((gcp_repo / CATALOG).glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        assert "made up" in doc["_note"] and "not Google's list prices" in doc["_note"], path.name
        for sku in doc.get("skus", []):
            assert sku["skuId"].startswith("0") and sku["name"].startswith("services/0A0A-")
