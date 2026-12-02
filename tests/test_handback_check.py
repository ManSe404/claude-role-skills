"""Exercise the installed workflows Stop command with fictional run folders and Claude Code JSONL transcripts."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ROOT

PLUGIN = ROOT / "plugins/workflows"
HOOK = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]["Stop"][0]["hooks"][0]
EXAMPLE = ROOT / "tests/data/runs/2026-11-29-1015-architecture-assessment"
PUBLICATION = "Pushed: no. Pull request opened: no. Merged: no."


def assistant(*blocks: object, message_id: str = "answer") -> dict:
    return {"type": "assistant", "message": {"role": "assistant", "id": message_id, "content": list(blocks)}}


def say(text: str) -> dict:
    return {"type": "text", "text": text}


def call(tool: str, **args: str) -> dict:
    return assistant({"type": "tool_use", "id": "call", "name": tool, "input": args}, message_id="tools")


def bash(folder: Path, verb: str = "status") -> dict:
    suffix = " --status done" if verb == "close" else ""
    return call(
        "Bash",
        command=f'python3 "${{CLAUDE_SKILL_DIR}}/scripts/run_folder.py" {verb} {shlex.quote(str(folder))}{suffix}',
    )


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    run = tmp_path / "test runs" / EXAMPLE.name
    shutil.copytree(EXAMPLE, run)
    (run / "summary.md").write_text("Verdict: the sample is ready.")
    return run


def stop(stdin: str, root: Path | None = PLUGIN, *, direct: bool = False) -> str:
    env = os.environ.copy()
    env.pop("CLAUDE_PLUGIN_ROOT", None)
    if root:
        env["CLAUDE_PLUGIN_ROOT"] = str(root)
    command = [sys.executable, str(PLUGIN / "hooks/handback_check.py")] if direct else ["sh", "-c", HOOK["command"]]
    proc = subprocess.run(command, input=stdin, capture_output=True, text=True, env=env, timeout=10)
    assert (proc.returncode, proc.stderr) == (0, "")
    return proc.stdout


def event(cwd: Path, *rows: dict, **fields: object) -> str:
    transcript = cwd / "transcript.jsonl"
    transcript.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return json.dumps({"cwd": str(cwd), "transcript_path": str(transcript), "stop_hook_active": False, **fields})


def reason(stdout: str) -> str:
    data = json.loads(stdout)
    assert data["decision"] == "block"
    ask, lines = data["reason"].split("\n\n", 1)
    # The answer to the block becomes the last message, the only one the person reads: it must be the whole hand-back.
    assert ask.startswith("Only your last message reaches the person, so send the whole hand-back again")
    return lines


def source_reply(folder: Path) -> str:
    return subprocess.check_output(
        [sys.executable, str(PLUGIN / "skills/run/scripts/run_folder.py"), "reply", str(folder)],
        text=True,
        timeout=10,
    ).strip()


def test_no_run_in_this_session(tmp_path: Path, folder: Path) -> None:
    example = f"python3 run_folder.py reply '{folder}'"
    rows = [
        {"type": "user", "message": {"content": f"How do I use {example}?"}},
        call("Skill", skill="workflows:plan", args=str(folder)),
        call("Bash", command=f'echo "{example}"'),
        call("Bash", command="cat <<'EXAMPLE'\n" + example + "\nEXAMPLE"),
        call("Bash", command=f"python3 run_folder.py list {folder}"),
        {**bash(folder), "isSidechain": True},
        {**bash(folder), "sessionId": "another-session"},
        assistant(say(example)),
    ]
    assert stop(event(tmp_path, *rows, session_id="this-session")) == ""


@pytest.mark.parametrize("verb", ["status", "close", "reply"])
def test_complete_reply_is_silent(tmp_path: Path, folder: Path, verb: str) -> None:
    assert stop(event(tmp_path, bash(folder, verb), assistant(say(source_reply(folder))))) == ""


@pytest.mark.parametrize("invoke", ["skill", "slash", "markup", "bash"])
def test_real_invocations_and_latest_text_only(tmp_path: Path, folder: Path, invoke: str) -> None:
    path = str(folder.relative_to(tmp_path))
    rows = {
        "skill": call("Skill", skill="workflows:run", args=path),
        "slash": {"type": "user", "message": {"content": [say(f"/workflows:run {path}")]}},
        "markup": {
            "type": "user",
            "message": {"content": f"<command-name>/workflows:run</command-name>\n<command-args>{path}</command-args>"},
        },
        "bash": call("Bash", command=f'RUN={shlex.quote(path)} && python3 run_folder.py reply "$RUN"'),
    }
    # Earlier assistant prose, thinking, and tool output must not count toward the final text.
    ignored = {"type": "user", "message": {"content": [{"type": "tool_result", "content": PUBLICATION}]}}
    final = assistant({"type": "thinking", "thinking": PUBLICATION}, say(f"See `{folder}/summary.md`."))
    stdout = stop(event(tmp_path, assistant(say(PUBLICATION), message_id="before"), rows[invoke], ignored, final))
    assert reason(stdout) == PUBLICATION


def test_last_named_folder_and_real_artifact_path(tmp_path: Path, folder: Path) -> None:
    other = tmp_path / "older"
    shutil.copytree(folder, other)
    text = f"{PUBLICATION}\n{other}/summary.md\nsummary.md\n{folder}/report.html\n{folder}/summary.md.bak"
    stdout = stop(event(tmp_path, bash(other), bash(folder), assistant(say(text))))
    assert reason(stdout) == f"Summary: `{folder}/summary.md`"


def test_an_unnamed_call_does_not_replace_the_explicit_folder(tmp_path: Path, folder: Path) -> None:
    rows = (
        call("Skill", skill="workflows:run", args=str(folder)),
        call("Bash", command='python3 run_folder.py reply "$UNKNOWN_RUN"'),
        assistant(say(f"See {folder}/summary.md")),
    )
    assert reason(stop(event(tmp_path, *rows))) == PUBLICATION


@pytest.mark.parametrize("verb", ["status", "close", "reply"])
def test_opaque_argument_uses_only_the_corresponding_result(tmp_path: Path, folder: Path, verb: str) -> None:
    earlier = tmp_path / "other run"
    shutil.copytree(folder, earlier)
    outputs = {
        "status": json.dumps({"ok": True, "run": folder.name, "folder": str(folder)}),
        "close": json.dumps({"ok": True, "run": folder.name, "run_json": str(folder / "run.json")}),
        "reply": source_reply(folder),
    }
    tool = call("Bash", command=f'python3 run_folder.py {verb} "$UNKNOWN_RUN"')
    content = {"type": "tool_result", "tool_use_id": "call", "content": [say(outputs[verb])]}
    final = assistant(say(PUBLICATION))
    for tool_id, expected in (("other", earlier), ("call", folder)):
        receipt = {"type": "user", "message": {"content": [{**content, "tool_use_id": tool_id}]}}
        result = reason(stop(event(tmp_path, bash(earlier), tool, receipt, final)))
        assert result == f"Summary: `{expected / 'summary.md'}`"


@pytest.mark.parametrize("words", ["No push or PR.", "No merge or pull request.", "Nothing pushed or merged."])
def test_every_publication_outcome_is_required(tmp_path: Path, folder: Path, words: str) -> None:
    stdout = stop(event(tmp_path, bash(folder), assistant(say(f"{words} See {folder}/summary.md"))))
    assert reason(stdout) == PUBLICATION


def test_translated_publication_and_file_link(tmp_path: Path, folder: Path) -> None:
    reply = f"Ništa nije pušovano, PR nije otvoren i ništa nije spojeno. [Izveštaj]({(folder / 'summary.md').as_uri()})"
    assert stop(event(tmp_path, bash(folder), assistant(say(reply)))) == ""


@pytest.mark.parametrize("name", ["summary.md", "report.md", "report.html"])
def test_relative_report_and_split_final_message(tmp_path: Path, folder: Path, name: str) -> None:
    (folder / name).touch()
    link = (folder / name).relative_to(tmp_path).as_posix().replace(" ", "%20")
    rows = (
        bash(folder),
        assistant(say("Nothing pushed, no PR opened, no merge.")),
        assistant(say(f"[Read it]({link}).")),
    )
    assert stop(event(tmp_path, *rows)) == ""


def test_missing_summary_requires_write_even_if_report_linked(tmp_path: Path, folder: Path) -> None:
    (folder / "summary.md").unlink()
    (folder / "report.md").touch()
    result = reason(stop(event(tmp_path, bash(folder), assistant(say(f"{PUBLICATION}\n{folder}/report.md")))))
    assert "Write tool" in result and "from the verdict" in result
    assert result.endswith(source_reply(folder).splitlines()[-1])


def test_blocked_step_outside_records(tmp_path: Path, folder: Path) -> None:
    run = folder / "run.json"
    run.write_text(
        json.dumps(
            {**json.loads(run.read_text()), "status": "blocked", "blocked_reason": "Step 03 gate: missing sample."}
        )
    )
    text = f"{PUBLICATION}\n{folder}/summary.md"
    canonical = source_reply(folder).split("\n\n")
    assert reason(stop(event(tmp_path, bash(folder), assistant(say(text + "\nStep 02 failed."))))) == "\n\n".join(
        canonical[:2]
    )
    assert stop(event(tmp_path, bash(folder), assistant(say(text + "\nStep 03 needs your sample.")))) == ""


def test_unregistered_blocked_step(tmp_path: Path, folder: Path) -> None:
    step = folder / "records/02-code-audit.json"
    step.write_text(json.dumps({**json.loads(step.read_text()), "step": "03", "status": "blocked"}))
    step.rename(folder / "records/03-code-audit.json")
    run = folder / "run.json"
    run.write_text(json.dumps({**json.loads(run.read_text()), "records": ["00-plan.json"]}))
    text = f"{PUBLICATION}\n{folder}/summary.md"
    canonical = source_reply(folder).split("\n\n")
    assert canonical[0].startswith("Blocked: Step 03 (code-audit)")
    assert reason(stop(event(tmp_path, bash(folder), assistant(say(text))))) == "\n\n".join(canonical[:2])
    assert stop(event(tmp_path, bash(folder), assistant(say(text + "\nBlocked on code-audit.")))) == ""


def test_only_due_approvals_require_a_decision(tmp_path: Path, folder: Path) -> None:
    path = folder / "records/00-plan.json"
    plan = json.loads(path.read_text())
    plan["approvals"] += [
        {"point": "merge", "status": "pending", "note": "After step 02 accept the reviewed change."},
        {"point": "scope", "status": "pending", "note": "After step 05 agree on the follow-up."},
    ]
    path.write_text(json.dumps(plan))
    text = f"No push, no PR, no merge.\n{folder}/summary.md"
    expected = "### Waiting for your approval\n\n- merge: After step 02 accept the reviewed change."
    assert expected in source_reply(folder)
    assert reason(stop(event(tmp_path, bash(folder), assistant(say(text))))) == expected
    assert stop(event(tmp_path, bash(folder), assistant(say(text + "\nPlease approve the merge.")))) == ""
    assert reason(stop(event(tmp_path, bash(folder), assistant(say(text + " Scope approval can wait."))))) == expected


def test_one_correction_and_fail_open(tmp_path: Path, folder: Path) -> None:
    rows = (bash(folder), assistant(say("Done.")))
    assert stop(event(tmp_path, *rows, stop_hook_active=True)) == ""
    assert stop(event(tmp_path, *rows, last_assistant_message="Later reply.")) == ""
    data = event(tmp_path, *rows)
    # Name the run without Bash so this specifically exercises a missing run_folder.py.
    by_skill = event(tmp_path, call("Skill", skill="workflows:run", args=str(folder)), rows[-1])
    assert stop(by_skill, tmp_path, direct=True) == ""
    assert stop(data, tmp_path) == stop(data, None) == ""
    assert HOOK["type"] == "command" and HOOK["timeout"] == 10
    (tmp_path / "transcript.jsonl").write_text("bad transcript JSON")
    assert stop(data) == ""
    (tmp_path / "transcript.jsonl").unlink()
    assert stop(data) == ""
    assert stop("bad stdin") == ""
    assert stop(event(tmp_path, bash(tmp_path / "absent run"), assistant(say("Done.")))) == ""
