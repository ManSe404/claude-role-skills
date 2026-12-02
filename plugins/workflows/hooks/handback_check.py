#!/usr/bin/env python3
"""Claude Code Stop hook. Check the last reply against the last run named in this session (ADR 0029)."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Iterator
from contextlib import suppress
from pathlib import Path
from typing import TypedDict
from urllib.parse import unquote


class Approval(TypedDict):
    point: str
    due: bool
    note: str


class Status(TypedDict):
    reply: str
    handoff: dict[str, str]
    approvals: list[Approval]
    status: str


# Only the last message reaches the person (and an eval's judge), so the answer to a block replaces the hand-back:
# asked for the missing lines alone, the runner sent those lines alone and lost the rest.
ASK = (
    "Only your last message reaches the person, so send the whole hand-back again as one message: your answer from "
    "the records, the summary's path and what waits for the person, with these lines in it unchanged:"
)


def bash_folders(command: str, cwd: Path) -> Iterator[Path | None]:
    """Read direct runner calls with the installed guard's shell-word parser. Never execute transcript commands."""
    from guard import command_name, expand, pipelines_of, resolve, tokens, without_heredocs

    if "run_folder.py" not in command:
        return
    shell, _ = without_heredocs(command)
    env = {k: os.environ[k] for k in ("HOME", "CLAUDE_PAGES_DIR") if k in os.environ}
    for pipeline in pipelines_of(tokens(shell) or [], cwd):
        for words, here in pipeline:
            if len(words) == 1 and re.fullmatch(r"[A-Za-z_]\w*=.*", words[0]):
                key, _, value = words[0].partition("=")
                env[key] = expand(value, env)
            name, args = command_name(words)
            if re.fullmatch(r"python(?:3(?:\.\d+)?)?", name) and args:
                name, args = Path(expand(args[0], env)).name, args[1:]
            if name != "run_folder.py" or len(args) < 2 or args[0] not in ("status", "close", "reply"):
                continue
            yield resolve(args[1], here, env)


def skill_folder(args: str, cwd: Path) -> Path | None:
    # The runner takes one folder. Skill arguments can also arrive as an unquoted path containing spaces.
    args = args.strip()
    if not args:
        return None
    if args.startswith(("'", '"')):
        (args,) = shlex.split(args)
    return (cwd / Path(args).expanduser()).resolve()


def run_arguments(prompt: str) -> str | None:
    """Claude records slash commands as plain input or with command-name and command-args tags."""
    if prompt.startswith(("<command-name>", "<command-message>")):
        if "<command-name>/workflows:run</command-name>" in prompt:
            args = re.search(r"<command-args>(.*?)</command-args>", prompt, re.S)
            return args[1] if args else ""
    elif match := re.fullmatch(r"/workflows:run(?:[ \t]+(.+))?", prompt):
        return match[1] or ""
    return None


def result_folder(output: str) -> Path | None:
    """An opaque shell argument can still have an explicit path in its own status, close or reply output."""
    if output.lstrip().startswith("{"):
        with suppress(ValueError):
            data = json.loads(output)
            if isinstance(data, dict) and data.get("ok"):
                if data.get("folder"):
                    path = Path(data["folder"])
                elif data.get("run_json"):
                    path = Path(data["run_json"]).parent
                else:
                    return None
                if path.is_absolute() and path.name == data.get("run"):
                    return path.resolve()
    elif match := re.search(r"^Summary: `(/[^\n]+/summary\.md)`\s*\Z", output, re.M):
        return Path(match[1]).parent.resolve()
    return None


def session(transcript: Path, cwd: Path, session_id: str | None) -> tuple[Path | None, str]:
    folder = None
    reply = ""
    last_id = None
    awaiting_result = None
    with transcript.open(encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line)
            if row.get("isSidechain") or (session_id and row.get("sessionId", session_id) != session_id):
                continue
            if row.get("type") not in ("user", "assistant"):
                continue
            message = row["message"]
            content = message["content"]
            blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
            here = Path(row.get("cwd") or cwd)
            if row["type"] == "user":
                for block in blocks:
                    if (
                        block["type"] == "tool_result"
                        and awaiting_result
                        and block.get("tool_use_id") == awaiting_result
                    ):
                        awaiting_result = None
                        if not block.get("is_error"):
                            output = block["content"]
                            if isinstance(output, list):
                                output = "\n".join(part["text"] for part in output if part.get("type") == "text")
                            folder = result_folder(output) or folder
                    elif block["type"] == "text" and (args := run_arguments(block["text"].strip())) is not None:
                        awaiting_result = None
                        folder = skill_folder(args, here) or folder
                continue
            # Claude can emit one assistant message as several JSONL rows with the same message id.
            if not message.get("id") or message["id"] != last_id:
                reply = ""
            last_id = message.get("id")
            for block in blocks:
                if block["type"] == "text":
                    reply += ("\n" if reply else "") + block["text"]
                if block["type"] != "tool_use":
                    continue
                tool = block["input"]
                if not isinstance(tool, dict):
                    continue
                if block["name"] == "Skill" and tool.get("skill") in ("workflows:run", "run"):
                    awaiting_result = None
                    folder = skill_folder(tool.get("args", ""), here) or folder
                elif block["name"] == "Bash":
                    for candidate in bash_folders(tool["command"], here):
                        awaiting_result = block.get("id") if candidate is None else None
                        folder = candidate or folder
    return folder, reply


