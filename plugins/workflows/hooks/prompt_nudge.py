#!/usr/bin/env python3
"""Nudge a request that reads as process work toward /workflows:plan. Claude Code runs this as a UserPromptSubmit hook.

Usage, from hooks/hooks.json of the workflows plugin: python3 prompt_nudge.py   # the hook's JSON on stdin

In a git repository, a request that reads as work for a process (a bug or a stack trace, a review of code or of a
change, a monthly review of a platform, documentation, a failed data load, an incident or an alert, exploratory data
analysis, a request for a model or a prediction, a brief, a feature or an epic to plan, a dependency upgrade, an
assessment of a system) gets one line of additional
context telling Claude to propose the planner with its command (ADR 0024). The word lists are English and Serbian;
Serbian is matched in Latin and Cyrillic script, with or without diacritics. A small edit (a typo, one line, a
rename, a comma) gets nothing, and so does a slash command, a request outside a git repository and anything this
script cannot read.

It only adds context: it never blocks a prompt, and it exits 0 on any error of its own, because a hook that exits 2
would block the prompt. Standard library only; reads no file but the hook's input and the folders above the working
folder, looking for `.git`.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

MAX_CHARS = 20000  # enough for a pasted stack trace; the rest of a long paste adds nothing
MAX_DEPTH = 40
# Serbian Cyrillic to Latin, so one word list matches both scripts (diacritics are dropped after this).
CYRILLIC = dict(
    zip(
        "абвгдђежзијклљмнњопрстћуфхцчџш",
        ["a", "b", "v", "g", "d", "dj", "e", "z", "z", "i", "j", "k", "l", "lj", "m", "n", "nj", "o", "p", "r", "s",
         "t", "c", "u", "f", "h", "c", "c", "dz", "s"],
        strict=True,
    )
)  # fmt: skip
WORK = {
    "a bug or a stack trace": [
        r"\bbugs?\b", r"\bbag(a|ovi|ove|u|om)?\b", r"\bstack ?traces?\b", r"\btraceback\b", r"\bstek ?trejs",
        r"\bexceptions?\b", r"\bizuzet", r"\bcrash", r"\bfailing tests?\b", r"\btests? (is |are )?failing\b",
        r"\broot cause\b", r"\bne radi\b", r"\bgresk(a|e|u|om|ama)\b", r"\bpuca\b",
    ],
    "a monthly review of a platform": [
        r"\bmonthly review\b", r"\bmonth (has )?closed\b", r"\bclose (the|this|a) month\b", r"\bmonth-end review\b",
        r"\bmj?esecni pregled\b", r"\bzatvaranje mj?eseca\b", r"\bzatvori(mo)? mj?esec\b",
        r"\bmj?esec (je )?zatvoren\b",
    ],
    "a review of code or of a change": [
        r"\breview", r"\baudit", r"\bpregled", r"\bpogledaj (ovaj |taj )?(kod|repo|pr|izmen)", r"\brevizij",
        r"\brecenzij", r"\bpull request", r"\b(ready|safe|good) to (merge|ship)\b", r"\bsprem(an|na|no) za spajanj",
    ],
    "documentation": [
        r"\bdocument(ation|s)?\b", r"\bdocs\b", r"\breadme\b", r"\brunbook", r"\bdokument", r"\buputstv",
    ],
    "a failed data load": [
        r"\b(load|import|etl|pipeline|job)s? (run )?(has |have )?failed\b", r"\bruns? (has |have )?failed\b",
        r"\bfailed (load|run|job|pipeline)\b", r"\b(punjenje|ucitavanje|uvoz)( podataka)? (je )?(palo|puklo|pao)\b",
        r"\b(palo|puklo) (je )?(nocno |jutarnje )?(punjenje|ucitavanje)\b", r"\bjob (je )?pao\b",
    ],
    "an incident": [
        r"\bincident", r"\boutage", r"\balerts?\b", r"\bpost-?mortem", r"\bispad", r"\balarm",
        r"\b(pao|pala|palo|pada) (je )?(server|servis|sistem|produkcij|baza)",
    ],
    "exploratory data analysis": [
        r"\beda\b", r"\bexploratory\b", r"\beksplorativn", r"\banaliz[aeiu] podataka\b",
    ],
    "a request for a model or a prediction": [
        r"\bpredict", r"\bpredikcij", r"\bpredvid", r"\bchurn\b", r"\bmachine learning\b", r"\bmasinsk[aeio] ucenj",
        r"\bmodel(a|e|u|i)? (for|to predict|za)\b",
    ],
    "a brief": [r"\bbrief\b", r"\bbrif"],
    "a feature or an epic to plan": [
        r"\b(plan|specify|break down|split) (this |the |an? |our |new )*feature", r"\bepics?\b", r"\bisplaniraj",
        r"\bepi(k|ka|ku|kom|ci)\b", r"\bnov[aeu] funkcionalnost",
    ],
    "a dependency upgrade": [
        r"\b(upgrade|update|bump) (all |the |our |its |this repo's |the repo's )*(dependenc|deps\b|packages\b)",
        r"\b(azuriraj|nadogradi|podigni|osvezi)( sve| nase)? (zavisnost|pakete|biblioteke)",
    ],
    "an assessment of a system": [
        r"\bassess", r"\barchitecture\b", r"\btake over\b", r"\btakeover\b", r"\binherit", r"\bproc(j)?en[aeiu]\b",
        r"\barhitektur", r"\bnasledi",
    ],
}  # fmt: skip
SMALL = [
    r"\btypos?\b", r"\bspelling\b", r"\bone[- ]liner?\b", r"\bsingle line\b", r"\bwhitespace\b", r"\bindent",
    r"\bcomma\b", r"\brename\b", r"\bslovn[aeu] gresk", r"\bjedn[aeu] linij", r"\bjedan red\b", r"\bzarez",
    r"\bpreimenuj", r"\bpravopis", r"\btipfeler",
]  # fmt: skip
NOTE = (
    "Process-system nudge from the workflows plugin: this request reads as {kind}. Before working on it yourself, "
    "propose taking it through the process system with `/workflows:plan <the task>` (a plan, the person's yes, then "
    "the runner); if the person declines or it is a small edit, go on as asked."
)


def normal(text: str) -> str:
    """Lower case, Serbian Cyrillic written in Latin, diacritics dropped (č, ć to c; š to s; ž to z; đ to dj)."""
    text = "".join(CYRILLIC.get(c, c) for c in text[:MAX_CHARS].lower()).replace("đ", "dj")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def in_git(folder: Path) -> bool:
    return any((candidate / ".git").exists() for candidate in [folder, *folder.parents][:MAX_DEPTH])


def kind_of(prompt: str) -> str | None:
    """What kind of process work the prompt reads as, or None for a small edit, a command or no work at all."""
    if prompt.lstrip().startswith("/"):
        return None
    text = normal(prompt)
    if any(re.search(p, text) for p in SMALL):
        return None
    for kind, patterns in WORK.items():
        if any(re.search(p, text) for p in patterns):
            return kind
    return None


def respond(event: Any) -> str:
    """The hook's stdout for one event: the JSON with the note, or nothing."""
    if not isinstance(event, dict) or not isinstance(event.get("prompt"), str):
        return ""
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not cwd or not in_git(Path(cwd)):
        return ""
    kind = kind_of(event["prompt"])
    if kind is None:
        return ""
    context = {"hookEventName": "UserPromptSubmit", "additionalContext": NOTE.format(kind=kind)}
    return json.dumps({"hookSpecificOutput": context})


def main() -> int:
    try:
        out = respond(json.loads(sys.stdin.read()))
        if out:
            print(out)
    except Exception:  # never block a prompt: a hook's own error is no reason to stop the person
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
