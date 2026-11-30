from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from conftest import ROOT, run_json

SCRIPT = ROOT / "shared" / "chain_status.py"
RUN = ROOT / "tests" / "data" / "runs" / "2026-11-29-1015-architecture-assessment"


def page(
    skill: str, title: str, tone: str | None = None, high_open: int = 0, open_items: list[str] | None = None
) -> str:
    data: dict[str, Any] = {
        "skill": skill,
        "title": title,
        "sections": [{"title": "Notes", "blocks": [{"type": "text", "text": "Plain."}]}],
    }
    if tone:
        data["verdict"] = {"text": f"{title} verdict", "tone": tone}
    if high_open:
        items = [{"severity": "high", "title": f"finding {i}"} for i in range(high_open)]
        items.append({"severity": "low", "title": "small", "status": "fixed"})
        data["sections"].append({"title": "Findings", "blocks": [{"type": "findings", "items": items}]})
    if open_items:
        data["facts"] = {"version": 1, "scope": title, "open": open_items}
    return json.dumps(data)


def write_chain(folder: Path) -> None:
    (folder / "codebase-map-2026-11-10.json").write_text(
        page("codebase-map", "Map", "warn", 1, ["the cron job"]), "utf-8"
    )
    (folder / "code-audit-2026-11-09.json").write_text(page("code-audit", "Audit, old", "ok"), "utf-8")
    (folder / "code-audit-2026-11-11.json").write_text(page("code-audit", "Audit", "bad", 2), "utf-8")
    (folder / "code-audit-2026-11-11.html").write_text("<html></html>", "utf-8")
    (folder / "test-gap-2026-11-11.json").write_text('{"skill": "test-gap", "title": "broken"}', "utf-8")
    (folder / "notes-2026-11-11.json").write_text('{"not": "a page of any step"}', "utf-8")


def test_the_newest_valid_page_of_each_step_is_read(tmp_path: Path) -> None:
    write_chain(tmp_path)
    out = run_json(SCRIPT, "--folder", str(tmp_path), "--steps", "codebase-map,code-audit,test-gap,docs-draft")
    by = {s["skill"]: s for s in out["steps"]}
    assert [s["skill"] for s in out["steps"]] == ["codebase-map", "code-audit", "test-gap", "docs-draft"]
    assert by["code-audit"]["file"] == "code-audit-2026-11-11.json" and by["code-audit"]["html"] is True
    assert by["code-audit"]["findings"] == {"high": 2, "medium": 0, "low": 1, "info": 0, "open_high": 2}
    assert by["codebase-map"]["verdict"]["tone"] == "warn" and by["codebase-map"]["open"] == ["the cron job"]
    assert by["codebase-map"]["note"] is False
    assert by["test-gap"]["valid"] is False and by["test-gap"]["problems"]
    assert by["docs-draft"]["page"] is None
    assert out["missing"] == ["test-gap", "docs-draft"]
    assert out["bad"] == ["code-audit"]
    assert out["done"] is False


def test_a_page_older_than_since_is_stale(tmp_path: Path) -> None:
    write_chain(tmp_path)
    out = run_json(SCRIPT, "--folder", str(tmp_path), "--steps", "codebase-map,code-audit", "--since", "2026-11-11")
    by = {s["skill"]: s for s in out["steps"]}
    assert by["codebase-map"]["stale"] is True and by["code-audit"]["stale"] is False
    assert out["missing"] == ["codebase-map"]


def test_a_complete_chain_is_done(tmp_path: Path) -> None:
    (tmp_path / "ds-frame-2026-11-11.json").write_text(page("ds-frame", "Frame", "ok"), "utf-8")
    out = run_json(SCRIPT, "--folder", str(tmp_path), "--steps", "ds-frame")
    assert out["done"] is True and out["missing"] == [] and out["bad"] == []


def test_a_missing_folder_is_an_error(tmp_path: Path) -> None:
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--folder", str(tmp_path / "nope"), "--steps", "x"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 2 and "not a folder" in done.stderr


