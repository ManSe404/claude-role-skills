#!/usr/bin/env python3
"""Print the recorded run status, approval and next decision for the runner's final reply. Read-only."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

import render_page
import worktree
from acceptance_test import evidence_kind
from design_handoff import design_markdown, inline
from mission_from_plan import EXECUTORS, PROFILE_GATES
from report import LANGUAGES, SEVERITIES, CannotRead, Json, Refused, Run, _where, language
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


def handoff(run: Run, lang: str, *, markdown: bool = False) -> str:
    """Distinguish the status on disk, the planner's next decision, and the person's publication authority."""

    def words(en: str, sr: str) -> str:
        return sr if lang == "sr" else en

    status = run.data["status"]
    parts = []
    steps = {r["step"] for _, r in run.records}
    block = None if status == "cancelled" else blocking_evidence(run, steps)
    if block:
        parts.append(
            words(
                f"The run is blocked by {block}. /workflows:plan is responsible for preparing a revised plan. "
                "When the planner presents it, you decide whether to approve it.",
                f"Proces blokira {block}. Za pripremu izmenjenog plana sada je zadužen /workflows:plan. "
                "Kad vam planer predstavi plan, vi odlučujete da li ga odobravate.",
            )
        )
    parts.append(words(f"Saved run status: {status}.", f"Sačuvani status procesa: {status}."))
    plan = run.plan or {}
    if status not in ("done", "cancelled") and not block:
        due = [p for p in pending_approvals(plan, steps) if p["due"] and p["point"] != "merge"]
        for approval in due:
            point, after = approval["point"], approval["after"]
            when = words(f" after step {after}", f" posle koraka {after}") if after else ""
            parts.append(
                words(f"Your {point} approval is due now{when}.", f"Sada je potrebno vaše odobrenje {point}{when}.")
            )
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
    executor_plan = any(step["skill"] in EXECUTORS for step in plan.get("steps", []))
    if merge_points and not (markdown and executor_plan):
        if executor_plan:
            parts.append(
                words(
                    "The runner may push the branch and open the PR only after your merge approval. "
                    "You perform the merge.",
                    "Runner može da pošalje granu i otvori PR tek posle vašeg odobrenja na tački merge. "
                    "Spajanje obavljate vi.",
                )
            )
        else:
            parts.append(words("You perform the merge.", "Spajanje obavljate vi."))
    for _, record in run.records:
        url = record.get("work", {}).get("pull_request")
        if url:
            parts.append(words(f"Recorded PR: {url}", f"Zabeležen PR: {url}"))
    message = " ".join(parts)
    if markdown and executor_plan:
        roles = words(
            "**Publication responsibilities**\n\n"
            "- Push the branch — the runner, only after your merge approval.\n"
            "- Open the pull request — the runner, only after your merge approval.\n"
            "- Merge the pull request — you decide and perform the merge.",
            "**Odgovornosti za objavljivanje**\n\n"
            "- Slanje grane — runner, tek posle vašeg odobrenja na tački merge.\n"
            "- Otvaranje PR-a — runner, tek posle vašeg odobrenja na tački merge.\n"
            "- Spajanje PR-a — vi odlučujete i obavljate spajanje.",
        )
        if not merge_points:
            message += " " + words(
                "The saved plan has no merge approval point.", "Sačuvani plan nema tačku odobrenja merge."
            )
        message += "\n\n" + roles
    if markdown and block:
        label = words("Continue with the planner", "Nastavak kod planera")
        argument = json.dumps(str(run.folder), ensure_ascii=False)
        message += f"\n\n**{label}**\n\n    /workflows:plan {argument}"
        source, _, _ = block.partition(" ")
        for name, record in run.records:
            if name == source:
                proposal = next(
                    (
                        inline(f.get("fix"))
                        for f in sorted(record["findings"], key=lambda item: SEVERITIES.index(item["severity"]))
                        if f.get("status") == "open" and f["tag"] == "fact" and inline(f.get("fix"))
                    ),
                    "",
                )
                if proposal:
                    decision = words(
                        "The planner decides how to address this recorded recommendation",
                        "Planer odlučuje kako da reši ovu preporuku iz zapisa",
                    )
                    message += f"\n\n{decision} — {proposal} {linked_file(run.folder / 'records' / name)}"
                break
    return message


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


def linked_file(path: Path) -> str:
    return f"[{inline(path.name)}]({quote(path.as_posix(), safe='/')})"


def recorded_outputs(record: Json, lang: str, link: str, *, document_run: bool) -> tuple[str, list[str]]:
    """Return highlighted artifacts and other output evidenced by the record."""
    facts = record["facts"]
    blocks = [b for b in record["section"]["blocks"] if b["type"] == "code" and b.get("code", "").strip()]
    clauses = []
    declared: set[str] = set()
    for key in ("diagrams", "documents"):
        paths = facts.get(key, [])
        if not isinstance(paths, list):
            continue
        for path in paths:
            if isinstance(path, str) and path:
                declared.add(path)
    named_diagrams = facts.get("diagrams")
    diagram_paths = named_diagrams if isinstance(named_diagrams, list) else []
    diagrams, documents, embedded, feature_drafts = [], [], [], []
    named_documents = facts.get("documents")
    document_paths = named_documents if isinstance(named_documents, list) else []
    for block in blocks:
        path = block.get("where", "")
        code = block["code"].strip()
        if "start" in block:
            continue  # A quoted source excerpt cannot establish authorship of the file.
        fenced_diagram = re.search(r"^`{3,}mermaid\s*$", code, re.MULTILINE | re.IGNORECASE)
        if path in diagram_paths and (
            fenced_diagram
            or re.match(r"^(flowchart|graph|sequenceDiagram|classDiagram|erDiagram|stateDiagram|C4\w*)\b", code)
        ):
            diagrams.append(path or block.get("title") or "Mermaid")
        elif record["skill"] == "feature-spec" and path in document_paths and Path(path).suffix.lower() == ".md":
            feature_drafts.append(path)
        elif path and path in declared and (not document_run or path in document_paths):
            documents.append(path)
        elif fenced_diagram or (path and Path(path).suffix.lower() == ".md" and code.startswith("#")):
            embedded.append(path or block.get("title") or "Mermaid")
    artifact_line = ""
    for paths, en, sr, author in (
        (diagrams, "Drew these diagrams in the record", "U zapisu su nacrtani dijagrami", "arch-c4"),
        (documents, "Wrote these drafts into the record", "U zapisu su napisani nacrti", "docs-draft"),
        (embedded, "Also embedded in the record", "U zapisu se nalaze i", None),
    ):
        if not paths:
            continue
        label = sr if lang == "sr" else en
        names = list(dict.fromkeys(inline(p) for p in paths))
        if document_run and author == record["skill"]:
            preview = ", ".join(names[:3])
            if len(names) > 3:
                preview += f" (+{len(names) - 3})"
            artifact_line = f"**{author}** — {label} ({len(names)}): {preview}. {link}"
        else:
            clauses.append(label + ": " + ", ".join(names) + ".")
    references = sorted(declared.difference(diagrams, documents, feature_drafts))
    if references:
        label = "U zapisu se pominju" if lang == "sr" else "Referenced in the record"
        clauses.append(label + ": " + ", ".join(inline(p) for p in references) + ".")
    criteria = facts.get("criteria")
    if feature_drafts:
        displayed = ", ".join(dict.fromkeys(inline(path) for path in feature_drafts))
        label = "Nacrt u zapisu" if lang == "sr" else "Draft saved in the step record"
        artifact_line = f"**{label}** — {displayed} ({link})."
    if (
        isinstance(criteria, list)
        and criteria
        and all(
            isinstance(c, dict) and isinstance(c.get("criterion"), str) and c["criterion"].strip() for c in criteria
        )
    ):
        counts: Counter[str] = Counter(evidence_kind(c.get("test")) for c in criteria)
        tested = counts["named"]
        if lang == "sr":
            mapping = f"Zapis povezuje {tested}/{len(criteria)} kriterijuma prihvatanja sa imenovanim testom."
        else:
            mapping = f"The record maps {tested}/{len(criteria)} acceptance criteria to a named test."
        for kind, en, sr in (
            ("command", "Declared check commands", "Navedene komande za proveru"),
            ("manual", "Named manual tests", "Imenovani ručni testovi"),
            ("unspecified", "Criteria with unconfirmed test references", "Kriterijumi sa nepotvrđenom vezom do testa"),
        ):
            if count := counts[kind]:
                mapping += f" {sr if lang == 'sr' else en}: {count}."
        if feature_drafts:
            artifact_line += " " + mapping
        else:
            clauses.append(mapping)
    online = facts.get("online")
    if isinstance(online, dict) and isinstance(online.get("done"), bool):
        if online["done"]:
            clauses.append("Onlajn provera je izvršena." if lang == "sr" else "An online check ran.")
        else:
            clauses.append("Provera je bila oflajn." if lang == "sr" else "The check ran offline.")
    return artifact_line, clauses


def checkout_summary(run: Run, repo: Path, lang: str) -> str:
    """Compare the explicitly supplied checkout to the commit on the run, without refreshing the index."""
    where = inline(str(repo))
    unavailable = (
        f"Git nije potvrdio stanje radne kopije {where}." if lang == "sr" else f"Git could not verify checkout {where}."
    )
    try:
        head = worktree.git(repo, "--no-optional-locks", "rev-parse", "--verify", "HEAD")
        state = worktree.git(
            repo,
            "--no-optional-locks",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.quotepath=true",
            "status",
            "--porcelain=v1",
            "--untracked-files=all",
            "--ignore-submodules=none",
        )
    except worktree.Refused:
        return unavailable
    if head.returncode or state.returncode:
        return unavailable
    commit = head.stdout.strip()
    if state.stdout:
        return (
            f"Radna kopija {where} ima lokalne izmene na {commit}."
            if lang == "sr"
            else f"Checkout {where} has local changes at {commit}."
        )
    if commit == run.data.get("commit"):
        return (
            f"Radna kopija {where} je čista na početnom commitu procesa {commit}."
            if lang == "sr"
            else f"Checkout {where} is clean at the run's original commit {commit}."
        )
    return (
        f"Radna kopija {where} je čista na {commit}. Početni commit procesa se ne poklapa ili nije zabeležen."
        if lang == "sr"
        else f"Checkout {where} is clean at {commit}. The original run commit differs or was not recorded."
    )


def markdown_handoff(run: Run, lang: str, repo: Path | None = None) -> str:
    """Put each full verdict, its main supporting evidence and the next decision in a reply ready to send."""
    lines = [handoff(run, lang, markdown=True)]
    if repo is not None:
        lines.append(checkout_summary(run, repo, lang))
    design = design_markdown(design_evidence(run), lang)
    if design:
        lines.append(design)
    for _, record in run.records:
        first = record["facts"].get("first_failure") if record["skill"] == "incident-triage" else None
        if isinstance(first, dict) and inline(first.get("diagnostic")):
            detail = " · ".join(text for key in ("time", "diagnostic", "location") if (text := inline(first.get(key))))
            label = "Prva zabeležena greška" if lang == "sr" else "First logged failure"
            lines.append(f"**{label}** — {detail}")
    step_lines = []
    document_run = bool(run.plan and run.plan["template"]["name"] == "document-repo")
    for name, record in run.records:
        link = linked_file(run.folder / "records" / name)
        parts = [f"- **{record['skill']}** [{record['status']}] {link} — {inline(record['verdict']['text'])}"]
        if design:
            # The blueprint already joins the evidence for conflicts and requirement coverage.
            step_lines.append(parts[0])
            continue
        findings = sorted(record["findings"], key=lambda f: SEVERITIES.index(f["severity"]))
        if findings:
            main = findings[0]
            where = inline(_where(main["where"]))
            guess = (" (pretpostavka)" if lang == "sr" else " (unverified)") if main["tag"] == "guess" else ""
            parts.append(f"{inline(main['title'])}{guess} ({where}): {inline(main['evidence'])}")
            others = [inline(f["title"]) for f in findings[1:] if f["severity"] == "high" and f["tag"] == "fact"]
            if others:
                label = "Drugi nalazi visokog prioriteta" if lang == "sr" else "Other high-priority findings"
                parts.append(label + ": " + " · ".join(others) + ".")
        artifact_line, outputs = recorded_outputs(record, lang, link, document_run=document_run)
        if artifact_line:
            lines.append(artifact_line)
        parts.extend(outputs)
        step_lines.append(" ".join(parts))
    lines.extend(step_lines)
    if run.plan:
        saved = {record["step"] for _, record in run.records}
        remaining = [f"{s['step']} {s['skill']}" for s in run.plan["steps"] if s["step"] not in saved]
        if remaining:
            label = "Bez zapisa koraka" if lang == "sr" else "No saved step record"
            lines.append(label + ": " + ", ".join(remaining) + ".")
    artifacts = [
        linked_file(run.folder / n) for n in ("summary.md", "report.md", "report.html") if (run.folder / n).is_file()
    ]
    if artifacts:
        lines.append(" · ".join(artifacts))
    return "\n\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--lang", choices=LANGUAGES)
    parser.add_argument("--markdown", action="store_true", help="print the final handoff in Markdown")
    parser.add_argument("--repo", type=Path, help="verify this original checkout for a Markdown handoff")
    args = parser.parse_args()
    if args.repo is not None and not args.markdown:
        parser.error("--repo requires --markdown")
    try:
        run = Run(args.folder, render_page)
        lang = language(run.data, args.lang)
        if args.markdown:
            print(markdown_handoff(run, lang, args.repo))
            return 0
        result: dict[str, object] = {
            "handoff": handoff(run, lang),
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
