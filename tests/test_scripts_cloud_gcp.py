"""The cloud-architect scripts on Google Cloud: the acme-cloud-gcp fixture and small cases of their own."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

import pytest
from conftest import ROOT, load, run_json
from test_fixture_acme_cloud_gcp import (
    APP,
    CATALOG,
    DATA,
    EXPORT,
    ONLY_IN_CODE,
    ONLY_IN_EXPORT,
    PLANTED_AT,
    PROJECT,
    PUBLIC,
    RESOURCES,
    SECRET,
)

INVENTORY = ROOT / "shared" / "cloud_inventory.py"
PRICE = ROOT / "shared" / "cloud_prices.py"
GCP_FILE = ROOT / "shared" / "cloud" / "gcp.json"
KEY_ENV = "GOOGLE_CLOUD_PRICING_API_KEY"
FAKE_KEY = "fake-pricing-key-not-real-0042"

CHECK_FOR_PLANTED = {
    1: "sql-open-to-internet",
    2: "bucket-public-member",
    3: "secret-in-settings",
    4: "firewall-open-from-anywhere",
    5: "sql-zonal",
    6: "lb-default-ssl-policy",
    7: "iam-basic-role",
    8: "unpinned-image",
}
PILLARS = {
    "Operational excellence",
    "Security, privacy, and compliance",
    "Reliability",
    "Cost optimization",
    "Performance optimization",
    "Sustainability",
}


def inv(path: Path, *args: str) -> dict[str, Any]:
    result: dict[str, Any] = run_json(INVENTORY, str(path), *args)
    return result


def by_id(result: dict[str, Any]) -> dict[str, Any]:
    return {r["id"]: r for r in result["resources"]}


def hits_of(result: dict[str, Any], check: str) -> list[dict[str, Any]]:
    return [h for family in result["checks"].values() for h in family if h["check"] == check]


@pytest.fixture(scope="module")
def full(gcp_repo: Path) -> dict[str, Any]:
    return inv(gcp_repo, "--checks", "--compare", str(gcp_repo / EXPORT))


def write(tmp: Path, name: str, text: str) -> None:
    path = tmp / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


PROVIDER = 'provider "google" {\n  project = "p-one"\n  region  = "europe-west4"\n}\n'


# ---------------------------------------------------------------------------- cloud_inventory on the fixture


def test_terraform_is_read_and_counted(full: dict[str, Any]) -> None:
    assert full["summary"]["resources"] == RESOURCES and full["providers"] == ["gcp"]
    assert full["levels"]["gcp"] == ["project", "network", "region", "subnetwork"]
    assert f"{APP}" in full["read"]["terraform"] and full["unresolved"] == []
    assert full["summary"]["helpers_skipped"] == 1  # the random_password


def test_a_resource_has_the_normalised_shape(full: dict[str, Any]) -> None:
    db = by_id(full)["google_sql_database_instance.orders"]
    assert db["type"] == "sqladmin.googleapis.com/Instance" and db["category"] == "database"
    assert db["name"] == "larkspur-prod-orders" and db["location"] == "europe-west1"
    assert db["file"] == DATA and db["attributes"]["public_ip"] is True
    assert db["attributes"]["availability"] == "ZONAL" and db["attributes"]["size"] == "db-custom-2-7680"


@pytest.mark.parametrize(
    ("rid", "network", "region", "subnetwork"),
    [
        ("google_compute_instance.admin", "larkspur-prod", "europe-west1", "larkspur-prod-app"),
        ("google_cloud_run_v2_service.web", "larkspur-prod", "europe-west1", "larkspur-prod-app"),
        ("google_cloud_run_v2_service.worker", None, "europe-west1", None),
        ("google_sql_database_instance.orders", "larkspur-prod", "europe-west1", None),
        ("google_sql_user.shop", "larkspur-prod", "europe-west1", None),
        ("google_compute_subnetwork.app", "larkspur-prod", "europe-west1", None),
        ("google_compute_firewall.admin_ssh", "larkspur-prod", "global", None),
        ("google_storage_bucket.covers", None, "EU", None),
    ],
)
def test_nesting_comes_from_the_provider_block_the_attributes_and_the_network(
    full: dict[str, Any], rid: str, network: str | None, region: str | None, subnetwork: str | None
) -> None:
    nesting = by_id(full)[rid]["nesting"]
    assert nesting["project"] == PROJECT
    assert (nesting["network"], nesting["region"], nesting["subnetwork"]) == (network, region, subnetwork)


def test_a_global_type_keeps_its_location_and_a_zonal_one_its_zone(full: dict[str, Any]) -> None:
    rows = by_id(full)
    assert rows["google_compute_network.main"]["location"] == "global"
    assert rows["google_compute_global_forwarding_rule.https"]["nesting"]["region"] == "global"
    assert rows["google_compute_instance.admin"]["location"] == "europe-west1-b"
    assert rows["google_storage_bucket.exports"]["location"] == "EU"


def test_names_and_roles_are_not_hidden_but_the_planted_secret_is(full: dict[str, Any]) -> None:
    rows = by_id(full)
    assert rows["google_secret_manager_secret.db_password"]["name"] == "db-password"
    grant = rows["google_secret_manager_secret_iam_member.web_db_password"]
    assert grant["attributes"]["role"] == "roles/secretmanager.secretAccessor"
    web = rows["google_cloud_run_v2_service.web"]["attributes"]["settings"]
    assert web["DB_PASSWORD"] == {"secret_key_ref": {"secret": "db-password", "version": "latest"}}
    worker = rows["google_cloud_run_v2_service.worker"]["attributes"]["settings"]
    assert worker["SMTP_PASSWORD"].startswith("<hidden")


def test_public_exposure_is_computed_with_a_reason(full: dict[str, Any]) -> None:
    public = {r["id"]: r for r in full["exposure"]["public"]}
    assert set(public) == PUBLIC
    assert "authorised network admits every address" in public["google_sql_database_instance.orders"]["why"]
    assert public["google_storage_bucket.exports"]["anonymous"] is True
    assert "firewall rule in its network" in public["google_compute_instance.admin"]["why"]
    private = {r["id"]: r["why"] for r in full["exposure"]["private"]}
    assert private["google_cloud_run_v2_service.web"] == "takes traffic only from a load balancer and its own network"
    assert private["google_cloud_run_v2_service.worker"] == "internal ingress only"
    assert "google_storage_bucket.covers" in private


def test_reach_runs_from_the_load_balancer_to_the_shop_and_what_it_reads(full: dict[str, Any]) -> None:
    reach = {r["to"]: r for r in full["exposure"]["reach"]}
    web = reach["google_cloud_run_v2_service.web"]["path"]
    assert web[:3] == [
        "internet",
        "google_compute_global_forwarding_rule.https",
        "google_compute_target_https_proxy.web",
    ]
    assert "google_compute_region_network_endpoint_group.web" in web
    assert "google_secret_manager_secret.db_password" in reach and "google_pubsub_topic.orders" in reach
    stops = {s["id"] for s in full["exposure"]["stops"]}
    assert "google_cloud_run_v2_service.worker" in stops and "google_cloud_run_v2_service.web" not in stops
    assert "google_storage_bucket.exports" not in {r["to"] for r in full["exposure"]["reach"] if not r["direct"]}


def test_the_open_firewall_rule_is_reported(full: dict[str, Any]) -> None:
    rules = {r["id"]: r for r in full["exposure"]["permissive_rules"]}
    assert set(rules) == {"google_compute_firewall.admin_ssh"}
    assert rules["google_compute_firewall.admin_ssh"]["port"] == ["22"]


@pytest.mark.parametrize("number", sorted(CHECK_FOR_PLANTED))
def test_every_planted_problem_has_a_hit_at_its_line(full: dict[str, Any], number: int) -> None:
    hits = hits_of(full, CHECK_FOR_PLANTED[number])
    assert PLANTED_AT[number] in {f"{h['file']}:{h['line']}" for h in hits}


def test_clean_resources_have_no_such_hits(full: dict[str, Any]) -> None:
    flagged = {(h["check"], h["resource"]) for family in full["checks"].values() for h in family}
    assert ("unpinned-image", "google_cloud_run_v2_service.web") not in flagged
    assert ("secret-in-settings", "google_cloud_run_v2_service.web") not in flagged
    assert ("bucket-no-public-access-prevention", "google_storage_bucket.covers") not in flagged
    assert ("lb-plain-http", "google_compute_target_http_proxy.redirect") not in flagged
    assert ("firewall-open-from-anywhere", "google_compute_firewall.internal") not in flagged
    assert ("sql-no-backups", "google_sql_database_instance.orders") not in flagged
    assert ("address-not-used", "google_compute_global_address.web") not in flagged
    assert ("password-in-code", "google_sql_user.shop") not in flagged  # a random_password stays unknown


def test_every_check_names_one_of_the_six_pillars() -> None:
    table = json.loads(GCP_FILE.read_text(encoding="utf-8"))
    ids = [c["id"] for c in table["checks"]]
    assert len(ids) == len(set(ids))
    assert {c["pillar"] for c in table["checks"]} == PILLARS
    native = set(table["types"])
    for check in table["checks"]:
        assert set(check["types"]) <= native, check["id"]
    for entry in table["exposure"]:
        assert set(entry["types"]) <= native


def test_drift_finds_the_one_only_in_code_and_the_one_only_in_export(full: dict[str, Any]) -> None:
    compare = full["compare"]
    assert [(r["id"], r["name"]) for r in compare["only_in_code"]] == [ONLY_IN_CODE]
    assert [(r["type"], r["name"]) for r in compare["only_in_export"]] == [ONLY_IN_EXPORT]
    assert compare["differences"] == [] and compare["not_comparable"] == []
    ignored = {r["type"] for r in compare["ignored"]}
    assert {"cloudresourcemanager.googleapis.com/Project", "run.googleapis.com/Revision"} <= ignored
    assert len(compare["in_both"]) == 26


def test_no_secret_value_reaches_stdout_on_the_fixture(gcp_repo: Path) -> None:
    for args in ([], ["--checks"], ["--compare", str(gcp_repo / EXPORT)]):
        done = subprocess.run(
            [sys.executable, str(INVENTORY), str(gcp_repo), *args], capture_output=True, text=True, check=True
        )
        assert SECRET not in done.stdout


def test_an_asset_export_gives_types_names_locations_and_placement(gcp_repo: Path) -> None:
    result: dict[str, Any] = run_json(INVENTORY, "--from-export", str(gcp_repo / EXPORT))
    rows = list(result["resources"])
    assert result["providers"] == ["gcp"] and len(rows) == 37
    names = {(r["type"], r["name"]): r for r in rows}
    vm = names[("compute.googleapis.com/Instance", "larkspur-prod-admin")]
    assert vm["location"] == "europe-west1-b" and vm["nesting"]["region"] == "europe-west1"
    assert vm["nesting"]["project"] == PROJECT
    assert ("storage.googleapis.com/Bucket", "larkspur-covers-prod") in names  # a bucket's name has no project part
    assert names[("compute.googleapis.com/Firewall", "larkspur-prod-admin-ssh")]["nesting"]["region"] == "global"
    assert result["exposure"]["public"] == []


# ---------------------------------------------------------------------------- Terraform on Google Cloud


def test_a_zone_gives_the_region_and_a_resource_project_wins(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.tf",
        PROVIDER + 'resource "google_compute_instance" "vm" {\n  name    = "vm"\n  project = "p-two"\n'
        '  zone    = "us-central1-f"\n  machine_type = "t2a-standard-1"\n}\n'
        'resource "google_storage_bucket" "b" {\n  name     = "b"\n  location = "US"\n}\n',
    )
    rows = by_id(inv(tmp_path, "--checks"))
    vm = rows["google_compute_instance.vm"]
    assert vm["nesting"]["project"] == "p-two" and vm["nesting"]["region"] == "us-central1"
    assert vm["location"] == "us-central1-f"
    assert rows["google_storage_bucket.b"]["nesting"] == {
        "project": "p-one",
        "region": "US",
        "network": None,
        "subnetwork": None,
    }


def test_a_google_beta_provider_block_gives_its_project(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.tf",
        'provider "google-beta" {\n  project = "p-beta"\n}\nresource "google_pubsub_topic" "t" {\n'
        '  provider = google-beta\n  name     = "t"\n}\n',
    )
    assert by_id(inv(tmp_path))["google_pubsub_topic.t"]["nesting"]["project"] == "p-beta"


@pytest.mark.parametrize(
    ("body", "state", "anonymous"),
    [
        ('  ingress = "INGRESS_TRAFFIC_ALL"\n', "public", False),
        ("  invoker_iam_disabled = true\n", "public", True),
        ('  ingress = "INGRESS_TRAFFIC_INTERNAL_ONLY"\n', "private", False),
    ],
)
def test_cloud_run_ingress_decides_its_exposure(tmp_path: Path, body: str, state: str, anonymous: bool) -> None:
    write(tmp_path, "main.tf", f'resource "google_cloud_run_v2_service" "s" {{\n  name = "s"\n{body}}}\n')
    found = {r["id"]: r for r in inv(tmp_path)["exposure"][state]}
    assert found["google_cloud_run_v2_service.s"]["anonymous"] is anonymous


def test_a_first_generation_cloud_run_service_reads_its_ingress_annotation(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.tf",
        'resource "google_cloud_run_service" "old" {\n  name     = "old"\n  location = "europe-west1"\n'
        '  metadata {\n    annotations = {\n      "run.googleapis.com/ingress" = "internal"\n    }\n  }\n'
        '  template {\n    spec {\n      containers {\n        image = "gcr.io/p/old"\n      }\n    }\n  }\n}\n'
        'resource "google_cloud_run_service_iam_member" "all" {\n  service = google_cloud_run_service.old.name\n'
        '  role    = "roles/run.invoker"\n  member  = "allUsers"\n}\n',
    )
    result = inv(tmp_path, "--checks")
    assert {r["id"] for r in result["exposure"]["private"]} == {"google_cloud_run_service.old"}
    assert hits_of(result, "invoker-all-users") and hits_of(result, "unpinned-image")


def test_cloud_armor_on_the_backend_stops_the_walk(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.tf",
        'resource "google_compute_security_policy" "armor" {\n  name = "armor"\n}\n'
        'resource "google_cloud_run_v2_service" "s" {\n  name = "s"\n}\n'
        'resource "google_compute_region_network_endpoint_group" "neg" {\n  name = "neg"\n'
        "  cloud_run {\n    service = google_cloud_run_v2_service.s.name\n  }\n}\n"
        'resource "google_compute_backend_service" "b" {\n  name            = "b"\n'
        "  security_policy = google_compute_security_policy.armor.id\n"
        "  backend {\n    group = google_compute_region_network_endpoint_group.neg.id\n  }\n}\n"
        'resource "google_compute_url_map" "m" {\n  name            = "m"\n'
        "  default_service = google_compute_backend_service.b.id\n}\n"
        'resource "google_compute_target_https_proxy" "p" {\n  name    = "p"\n  url_map = google_compute_url_map.m.id\n'
        '  ssl_policy = "modern"\n}\n'
        'resource "google_compute_global_forwarding_rule" "f" {\n  name   = "f"\n'
        "  target = google_compute_target_https_proxy.p.id\n}\n",
    )
    result = inv(tmp_path, "--checks")
    reach = {r["to"]: r for r in result["exposure"]["reach"]}
    assert reach["google_compute_backend_service.b"]["behind_stop"] is True
    assert "google_compute_region_network_endpoint_group.neg" not in reach
    assert "google_compute_security_policy.armor" not in reach  # a policy is not where traffic goes
    assert not hits_of(result, "backend-no-cloud-armor") and not hits_of(result, "lb-default-ssl-policy")


@pytest.mark.parametrize(
    ("ports", "direction", "hit"),
    [
        ('["443"]', "INGRESS", False),
        ('["22", "443"]', "INGRESS", True),
        (None, "INGRESS", True),
        ('["22"]', "EGRESS", False),
    ],
)
def test_firewall_hits_need_an_inbound_allow_beyond_web_ports(
    tmp_path: Path, ports: str | None, direction: str, hit: bool
) -> None:
    allow = f'  allow {{\n    protocol = "tcp"\n{f"    ports = {ports}" + chr(10) if ports else ""}  }}\n'
    write(
        tmp_path,
        "main.tf",
        f'resource "google_compute_firewall" "f" {{\n  name = "f"\n  network = "default"\n'
        f'  direction = "{direction}"\n  source_ranges = ["0.0.0.0/0"]\n{allow}}}\n',
    )
    assert bool(hits_of(inv(tmp_path, "--checks"), "firewall-open-from-anywhere")) is hit


def test_a_deny_rule_from_anywhere_is_not_an_open_rule(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.tf",
        'resource "google_compute_firewall" "f" {\n  name = "f"\n  network = "default"\n'
        '  source_ranges = ["0.0.0.0/0"]\n  deny {\n    protocol = "all"\n  }\n}\n',
    )
    assert not hits_of(inv(tmp_path, "--checks"), "firewall-open-from-anywhere")


def test_a_database_with_no_public_ip_is_private_and_a_literal_password_is_a_hit(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.tf",
        'resource "google_sql_database_instance" "db" {\n  name = "db"\n  database_version = "MYSQL_8_0"\n'
        '  root_password = "fake-root-password-not-real-1x"\n'
        '  settings {\n    tier = "db-f1-micro"\n    availability_type = "REGIONAL"\n'
        "    ip_configuration {\n      ipv4_enabled = false\n    }\n  }\n}\n",
    )
    result = inv(tmp_path, "--checks")
    assert {r["id"] for r in result["exposure"]["private"]} == {"google_sql_database_instance.db"}
    for check in ("password-in-code", "sql-shared-core", "sql-no-backups", "sql-ssl-not-enforced"):
        assert hits_of(result, check), check
    for check in ("sql-zonal", "sql-public-ip", "sql-no-point-in-time-recovery"):
        assert not hits_of(result, check), check
    assert "fake-root-password-not-real-1x" not in json.dumps(result)


def test_a_public_acl_and_an_enforced_bucket(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.tf",
        'resource "google_storage_bucket" "open" {\n  name = "open"\n  location = "EU"\n}\n'
        'resource "google_storage_bucket_acl" "open" {\n  bucket = google_storage_bucket.open.name\n'
        '  predefined_acl = "publicRead"\n}\n'
        'resource "google_storage_bucket" "shut" {\n  name = "shut"\n  location = "EU"\n'
        '  public_access_prevention = "enforced"\n}\n',
    )
    result = inv(tmp_path, "--checks")
    public = {r["id"]: r for r in result["exposure"]["public"]}
    assert public["google_storage_bucket.open"]["anonymous"] is True
    assert {r["id"] for r in result["exposure"]["private"]} == {"google_storage_bucket.shut"}
    assert hits_of(result, "bucket-public-acl") and hits_of(result, "uniform-access-off")


def test_a_credential_in_an_identifier_attribute_is_still_hidden(tmp_path: Path) -> None:
    key = "-----BEGIN PRIVATE KEY-----"
    write(
        tmp_path,
        "main.tf",
        f'resource "google_secret_manager_secret" "s" {{\n  secret_id = "api-token"\n  description = "{key}"\n}}\n'
        'resource "google_project_service" "sm" {\n  service = "secretmanager.googleapis.com"\n}\n',
    )
    result = inv(tmp_path)
    rows = by_id(result)
    assert rows["google_secret_manager_secret.s"]["name"] == "api-token"
    assert rows["google_project_service.sm"]["name"] == "secretmanager.googleapis.com"
    assert key not in json.dumps(result)


def test_one_setting_block_with_a_secret_reference_is_one_setting(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.tf",
        'resource "google_cloud_run_v2_service" "s" {\n  name = "s"\n  template {\n    containers {\n'
        '      image = "app:1.0.0"\n      env {\n        name = "API_TOKEN"\n        value_source {\n'
        '          secret_key_ref {\n            secret  = "api-token"\n            version = "3"\n'
        "          }\n        }\n      }\n    }\n  }\n}\n",
    )
    settings = by_id(inv(tmp_path))["google_cloud_run_v2_service.s"]["attributes"]["settings"]
    assert settings == {"API_TOKEN": {"secret_key_ref": {"secret": "api-token", "version": "3"}}}


def test_a_location_the_code_leaves_unknown_is_not_drift(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.tf",
        'variable "region" {\n  type = string\n}\nresource "google_cloud_run_v2_service" "s" {\n'
        '  name     = "shop"\n  location = var.region\n}\n',
    )
    rows = [
        {
            "name": "//run.googleapis.com/projects/p/locations/europe-west1/services/shop",
            "assetType": "run.googleapis.com/Service",
        }
    ]
    write(tmp_path, "export.json", json.dumps(rows))
    compare = inv(tmp_path, "--compare", str(tmp_path / "export.json"))["compare"]
    assert len(compare["in_both"]) == 1 and compare["differences"] == []


def test_an_asset_list_without_locations_is_read_from_the_names(tmp_path: Path) -> None:
    write(tmp_path, "main.tf", PROVIDER + 'resource "google_pubsub_topic" "t" {\n  name = "orders"\n}\n')
    doc = {
        "assets": [
            {"name": "//pubsub.googleapis.com/projects/p-one/topics/orders", "assetType": "pubsub.googleapis.com/Topic"}
        ]
    }
    write(tmp_path, "list.json", json.dumps(doc))
    compare = inv(tmp_path, "--compare", str(tmp_path / "list.json"))["compare"]
    assert compare["only_in_code"] == [] and compare["only_in_export"] == [] and compare["differences"] == []


def test_a_condition_can_look_at_what_refers_to_a_resource() -> None:
    module = load(INVENTORY)
    providers = module.load_providers()
    inventory = module.Inventory(None, providers)
    net = module.Raw("n", "terraform", "google_compute_network", "n", "a.tf", 1, {"name": "n"}, {}, [])
    rule = module.Raw(
        "f",
        "terraform",
        "google_compute_firewall",
        "f",
        "a.tf",
        5,
        {"name": "f", "disabled": True},
        {},
        [{"to": "n", "via": "network", "line": 6}],
    )
    inventory.raws += [net, rule]
    resources = inventory.build()
    cond = {"referred_by": "compute.googleapis.com/Firewall", "where": {"attr": "disabled", "is": True}}
    assert module.holds(resources["n"], cond, resources)["resource"] == "f"
    assert module.holds(resources["n"], {**cond, "where": {"attr": "disabled", "is": False}}, resources) is None


# ---------------------------------------------------------------------------- cloud_prices on Google Cloud


def recorded(gcp_repo: Path, calls: list[tuple[str, dict[str, str]]]) -> Any:
    """A stand-in for the price list: answers from the recorded files and notes every call and its headers."""
    folder = gcp_repo / CATALOG

    def answer(url: str, timeout: float, headers: dict[str, str] | None = None) -> Any:
        calls.append((url, dict(headers or {})))
        assert timeout == 9.0
        if url.startswith("https://cloudbilling.googleapis.com/v1/services?"):
            return json.loads((folder / "services.json").read_text())
        if "/services/0A0A-0000-0002/skus" in url:
            page = "2" if "pageToken=page-2" in url else "1"
            return json.loads((folder / f"skus-cloud-run-{page}.json").read_text())
        if "/services/0A0A-0000-0003/skus" in url:
            return json.loads((folder / "skus-cloud-sql.json").read_text())
        raise HTTPError(url, 404, "Not Found", {}, None)  # type: ignore[arg-type]

    return answer


@pytest.fixture
def module() -> Any:
    return load(PRICE)


RUN_CPU = {
    "id": "cpu",
    "label": "Cloud Run CPU",
    "service": "Cloud Run",
    "meter": "CPU Allocation Time (tier 1)",
    "unit": "s",
    "quantity": 2_000_000,
}
RUN_MEMORY = {"id": "memory", "service": "Cloud Run", "meter": "Memory Allocation Time (tier 1)", "quantity": 4_000_000}
SQL_CPU = {
    "id": "sql",
    "service": "0A0A-0000-0003",
    "meter": "Cloud SQL for PostgreSQL: Regional - vCPU in Belgium",
    "unit": "h",
    "quantity": 1460,
}


def gcp_bom(*items: dict[str, Any]) -> dict[str, Any]:
    return {"cloud": "gcp", "region": "europe-west1", "currency": "USD", "items": list(items)}


def test_online_reads_the_catalog_page_by_page_with_the_key_in_a_header(
    module: Any, gcp_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, dict[str, str]]] = []
    monkeypatch.setattr(module, "_fetch_json", recorded(gcp_repo, calls))
    result = module.run(gcp_bom(RUN_CPU, RUN_MEMORY, SQL_CPU), None, True, 9.0, env={KEY_ENV: FAKE_KEY})
    items = {i["id"]: i for i in result["items"]}
    assert result["not_priced"] == []
    # The free tier is the first tier at price 0; the rest is billed at the second tier's price.
    assert items["cpu"]["monthly"] == pytest.approx((2_000_000 - 180_000) * 0.00002)
    assert [t["from"] for t in items["cpu"]["tiers"]] == [0.0, 180000.0]
    assert items["cpu"]["sku"] == "0B0B-0000-0001" and items["cpu"]["region"] == "europe-west1"
    assert items["memory"]["monthly"] == pytest.approx((4_000_000 - 360_000) * 0.000002)
    assert items["sql"]["monthly"] == pytest.approx(1460 * 0.08) and items["sql"]["service"] == "Cloud SQL"
    assert items["cpu"]["effective_from"] == "2026-11-10" and "cloudbilling.googleapis.com" in items["cpu"]["source"]
    urls = [u for u, _ in calls]
    assert sum("/services?" in u for u in urls) == 1  # the names are looked up once
    assert sum("0A0A-0000-0002/skus" in u for u in urls) == 2  # two pages, read once for both Cloud Run items
    assert all("currencyCode=USD" in u for u in urls if "/skus" in u)
    assert all(h.get("X-Goog-Api-Key") == FAKE_KEY for _, h in calls)
    assert all(FAKE_KEY not in u for u in urls)
    assert FAKE_KEY not in json.dumps(result)


def test_a_commitment_price_and_another_region_are_left_out(
    module: Any, gcp_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "_fetch_json", recorded(gcp_repo, []))
    loose = {"id": "cpu", "service": "Cloud Run", "product": "Compute", "quantity": 10}
    result = module.run(gcp_bom(loose), None, True, 9.0, env={KEY_ENV: FAKE_KEY})
    item = result["items"][0]
    assert item["status"] == "ambiguous"  # CPU and memory are both Compute in europe-west1
    assert {c["meter"] for c in item["candidates"]} == {
        "CPU Allocation Time (tier 1)",
        "Memory Allocation Time (tier 1)",
    }
    elsewhere = {**RUN_CPU, "region": "asia-east1"}
    assert module.run(gcp_bom(elsewhere), None, True, 9.0, env={KEY_ENV: FAKE_KEY})["items"][0]["status"] == "not_found"


def test_without_the_key_no_price_is_given_and_nothing_is_called(module: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def no_network(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("without a key nothing may go online")

    monkeypatch.setattr(module, "_fetch_json", no_network)
    result = module.run(gcp_bom(RUN_CPU, SQL_CPU), None, True, 9.0, env={})
    assert [i["status"] for i in result["items"]] == ["no_key", "no_key"]
    assert all(i["monthly"] is None for i in result["items"])
    assert KEY_ENV in result["items"][0]["reason"] and "--prices" in result["items"][0]["reason"]
    assert result["totals"][0]["monthly"] == 0 and result["totals"][0]["items_priced"] == 0


def test_a_refused_key_is_said_so(module: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def refused(url: str, timeout: float, headers: dict[str, str] | None = None) -> Any:
        raise HTTPError(url, 403, "Forbidden", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr(module, "_fetch_json", refused)
    item = module.run(gcp_bom(SQL_CPU), None, True, 9.0, env={KEY_ENV: FAKE_KEY})["items"][0]
    assert item["status"] == "key_refused" and "Cloud Billing API" in item["reason"]


def test_a_listing_longer_than_the_page_limit_is_not_guessed_at(module: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def endless(url: str, timeout: float, headers: dict[str, str] | None = None) -> Any:
        return {"skus": [], "nextPageToken": "more"}

    monkeypatch.setattr(module, "_fetch_json", endless)
    item = module.run(gcp_bom(SQL_CPU), None, True, 9.0, env={KEY_ENV: FAKE_KEY})["items"][0]
    assert item["status"] == "too_large" and "pages" in item["reason"]


def test_an_unknown_service_name_says_what_to_give(
    module: Any, gcp_repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "_fetch_json", recorded(gcp_repo, []))
    item = module.run(
        gcp_bom({"id": "x", "service": "Cloud Nothing", "quantity": 1}), None, True, 9.0, env={KEY_ENV: FAKE_KEY}
    )
    assert item["items"][0]["status"] == "not_found" and "exact name or its id" in item["items"][0]["reason"]


def test_the_rows_fetched_online_come_back_as_a_dated_table_that_prices_the_same(
    module: Any, gcp_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "_fetch_json", recorded(gcp_repo, []))
    online = module.run(gcp_bom(RUN_CPU, SQL_CPU), None, True, 9.0, env={KEY_ENV: FAKE_KEY})
    [table] = online["tables"]
    assert table["cloud"] == "gcp" and table["as_of"] == online["as_of"] and table["rows"]
    saved = tmp_path / "gcp-prices.json"
    saved.write_text(json.dumps(table))
    bom = tmp_path / "bom.json"
    bom.write_text(json.dumps(gcp_bom(RUN_CPU, {**SQL_CPU, "service": "Cloud SQL"})))
    offline: dict[str, Any] = run_json(PRICE, str(bom), "--prices", str(saved))
    assert offline["not_priced"] == []
    assert offline["totals"][0]["monthly"] == online["totals"][0]["monthly"]


def test_the_key_never_reaches_the_output_even_in_an_error(module: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def leaky(url: str, timeout: float, headers: dict[str, str] | None = None) -> Any:
        raise ValueError(f"the server echoed {FAKE_KEY}")

    monkeypatch.setattr(module, "_fetch_json", leaky)
    result = module.run(gcp_bom(SQL_CPU), None, True, 9.0, env={KEY_ENV: FAKE_KEY})
    assert result["items"][0]["status"] == "error" and FAKE_KEY not in json.dumps(result)


def test_the_installed_skill_knows_the_google_price_list() -> None:
    skill = ROOT / "plugins" / "cloud-architect" / "skills" / "cloud-design"
    tables = load(skill / "scripts" / "cloud_prices.py")._provider_tables()
    assert tables["gcp"]["api"] == "catalog" and tables["gcp"]["key_env"] == KEY_ENV
    assert (skill / "references" / "cloud" / "gcp.md").is_file()


def test_the_cli_without_a_key_exits_cleanly_and_prices_nothing(tmp_path: Path) -> None:
    bom = tmp_path / "bom.json"
    bom.write_text(json.dumps(gcp_bom(SQL_CPU)))
    env = {k: v for k, v in os.environ.items() if k != KEY_ENV}
    done = subprocess.run(
        [sys.executable, str(PRICE), str(bom), "--online", "--timeout", "1"],
        capture_output=True,
        text=True,
        env=env,
        check=True,
        timeout=60,
    )
    assert json.loads(done.stdout)["items"][0]["status"] == "no_key"