def test_folder_needs_its_steps(tmp_path: Path) -> None:
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--folder", str(tmp_path)], capture_output=True, text=True, check=False
    )
    assert done.returncode == 2 and "--steps is required with --folder" in done.stderr


def test_folder_takes_a_skill_on_records_from_its_run_of_one_step(tmp_path: Path) -> None:
    """codebase-map writes a step record in a run of its own instead of a page, so a chain over the pages folder finds
    that record, the newest one, and counts the step as there."""
    record = json.loads(
        (ROOT / "plugins/software-engineering/skills/codebase-map/references/example-record.json").read_text("utf-8")
    )
    for run_id, ended in (("2026-11-28-0900-codebase-map", "2026-11-28T09:24:00+01:00"),
                          ("2026-11-29-0900-codebase-map", "2026-11-29T09:24:00+01:00")):  # fmt: skip
        folder = tmp_path / "runs" / run_id
        (folder / "records").mkdir(parents=True)
        (folder / "run.json").write_text(json.dumps({"run": run_id}), "utf-8")
        data = {**record, "run": run_id, "ended": ended}
        (folder / "records" / "01-codebase-map.json").write_text(json.dumps(data), "utf-8")
    (tmp_path / "code-audit-2026-11-29.json").write_text(page("code-audit", "Audit", "ok"), "utf-8")
    out = run_json(
        SCRIPT, "--folder", str(tmp_path), "--steps", "codebase-map,code-audit,test-gap", "--since", "2026-11-29"
    )
    mapped = out["steps"][0]
    assert mapped["page"] is None and mapped["valid"] is True and mapped["checked"] is True
    assert Path(mapped["record"]).parent.parent.name == "2026-11-29-0900-codebase-map"
    assert mapped["findings"]["high"] == 1 and mapped["open"] == record["open"]
    assert out["missing"] == ["test-gap"]
    stale = run_json(SCRIPT, "--folder", str(tmp_path), "--steps", "codebase-map", "--since", "2026-11-30")
    assert stale["missing"] == ["codebase-map"]


def test_folder_takes_the_newer_of_an_old_page_and_a_record_of_the_same_skill(tmp_path: Path) -> None:
    """code-audit wrote pages before it moved to records: a page from before the move must not hide today's record,
    and its open items reach the chain from the record's own `open`; a page newer than the record still wins."""
    record = json.loads(
        (ROOT / "plugins/software-engineering/skills/code-audit/references/example-record.json").read_text("utf-8")
    )
    folder = tmp_path / "runs" / "2026-11-29-0900-code-audit"
    (folder / "records").mkdir(parents=True)
    (folder / "run.json").write_text(json.dumps({"run": folder.name}), "utf-8")
    data = {**record, "run": folder.name, "started": "2026-11-29T09:00:00+01:00", "ended": "2026-11-29T09:46:00+01:00"}
    (folder / "records" / "01-code-audit.json").write_text(json.dumps(data), "utf-8")
    (tmp_path / "code-audit-2026-11-20.json").write_text(page("code-audit", "Audit, before the move", "ok"), "utf-8")
    out = run_json(SCRIPT, "--folder", str(tmp_path), "--steps", "code-audit", "--since", "2026-11-29")
    audit = out["steps"][0]
    assert audit["page"] is None and Path(audit["record"]).parent.parent == folder and audit["valid"], audit
    assert audit["findings"]["high"] == 6 and audit["open"] == record["open"] and len(audit["open"]) == 4
    assert out["missing"] == [] and out["bad"] == ["code-audit"]
    (tmp_path / "code-audit-2026-11-30.json").write_text(page("code-audit", "Audit, a page again", "ok"), "utf-8")
    later = run_json(SCRIPT, "--folder", str(tmp_path), "--steps", "code-audit")
    assert later["steps"][0]["file"] == "code-audit-2026-11-30.json" and "record" not in later["steps"][0]


# ---------------------------------------------------------------------------- a run folder's records


