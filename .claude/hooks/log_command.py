"""Claude Code hook: append each shell command to .claude/logs/commands.jsonl.

Each command gets a "requested" line before it runs, then a "completed" or
"failed" line. Lines for the same command share a tool_use_id. A "requested"
line with no follow-up was denied, interrupted or is still running.

Command output is not logged. Commands are logged as written, so a secret typed
into a command ends up in the log.
"""
import getpass
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

LOG_FILE = Path(__file__).resolve().parents[1] / "logs" / "commands.jsonl"
EVENTS = {
    "PreToolUse": "requested",
    "PostToolUse": "completed",
    "PostToolUseFailure": "failed",
}


def main():
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    command = data.get("tool_input", {}).get("command")
    if command is None:
        return
    event = data.get("hook_event_name")
    entry = {
        "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "event": EVENTS.get(event, event),
        "user": getpass.getuser(),
        "tool": data.get("tool_name"),
        "command": command,
        "cwd": data.get("cwd"),
        "session_id": data.get("session_id"),
        "tool_use_id": data.get("tool_use_id"),
    }
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    line = (json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8", "replace")
    # One append per entry, so parallel commands don't mix their lines.
    fd = os.open(LOG_FILE, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0))
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Exit code 2 makes PreToolUse block the command: no log, no command.
        print(f"Command logging failed: {error}", file=sys.stderr)
        sys.exit(2)
