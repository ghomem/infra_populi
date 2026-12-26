#!/usr/bin/env python3
"""PreToolUse hook for Bash (HQ 2026-11-20, after batch 16, item 3): a command run by hand on a lab machine goes through
lab_exec.sh, which refuses while another run holds the lab lock. This hook refuses (exit 2, the reason on stderr) any
Bash command whose shell segment runs ssh, scp, sftp or rsync against a lab host without lab_exec.sh. The engine's own
tools (revert_node.sh, test_class.sh, phase3.py, ...) take the lock themselves and run ssh inside, so a command that
calls them is not touched. Anything that cannot be parsed is let through: the hook guards a habit, not a boundary."""
from __future__ import annotations

import json
import re
import sys

LAB_HOST = re.compile(r"(?<![\w.-])(puppet8master(?:-rsync)?|puppet8node(?:-rsync)?|p8lab-[a-z0-9-]+|192\.168\.56\.\d+)(?![\w.-])")
REMOTE = re.compile(r"(?:^|[\s;&|(`])(ssh|scp|sftp|rsync)\s")
SEGMENT = re.compile(r"&&|\|\||[;\n|&]")
# HQ 2026-12-03 ruling 2: a command on a lab host never outlives lab_exec.sh (it would run on outside the lab lock)
DETACH = re.compile(r"(?:^|[;&|(`\n]|\bsudo(?:\s+-\S+)*)\s*(nohup|setsid|systemd-run|disown|screen|tmux|at|batch|"
                    r"start-stop-daemon|daemonize)(?=\s|$)"
                    r"|(?<![&>|<])&(?![&>])\s*(?:$|\n|;|#)", re.M)
# HQ 2026-12-03 ruling 2: node files on the master are written through master_node_file.sh, which validates first
NODES_DIR = "manifests/nodes"
WRITES = re.compile(r">|\b(tee|cp|mv|install|rsync|sed\s+-i|perl\s+-p?i|rm|ln|truncate|dd|ed|ex|vi|vim|nano|cat\s*>)\b")


# A shell comment: '#' at the start of a line or after a blank, to the end of the line. A comment runs nothing, so its
# words never count (HQ 2026-12-25 (3), batch 1's lab check: a page's comment "(at most 20)" was read as `at`).
COMMENT = re.compile(r"(^|[ \t])#[^\n]*", re.M)


def detaches(text: str) -> str | None:
    """The first detaching construct in a command or script, or None. Comments are left out."""
    m = DETACH.search(COMMENT.sub(r"\1", text))
    return (m.group(1) or "&").strip() if m else None


def writes_node_file(command: str) -> bool:
    """A hand command that sends a write into the master's node-file directory (not master_node_file.sh)."""
    return ("lab_exec.sh" in command and NODES_DIR in command and "master_node_file.sh" not in command
            and bool(WRITES.search(command)))


def offending(command: str) -> str | None:
    """The first shell segment that reaches a lab host with ssh/scp/sftp/rsync outside lab_exec.sh, or None."""
    for segment in SEGMENT.split(command):
        if "lab_exec.sh" in segment:
            continue
        if REMOTE.search(" " + segment) and LAB_HOST.search(segment):
            return segment.strip()
    return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    if event.get("tool_name") != "Bash":
        return 0
    command = str((event.get("tool_input") or {}).get("command") or "")
    if writes_node_file(command):
        print("NODE FILE REFUSED (HQ 2026-12-03 ruling 2): node files on the master are written through "
              ".codex_state/tools/master_node_file.sh install <certname> <file>, which validates before it installs.",
              file=sys.stderr)
        return 2
    seg = offending(command)
    if seg is None:
        return 0
    print(f"LAB ACCESS REFUSED (HQ 2026-11-20 item 3): `{seg[:160]}` reaches a lab machine directly. Run it through "
          ".codex_state/tools/lab_exec.sh <host> '<command>' (stdin passes through), which refuses while another run "
          "holds the lab lock.", file=sys.stderr)
    return 2


def cli_detaches(argv: list[str]) -> int:
    """`lab_ssh_guard.py --detaches <command> [<script file>]`: exit 0 and print the construct when one detaches."""
    text = argv[0] + "\n" + (open(argv[1], encoding="utf-8", errors="replace").read() if len(argv) > 1 else "")
    found = detaches(text)
    if found:
        print(found)
        return 0
    return 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--detaches"]:
        sys.exit(cli_detaches(sys.argv[2:]))
    sys.exit(main())