def test_run_reads_the_example_run_s_records_against_its_plan() -> None:
    out = run_json(SCRIPT, "--run", str(RUN))
    assert out["run"] == "2026-11-29-1015-architecture-assessment"
    assert [s["skill"] for s in out["steps"]] == [
        "codebase-map",
        "code-audit",
        "dependency-audit",
        "arch-c4",
        "test-gap",
    ]
    audit = out["steps"][1]
    assert (audit["file"], audit["step"], audit["checked"], audit["valid"]) == ("02-code-audit.json", "02", True, True)
    assert audit["date"] == "2026-11-29" and audit["status"] == "done" and audit["verdict"]["tone"] == "bad"
    assert audit["findings"] == {"high": 3, "medium": 1, "low": 1, "info": 0, "open_high": 3}
    assert audit["open"] == [
        "Whether the embedding service retries on its side, which changes how many attempts the worker should make."
    ]
    assert audit["next"]["skill"] == "test-gap"
    assert out["missing"] == ["codebase-map", "dependency-audit", "arch-c4", "test-gap"]
    assert out["bad"] == ["code-audit"] and out["waiting"] == [] and out["done"] is False


def test_run_takes_steps_a_rerun_once_and_waits_on_a_blocked_step(tmp_path: Path) -> None:
    folder = tmp_path / RUN.name
    shutil.copytree(RUN, folder)
    audit = json.loads((folder / "records" / "02-code-audit.json").read_text(encoding="utf-8"))
    audit.update(step="06", status="blocked", verdict={"text": "Blocked on access.", "tone": "warn"})
    (folder / "records" / "06-code-audit.json").write_text(json.dumps(audit), encoding="utf-8")
    broken = {**audit, "step": "03", "skill": "dependency-audit"}
    del broken["cost"]
    (folder / "records" / "03-dependency-audit.json").write_text(json.dumps(broken), encoding="utf-8")
    out = run_json(SCRIPT, "--run", str(folder), "--steps", "code-audit,dependency-audit", "--since", "2026-11-29")
    audit_step, deps = out["steps"]
    assert (audit_step["file"], audit_step["status"], audit_step["stale"]) == ("06-code-audit.json", "blocked", False)
    assert deps["valid"] is False and deps["problems"] == ["record.cost: missing"]
    assert out["missing"] == ["dependency-audit"] and out["waiting"] == ["code-audit"] and out["bad"] == []
    stale = run_json(SCRIPT, "--run", str(folder), "--steps", "code-audit", "--since", "2026-11-30")
    assert stale["steps"][0]["stale"] is True and stale["missing"] == ["code-audit"]


def test_run_without_record_check_beside_it_reads_the_fields_it_needs(tmp_path: Path) -> None:
    """In a workflow skill only render_page.py travels with chain_status.py, so a record is read, not fully checked."""
    copy = tmp_path / "scripts" / "chain_status.py"
    copy.parent.mkdir()
    shutil.copy(SCRIPT, copy)
    folder = tmp_path / RUN.name
    shutil.copytree(RUN, folder)
    out = run_json(copy, "--run", str(folder), "--steps", "code-audit")
    assert (out["steps"][0]["checked"], out["steps"][0]["valid"]) == (False, True)
    record = json.loads((folder / "records" / "02-code-audit.json").read_text(encoding="utf-8"))
    del record["verdict"]
    (folder / "records" / "02-code-audit.json").write_text(json.dumps(record), encoding="utf-8")
    out = run_json(copy, "--run", str(folder), "--steps", "code-audit")
    assert out["steps"][0]["problems"] == ["record.verdict: missing"] and out["missing"] == ["code-audit"]


def test_run_without_a_plan_takes_the_records_in_the_folder_and_needs_run_json(tmp_path: Path) -> None:
    folder = tmp_path / RUN.name
    shutil.copytree(RUN, folder)
    (folder / "records" / "00-plan.json").unlink()
    out = run_json(SCRIPT, "--run", str(folder))
    assert [s["skill"] for s in out["steps"]] == ["code-audit"]
    assert out["steps"][0]["problems"] == [] and out["missing"] == []
    (folder / "run.json").unlink()
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--run", str(folder)], capture_output=True, text=True, check=False
    )
    assert done.returncode == 2 and "not a run folder (no run.json)" in done.stderr
