#!/usr/bin/env python3
"""The OS-family scope HQ ruled for a class (HQ 2026-12-04 ruling 4; single source rules/platform_scope.yml).

A class recorded there runs on `only` and never on `excludes`: no run of its check set may target a node kind of an
excluded family (phase3.py validate), a branch arm taken only on such kinds is out of scope rather than NOT COVERED
(os_branches.py, review_coverage.py), and spot and the approval report show the record.

  platform_scope.py [<class>]    the records (all, or the class's), one line each
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
SCOPE = REPO / ".codex_state" / "rules" / "platform_scope.yml"
ENV = "P8_PLATFORM_SCOPE"  # tests only: another record file
FIELDS = ("class", "only", "excludes", "reason", "ruling", "escalation")


def load(path: Path | None = None) -> dict[str, dict]:
    """class -> its record. A malformed file is an error, never an empty scope."""
    path = path or Path(os.environ.get(ENV) or SCOPE)
    if not path.is_file():
        return {}
    rows = yaml.safe_load(path.read_text()) or []
    out: dict[str, dict] = {}
    for i, r in enumerate(rows):
        missing = [f for f in FIELDS if not isinstance(r, dict) or not str(r.get(f, "")).strip()]
        if missing:
            raise ValueError(f"{path.name} entry {i + 1}: missing {', '.join(missing)}")
        if r["only"] == r["excludes"]:
            raise ValueError(f"{path.name} entry {i + 1} ({r['class']}): only and excludes name the same family")
        out[r["class"]] = r  # a later ruling for the same class is a new entry and replaces the earlier one
    return out


def excluded(cls: str, path: Path | None = None) -> str | None:
    """The OS family the class is ruled never to run on, or None."""
    r = load(path).get(cls)
    return r["excludes"] if r else None


def status(cls: str, path: Path | None = None) -> str:
    r = load(path)[cls]
    return f"out of scope (ruled {r['only']}-only, {r['ruling']}; rules/platform_scope.yml)"


def line(r: dict) -> str:
    reason = " ".join(str(r["reason"]).split())
    return f"{r['class']}: {r['only']}-only, never {r['excludes']} ({r['ruling']}; {r['escalation']}): {reason}"


def main(argv: list[str]) -> int:
    rows = load()
    if argv and argv[0] not in rows:
        print(f"{argv[0]}: no platform scope recorded (it runs on every family its set names)")
        return 0
    for c, r in sorted(rows.items()):
        if not argv or argv[0] == c:
            print(line(r))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
