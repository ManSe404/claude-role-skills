#!/usr/bin/env python3
"""Copy the shared files into every skill that uses them, or check that the copies match.

Usage: python3 tools/sync_shared.py          # write the copies
       python3 tools/sync_shared.py --check  # exit 1 if a copy is missing or differs

A skill must be self-contained (an installed plugin only has its own folder), so each skill that
draws a page carries its own copy of the renderer, the page format and the fonts, and each skill that
inventories an AI codebase its own ai_inventory.py. shared/ is the single source; a skill takes a
copy when its SKILL.md names the file that marks it (a key of SHARED below).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# A record's section holds page blocks and run.json the merged profile: the schemas they reference, and the page
# format that describes the blocks, travel with the record schema.
RECORD_FILES = {
    "shared/record_check.py": "scripts/record_check.py",
    "shared/record-schema.json": "references/record-schema.json",
    "shared/record-format.md": "references/record-format.md",
    "shared/page-schema.json": "references/page-schema.json",
    "shared/page-format.md": "references/page-format.md",
    "shared/profile-schema.json": "references/profile-schema.json",
}
# The templates of the repository standard travel with their checker, the profile loader with its default and schema.
TEMPLATE_FILES = {
    "shared/doc_check.py": "scripts/doc_check.py",
    **{
        f"shared/templates/{f.name}": f"references/templates/{f.name}"
        for f in sorted((ROOT / "shared" / "templates").glob("*.md"))
    },
}
PROFILE_FILES = {
    "shared/profile.py": "scripts/profile.py",
    "shared/profile-default.toml": "references/profile-default.toml",
    "shared/profile-schema.json": "references/profile-schema.json",
}
# The renderer draws a page with the page format, its schema, the archetypes and the fonts.
RENDER_FILES = {
    "shared/render_page.py": "scripts/render_page.py",
    "shared/page-format.md": "references/page-format.md",
    "shared/page-schema.json": "references/page-schema.json",
    "shared/page-archetypes.json": "references/page-archetypes.json",
    **{f"shared/fonts/{f.name}": f"assets/fonts/{f.name}" for f in sorted((ROOT / "shared" / "fonts").iterdir())},
}
# marker named in SKILL.md -> {shared source: target inside the skill}
SHARED = {
    "render_page.py": RENDER_FILES,
    "scripts/docs_page.py": {
        **RENDER_FILES,
        **{
            f"shared/{name}": f"scripts/{name}"
            for name in (
                "docs_page.py",
                "notebook_model.py",
                "notebook_page.py",
                "notebook_diagrams.py",
                "notebook_markdown.py",
                "notebook_yaml.py",
                "notebook_text.py",
                "notebook-schema.json",
                "notebook_labels.json",
                "notebook.js",
                "notebook.css",
            )
        },
    },
    "ai_inventory.py": {"shared/ai_inventory.py": "scripts/ai_inventory.py"},
    "data_profile.py": {"shared/data_profile.py": "scripts/data_profile.py"},
    "sql_inventory.py": {"shared/sql_inventory.py": "scripts/sql_inventory.py"},
    "measure.py": {"shared/measure.py": "scripts/measure.py"},
    "model_stats.py": {"shared/model_stats.py": "scripts/model_stats.py"},
    "guard.py": {"shared/guard.py": "scripts/guard.py"},
    "record_check.py": RECORD_FILES,
    # The run folder's script checks every record it adds with record_check.py, so the checker and its schemas travel
    # with it. The marker is the script's path, which no other script's reference contains.
    "scripts/run_folder.py": {"shared/run_folder.py": "scripts/run_folder.py", **RECORD_FILES},
    "doc_check.py": TEMPLATE_FILES,
    # The marker is the script's path, because a bare "profile.py" is also found inside "data_profile.py".
    "scripts/profile.py": PROFILE_FILES,
    # The run's worktree helper, the first shared script that writes (git state of its own worktree and branch only).
    # The marker is the script's path, like the profile's, so a name that merely ends in "worktree.py" cannot match.
    "scripts/worktree.py": {"shared/worktree.py": "scripts/worktree.py"},
    # The gate script imports profile.py from beside it for the profile's gate commands, so the loader, its default and
    # its schema travel with it. The marker is the script's path, as for the profile.
    "scripts/gates.py": {"shared/gates.py": "scripts/gates.py", **PROFILE_FILES},
    # The tracker writer imports from beside it record_check.py (the validator of its plan schema), doc_check.py (the
    # task-ticket check, with the templates) and profile.py (the tracker settings), so they travel with it. The marker
    # is the script's path, like the profile's.
    "scripts/tracker.py": {
        "shared/tracker.py": "scripts/tracker.py",
        "shared/work-items-schema.json": "references/work-items-schema.json",
        "shared/record_check.py": "scripts/record_check.py",
        **TEMPLATE_FILES,
        **PROFILE_FILES,
    },
    # The report renderer checks every record with record_check.py and draws the report with render_page.py, both
    # imported from beside it, so the checker, the renderer and their schemas, formats and fonts travel with it. The
    # marker is the script's path, so a name that merely ends in "report.py" cannot match.
    "scripts/report.py": {
        "shared/report.py": "scripts/report.py",
        "shared/report-templates.json": "references/report-templates.json",
        **RENDER_FILES,
        **RECORD_FILES,
    },
    # The process template checker imports record_check.py for its schema check and the plan's check, so the record
    # files travel with it, and so do the templates: their single source is the workflows pack's processes/ folder.
    # The marker is the script's path, as for the profile.
    "scripts/process_check.py": {
        "shared/process_check.py": "scripts/process_check.py",
        "shared/process-schema.json": "references/process-schema.json",
        **RECORD_FILES,
        **{
            f"plugins/workflows/processes/{f.name}": f"references/processes/{f.name}"
            for f in sorted((ROOT / "plugins" / "workflows" / "processes").glob("*.toml"))
        },
    },
    # The mission writer checks the run's files with record_check.py, imported from beside it, so the record files
    # travel with it. The marker is the script's path, as for the profile.
    "scripts/mission_from_plan.py": {"shared/mission_from_plan.py": "scripts/mission_from_plan.py", **RECORD_FILES},
    # The repository layout every document has a place in: docs-draft drafts into it, write-docs writes into it. The
    # marker is its path in a skill, so a mention of the file elsewhere cannot match.
    "references/repo-layout.md": {"shared/repo-layout.md": "references/repo-layout.md"},
    "audit_scan.py": {"shared/audit_scan.py": "scripts/audit_scan.py"},
    "incident_timeline.py": {"shared/incident_timeline.py": "scripts/incident_timeline.py"},
    # The structure measure follows JavaScript path aliases with js_aliases.py, imported from beside it, so it travels
    # with it; codebase-map's own imports.py takes it by naming it.
    "code_graph.py": {"shared/code_graph.py": "scripts/code_graph.py", "shared/js_aliases.py": "scripts/js_aliases.py"},
    "js_aliases.py": {"shared/js_aliases.py": "scripts/js_aliases.py"},
    "containers.py": {"shared/containers.py": "scripts/containers.py"},
    # The entry-point finder imports containers.py from beside it to name each entry's deployable, so it travels with
    # it. The marker is the script's path, as for the profile.
    "scripts/entry_points.py": {
        "shared/entry_points.py": "scripts/entry_points.py",
        "shared/containers.py": "scripts/containers.py",
    },
    # The boundary a change crosses (ADR 0020): the deployable of each path, its contract surfaces and its tests. The
    # marker is the script's path, as for the profile.
    "scripts/boundary.py": {"shared/boundary.py": "scripts/boundary.py"},
    "cloud_inventory.py": {"shared/cloud_inventory.py": "scripts/cloud_inventory.py"},
    "cloud_prices.py": {"shared/cloud_prices.py": "scripts/cloud_prices.py"},
    # Every skill that names references/cloud/ gets all provider files, so adding a provider needs no change here.
    "references/cloud/": {
        f"shared/cloud/{f.name}": f"references/cloud/{f.name}" for f in sorted((ROOT / "shared" / "cloud").iterdir())
    },
}


def copies() -> list[tuple[Path, str, str]]:
    """(skill, source, target) for every copy a skill needs."""
    result = []
    for path in sorted(ROOT.glob("plugins/*/skills/*/SKILL.md")):
        text = path.read_text("utf-8")
        for marker, files in SHARED.items():
            if marker in text:
                result += [(path.parent, source, target) for source, target in files.items()]
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    stale = []
    for skill, source, target in copies():
        content = (ROOT / source).read_bytes()
        dest = skill / target
        if dest.exists() and dest.read_bytes() == content:
            continue
        if args.check:
            stale.append(dest.relative_to(ROOT).as_posix())
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
            print(f"wrote {dest.relative_to(ROOT)}")
    if stale:
        print("out of date, run tools/sync_shared.py:\n  " + "\n  ".join(stale), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
