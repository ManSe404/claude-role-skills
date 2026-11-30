"""Render the decision evidence of a new-solution handoff from its validated records."""

from __future__ import annotations

import html
import re


def inline(value: object) -> str:
    """Keep each recorded field on one Markdown line, as data."""
    if not isinstance(value, str):
        return ""
    return re.sub(r"([\\*`\[\]|])", r"\\\1", html.escape(" ".join(value.split()), quote=False))


def design_markdown(design: dict[str, object], lang: str) -> str:
    blueprint = design.get("blueprint")
    if not isinstance(blueprint, dict):
        return ""
    headings = (
        ("Sukobi u odlukama stručnjaka", "Ostali nalazi", "Proverene odluke", "Obavezni zahtevi", "Sledeći korak")
        if lang == "sr"
        else (
            "Conflicts between specialist decisions",
            "Other findings",
            "Decisions reviewed",
            "Mandatory requirements",
            "Next action",
        )
    )
    conflicts, other, reviewed, requirements, action = headings
    lines: list[str] = []
    entries = blueprint.get("requirements")
    if isinstance(entries, list):
        items = []
        for entry in entries:
            if isinstance(entry, str):
                label = inline(entry)
                if label:
                    items.append("- " + label)
                continue
            if not isinstance(entry, dict) or not (label := inline(entry.get("requirement"))):
                continue
            status = inline(entry.get("status"))
            if lang == "sr":
                status = {"covered": "obuhvaćeno", "partial": "delimično", "open": "otvoreno"}.get(status, status)
            decision = inline(entry.get("decision"))
            owner = inline(entry.get("owner"))
            parts = [v for v in (status, decision if not status else "", owner) if v]
            items.append("- " + label + (" — " + " · ".join(parts) if parts else ""))
        if items:
            lines += [f"**{requirements}**", "", *items, ""]
    findings = blueprint.get("findings", [])
    if findings:
        lines.extend([f"**{conflicts}**", ""])
        for index, finding in enumerate(findings):
            title = inline(finding["title"])
            if index == 3:
                lines.extend(["", f"**{other}**", ""])
            disposition = inline(finding.get("reason") if finding.get("status") == "declined" else finding.get("fix"))
            action_label = ("Razlog" if lang == "sr" else "Reason") if finding.get("status") == "declined" else action
            status = inline(finding.get("status"))
            if status:
                title += f" ({status})"
            details = (
                [inline(finding["evidence"]), f"{action_label} — {disposition}" if disposition else ""]
                if index < 3
                else []
            )
            lines.append("- " + " ".join(part for part in [title, *details] if part))
    else:
        decisions = [inline(decision["chosen"]) for decision in blueprint.get("decisions", [])]
        if decisions:
            lines += [f"**{reviewed}**", "", *[f"- {decision}" for decision in decisions]]
    return "\n".join(lines).strip()
