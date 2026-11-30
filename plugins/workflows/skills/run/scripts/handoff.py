#!/usr/bin/env python3
"""Print the recorded run status, approval and next decision for the runner's final reply. Read-only."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import render_page
from mission_from_plan import EXECUTORS, PROFILE_GATES
from report import LANGUAGES, CannotRead, Refused, Run, language
from run_folder import approved, pending_approvals


def blocking_evidence(run: Run, steps: set[str]) -> str | None:
    """Return the evidence for a planner handoff, even if closing the run on disk failed."""
    # A later record of the same skill can resolve a blocked attempt, as in run_folder.py status.
    latest = {r["skill"]: (name, r) for name, r in run.records}
    for name, record in latest.values():
        if record["status"] == "blocked":
            return f"{name} (blocked)"
    if run.plan and approved(run.plan):
        verdicts = {f"the verdict of {name}": (name, r["verdict"].get("tone", "info")) for name, r in run.records}
        for gate in run.plan["gates"]:
            if gate["after"] not in steps:
                continue
            check = gate["check"]
            if check in verdicts:
                name, tone = verdicts[check]
                if tone == "bad":
                    return f"{name} (bad)"
            if check.startswith(PROFILE_GATES):
                for command, entry in run.gate_entries():
                    if entry["failures"] >= run.gate_limit():
                        return f"gates.json ({command}, {entry['failures']}/{run.gate_limit()})"
    if run.data["status"] == "blocked":
        return "run.json (blocked)"
    return None


def handoff(run: Run, lang: str) -> str:
    """Distinguish the status on disk, the planner's next decision, and the person's publication authority."""

    def words(en: str, sr: str) -> str:
        return sr if lang == "sr" else en

    status = run.data["status"]
    parts = [words(f"Saved run status: {status}.", f"Sačuvani status procesa: {status}.")]
    steps = {r["step"] for _, r in run.records}
    block = None if status == "cancelled" else blocking_evidence(run, steps)
    if block:
        parts.append(
            words(f"{block} — next decision: /workflows:plan.", f"{block} — sledeću odluku donosi /workflows:plan.")
        )
    plan = run.plan or {}
    merge_points = [a for a in plan.get("approvals", []) if a["point"] == "merge"]
    for point in merge_points:
        state = point["status"]
        if state == "pending":
            due = pending_approvals({"approvals": [point]}, steps)[0]["due"]
            if status == "cancelled":
                state = words("pending when cancelled", "čekalo odluku pre otkazivanja")
            elif not due:
                state = words("pending, not yet due", "čeka, još nije na redu")
            elif block:
                state = words("pending, blocked", "čeka, proces je blokiran")
            else:
                state = words("pending, due", "čeka odluku sada")
        parts.append(words(f"Approval point merge: {state}.", f"Tačka odobrenja merge: {state}."))
    if merge_points:
        if any(step["skill"] in EXECUTORS for step in plan["steps"]):
            parts.append(
                words(
                    "You authorize the branch push and PR opening, and you perform the merge.",
                    "Vi odobravate push grane i otvaranje PR-a, a spajanje obavljate vi.",
                )
            )
        else:
            parts.append(words("You perform the merge.", "Spajanje obavljate vi."))
    for _, record in run.records:
        url = record.get("work", {}).get("pull_request")
        if url:
            parts.append(words(f"Recorded PR: {url}", f"Zabeležen PR: {url}"))
    return " ".join(parts)


def design_evidence(run: Run) -> dict[str, object]:
    """The brief and the blueprint retain the source evidence for a design decision."""
    result: dict[str, object] = {}
    if not run.plan or run.plan["template"]["name"] != "new-solution":
        return result
    for name, record in run.records:
        facts = record.get("facts") or {}
        if record["skill"] == "solution-brief":
            result["brief"] = {"record": name, "constraints": facts.get("shared", []), "data": facts.get("data", [])}
        if record["skill"] == "solution-blueprint":
            result["blueprint"] = {
                "record": name,
                "requirements": facts.get("mandatory_requirements", []),
                "findings": record["findings"],
                "decisions": record["decisions"],
            }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--lang", choices=LANGUAGES)
    args = parser.parse_args()
    try:
        run = Run(args.folder, render_page)
        result: dict[str, object] = {
            "handoff": handoff(run, language(run.data, args.lang)),
            "records": [name for name, _ in run.records],
        }
        if design := design_evidence(run):
            result["design"] = design
        print(json.dumps(result, ensure_ascii=False))
    except Refused as exc:
        print(json.dumps({"problems": exc.problems}, ensure_ascii=False))
        return 1
    except (CannotRead, OSError) as exc:
        print(json.dumps({"problems": [str(exc)]}, ensure_ascii=False))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
