"""Recognize evidence cited by a planned acceptance criterion. Never run the cited check.

Single source: shared/acceptance_test.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import re
from typing import Literal

Evidence = Literal["named", "command", "manual", "unspecified"]

# A selector in a suite, or a conventional test identifier without a file.
SELECTOR = re.compile(r"[\w./-]+::[^\s`]+|(?:\w+\.)*[A-Z]\w*#\w+|[\w.]+(?:Tests?|Specs?)\.[\w.]+")
TEST_NAME = re.compile(r"(?:test_|spec_)\w+|(?:[Tt]est|[Ss]pec)[A-Z]\w*|\w+_(?:test|spec)")
# A quoted name plus its source also covers descriptive test names and framework-specific identifiers.
LOCATED_NAME = re.compile(r"^(?:(test|case|scenario|slučaj)\s+)?`[^`]+`\s+(?:in|u)\s+`([^`\n]+)`", re.I)
TEST_SOURCE = re.compile(r"(?:^|[/_.-])(?:tests?|specs?|features?)(?:[/_.-]|$)|(?:Test|Spec)s?\.")
MANUAL = re.compile(r"^(?:manual|ručni|rucni)\s+`[^`]+`\s*[—\u2013-]\s*(\S.*?)\s*→\s*(\S.*)$", re.I)
COMMAND_LABEL = re.compile(r"^(?:command|komanda)\s+`[^`\n]+`(?:\s|$)", re.I)
SCRIPT_RESULT = re.compile(
    r"^`[^\s`]+\.(?:py|sh|ps1|js|mjs|rb|pl|bat|cmd)`\s+(?:lists?|prints?|returns?|reports?|exits?|"
    r"prikazuje|ispisuje|vraća)\b",
    re.I,
)
TEST_COMMAND = re.compile(
    r"^(?:(?:uv run |python3? -m )?pytest|(?:go|cargo|dotnet|npm|bun|yarn|pnpm|mvn|gradle) test"
    r"|make (?:test|check)|(?:npx |pnpm exec )?(?:jest|vitest|playwright test))(?=\s|$)"
)


ADMINISTRATIVE = re.compile(
    r"^(?:(?:a|an|the|obtain|receive|record|is|was|has|been|by|owner|written|verbal|successful)\s+)*"
    r"(?:approval|review|sign[ -]?off|approved|signed off|odobrenje|odobreno|potpis|pregled)"
    r"(?:\s+(?:is |was )?(?:received|given|complete[d]?|recorded|obtained))?[.!]?$",
    re.I,
)


def evidence_kind(value: object) -> Evidence:
    """Classify a reference by its positive evidence; unrecognized descriptions stay unconfirmed."""
    if not isinstance(value, str) or not (text := value.strip()):
        return "unspecified"
    manual = MANUAL.match(text)
    if manual:
        return "unspecified" if ADMINISTRATIVE.fullmatch(manual[2].strip()) else "manual"
    if COMMAND_LABEL.match(text) or SCRIPT_RESULT.match(text):
        return "command"
    first = re.match(r"^`([^`]+)`|^([^\s`]+)", text)
    if first is None:
        return "unspecified"
    head = first.group(1) or first.group(2)
    if TEST_COMMAND.match(head if first.group(1) else text):
        return "command"
    location = LOCATED_NAME.match(text)
    if location and (location[1] or TEST_SOURCE.search(location[2])):
        return "named"
    if SELECTOR.fullmatch(head) or TEST_NAME.fullmatch(head):
        return "named"
    return "unspecified"
