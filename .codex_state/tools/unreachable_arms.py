#!/usr/bin/env python3
"""Branch arms recorded unreachable (HQ 2026-12-09 (2) ruling 2; single source rules/unreachable_arms.yml).

An entry names a class, the arm's path and lines, the reason, its Phase 5 backlog row and the ruling. os_branches.py
gives a recorded arm the status "recorded unreachable (...)" only when no lab node kind takes it, and review_coverage.py
founds the entry `unreachable` on that status alone.

  unreachable_arms.py [<class>]    the records (all, or the class's), one line each
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / ".codex_state" / "rules" / "unreachable_arms.yml"
BACKLOG = REPO / ".codex_state" / "rules" / "phase5_backlog.md"
ENV = "P8_UNREACHABLE_ARMS"  # tests only: another record file
FIELDS = ("class", "path", "lines", "reason", "backlog_row", "ruling")


def load(path: Path | None = None, backlog: Path | None = None) -> list[dict]:
    """The entries. A malformed file, or a backlog row that does not exist, is an error, never an empty record."""
    path = path or Path(os.environ.get(ENV) or RECORD)
    if not path.is_file():
        return []
    rows = yaml.safe_load(path.read_text()) or []
    text = (backlog or BACKLOG).read_text() if (backlog or BACKLOG).is_file() else ""
    for i, r in enumerate(rows):
        missing = [f for f in FIELDS if not isinstance(r, dict) or not str(r.get(f, "")).strip()]
        if missing:
            raise ValueError(f"{path.name} entry {i + 1}: missing {', '.join(missing)}")
        if not re.fullmatch(r"\d+-\d+", str(r["lines"])):
            raise ValueError(f"{path.name} entry {i + 1} ({r['class']}): lines is <first>-<last>, as os_branches keys arms")
        if not re.search(rf"^\| {int(r['backlog_row'])} \|", text, re.M):
            raise ValueError(f"{path.name} entry {i + 1} ({r['class']}): Phase 5 backlog row {r['backlog_row']} does not exist")
    return rows


def find(cls: str, path: str, lines: str, record: Path | None = None) -> dict | None:
    return next((r for r in load(record) if r["class"] == cls and r["path"] == path and str(r["lines"]) == lines), None)


def status(r: dict) -> str:
    return (f"recorded unreachable ({r['ruling']}; Phase 5 backlog row {r['backlog_row']}; "
            "rules/unreachable_arms.yml)")


def line(r: dict) -> str:
    return f"{r['class']} {r['path']}:{r['lines']}: {' '.join(str(r['reason']).split())} ({status(r)})"


def main(argv: list[str]) -> int:
    for r in load():
        if not argv or argv[0] == r["class"]:
            print(line(r))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
