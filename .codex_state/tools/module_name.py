#!/usr/bin/env python3
"""The module's name: a loader of the single source, util/module_name.py (HQ 2026-12-26 item 11: the consumer
conversion ships in util/ with what it needs, and the engine keeps importing `module_name` from here). Imported, it
gives util/module_name.py's names; run as a script, it runs that file."""
import runpy
from pathlib import Path

_SOURCE = Path(__file__).resolve().parents[2] / "util" / "module_name.py"

if __name__ == "__main__":
    runpy.run_path(str(_SOURCE), run_name="__main__")
else:
    globals().update({k: v for k, v in runpy.run_path(str(_SOURCE)).items() if not k.startswith("__")})
