"""A design decision handoff preserves actual conflicts, proposed resolutions and requirement states."""

from pathlib import Path

from conftest import ROOT, load

SCRIPT: Path = ROOT / "plugins/workflows/skills/run/scripts/design_handoff.py"
formatter = load(SCRIPT)


def test_conflict_keeps_the_disagreement_evidence_and_action() -> None:
    source = {
        "blueprint": {
            "findings": [
                {
                    "title": "Storage choices diverge",
                    "evidence": "A chose an object store. B requires SQL.",
                    "fix": "Agree on one owner.",
                }
            ],
            "requirements": [
                {"requirement": "Signed receipts", "status": "open", "owner": "Operations"},
                {"requirement": "Storage location", "decision": "Two approved regions"},
            ],
        }
    }
    rendered = formatter.design_markdown(source, "en")
    assert "Storage choices diverge" in rendered and "B requires SQL" in rendered and "Agree on one owner" in rendered
    assert rendered.index("Signed receipts — open · Operations") < rendered.index("Storage choices diverge")
    assert "Storage location — Two approved regions" in rendered
    assert "Signed receipts — otvoreno · Operations" in formatter.design_markdown(source, "sr")


def test_empty_or_unjoined_design_cannot_claim_all_conflicts_resolved() -> None:
    assert formatter.design_markdown({}, "en") == ""
    assert formatter.design_markdown({"brief": {"constraints": ["Signed receipts"]}}, "en") == ""
    assert formatter.design_markdown({"blueprint": {"findings": [], "decisions": []}}, "sr") == ""
    output = formatter.design_markdown({"blueprint": {"decisions": [{"chosen": "Privatna mreža"}]}}, "sr")
    assert "Proverene odluke" in output and "Privatna mreža" in output