def mentions_artifact(text: str, path: Path, cwd: Path) -> bool:
    if not path.is_file():
        return False
    # An absolute path or a reference relative to the session cwd, including Markdown link destinations.
    names = [str(path), os.path.relpath(path, cwd), unquote(path.as_uri())]
    if path.is_relative_to(Path.home()):
        names.append(f"~/{path.relative_to(Path.home())}")
    for name in names:
        if re.search(r"(?<![\w./~-])(?:\./)?" + re.escape(name) + r"(?=$|[\s`'\")\]>,;:!?]|\.(?!\w))", text):
            return True
    return False


def mentions_blocker(text: str, blocker: str) -> bool:
    for line in blocker.splitlines():
        if line.casefold() in text.casefold():
            continue
        step = re.search(r"\bstep\s+(\d+)\b(?:\s+\(([^)]+)\))?", line, re.I)
        if not step:
            return False
        if re.search(rf"\b(?:step|korak)\s+0*{int(step[1])}\b", text, re.I):
            continue
        if not step[2] or not re.search(rf"(?<![\w-]){re.escape(step[2])}(?![\w-])", text, re.I):
            return False
    return True


def corrections(state: Status, text: str, folder: Path, cwd: Path) -> list[str]:
    handoff = state["handoff"]
    canonical = state["reply"]
    missing = []
    publication = handoff["publication"]
    words = (
        r"(?<![\w/-])(?:push(?:ed|es|ing)?|(?:push|puš)ovan\w*|gurnut\w*)\b(?![/.-]\w)",
        r"(?<![\w/-])(?:pull[ -]requests?|prs?|zahtev za spajanje)\b(?![/.-]\w)",
        r"(?<![\w/-])(?:merg(?:e[ds]?|ing)|mergeovan\w*|merdžovan\w*|spojen\w*)\b(?![/.-]\w)",
    )
    if publication not in text and not all(re.search(pattern, text, re.I) for pattern in words):
        missing.append(publication)
    summary = folder / "summary.md"
    summary_exists = summary.is_file()
    if not summary_exists:
        missing.append("Use the Write tool to write summary.md from the verdict, then give its path.")
    if not summary_exists or not any(
        mentions_artifact(unquote(text), folder / name, cwd) for name in ("summary.md", "report.md", "report.html")
    ):
        missing.append(canonical.rsplit("\n", 1)[-1])
    if (blocker := handoff.get("blocker")) and not mentions_blocker(text, blocker):
        missing.append(canonical.split("\n\n" + handoff["decision"], 1)[0])
    approvals = []
    for approval in state["approvals"]:
        if not approval["due"] or state["status"] in ("cancelled", "done"):
            continue
        point = approval["point"]
        bullet = f"- {point}: {approval['note']}"
        if bullet in text or any(
            re.search(rf"\b{re.escape(point)}\b", line, re.I)
            and re.search(
                r"\b(?:approv\w*|await\w*|waiting|pending|confirm\w*|decision|next|your yes|odobr\w*)\b", line, re.I
            )
            for line in re.split(r"[.!?\n]", text)
        ):
            continue
        approvals.append(bullet)
    if approvals:
        missing.append("### Waiting for your approval\n\n" + "\n".join(approvals))
    return missing


def main() -> None:
    event = json.load(sys.stdin)
    if event.get("stop_hook_active", False):
        return
    root = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parents[1])
    scripts = root / "skills/run/scripts"
    sys.path.insert(0, str(scripts))
    cwd = Path(event["cwd"]).resolve()
    folder, text = session(Path(event["transcript_path"]).expanduser(), cwd, event.get("session_id"))
    if folder is None or not text or event.get("last_assistant_message", text).strip() != text.strip():
        return  # the transcript may not have flushed the final message yet
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(scripts / "run_folder.py"), "status", str(folder)],
        capture_output=True,
        encoding="utf-8",
        check=True,
        timeout=5,
    )
    missing = corrections(json.loads(result.stdout), text, folder, cwd)
    if missing:
        print(json.dumps({"decision": "block", "reason": ASK + "\n\n" + "\n\n".join(missing)}))


if __name__ == "__main__":
    # A missing helper, an unreadable transcript or any other hook error lets the session stop.
    with suppress(Exception):
        main()
