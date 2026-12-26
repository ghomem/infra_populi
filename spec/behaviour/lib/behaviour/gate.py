"""The apply gate: a class applied twice on a fresh node applies cleanly and then changes nothing.

One code path for every caller: the runner's own apply modes use `verdict()`, and a harness outside this package calls
the same function through this module's command line, so the two can never differ.

  python3 -m behaviour.gate < runs.json
      runs.json: {"runs": [{"rc": <exit code>, "out": <the run's output>}, {...}], "expected": [<resource ref>, ...]}
      Each `out` is the run's console output followed by one `CHANGED <resource ref>` line per resource Puppet's own
      last-run report marks changed (the runner's CHANGED script prints them). Prints the verdict as JSON; exit 0 when
      green, 1 when not, 2 on bad input.

The rules:
  - run 1 exits 0 or 2 (Puppet's detailed exit codes: 2 = changes applied);
  - neither run logged an `Error:` line (Puppet logs an exec check that timed out as an error, takes the exec as in sync
    and exits 0);
  - every run-2 event is one of the class's expected run-2 events (`*` in an expected ref matches any text); an event is
    a line that reports a change, or a resource the last-run report marks changed that no such line shows (a change
    logged below notice);
  - run 2 exits 0, or exits 2 with at least one event, every one of them expected;
  - first-run convergence (HQ 2026-12-12 ruling 1): an expected ref may name a platform, `<platform>:<Type>[<title>]`.
    It counts only on that platform (`"platform"` in the input). When a run-2 event is allowed only by such a ref, run 3
    must be clean (no event but the unqualified expected refs); the verdict asks for it (`needs_run3`) when the input
    has two runs, and judges it when it has three. On other platforms the ref allows nothing, so run 2 must be clean.
  python3 -m behaviour.gate < runs.json, with "platform": <name> and optionally a third run.
"""

from __future__ import annotations

import json
import re
import sys

# A line that reports a change: any resource notice of the catalog, and the change forms Puppet prints wherever they
# appear (a plugin file outside Stage[main], a Resource API type's "defined '<attr>' as", a scheduled refresh).
EVENT = re.compile(r"Notice: /Stage\[main\]/|Notice: .*changed|Notice: .*created|Notice: .*defined content as"
                   r"|Notice: .*defined '[^']+' as|Notice: .*executed successfully|Notice: .*removed"
                   r"|Info: .*Scheduling refresh of")
ERROR = re.compile(r"^(?:\x1b\[[0-9;]*m)?Error: ", re.M)
CHANGED = "CHANGED "
SILENT = "Run-2 report, changed with no console event (log level below notice): "


ANSI = re.compile(r"\x1b\[[0-9;]*m")
DIFF_BODY = re.compile(r"^[-+ @\\]")


def withhold_diffs(text: str) -> str:
    """The output with each file content diff Puppet printed (`puppet agent -t` shows them) replaced by one line naming
    its length: a diff of a file the class manages may carry what the file holds (a private key), and a record keeps
    the output's tail. A diff is a `--- ` line followed by a `+++ ` line, then its hunks (lines starting with `@`, `+`,
    `-`, a space or a backslash); colour codes are ignored. The notices around it stay."""
    lines = text.split("\n")
    out, i = [], 0
    plain = [ANSI.sub("", line) for line in lines]
    while i < len(lines):
        if plain[i].startswith("--- ") and i + 1 < len(lines) and plain[i + 1].startswith("+++ "):
            j = i + 2
            while j < len(lines) and DIFF_BODY.match(plain[j]):
                j += 1
            out.append(f"[diff of {j - i} lines withheld]")
            i = j
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


def agent_result(rc: int, out: str, err: str = "") -> dict:
    """One run: its exit code (an `AGENT_RC=<n>` line in the output wins), its events and the errors it logged. The
    tail it keeps has every file diff withheld (withhold_diffs)."""
    m = re.search(r"AGENT_RC=(\d+)", out)
    lines = out.splitlines()
    logged = [line.strip() for line in lines if EVENT.search(line) and not line.startswith(CHANGED)]
    changed = [line[len(CHANGED):].strip() for line in lines if line.startswith(CHANGED)]
    # a changed resource whose change no log line shows is an event of its own
    silent = [f"{CHANGED}{ref}" for ref in changed if not any(f"/{ref}/" in l or f"/{ref}:" in l for l in logged)]
    return {"rc": int(m.group(1)) if m else rc, "events": logged + silent,
            "errors": [line.strip()[:300] for line in lines if ERROR.match(line)],
            "tail": withhold_diffs(out + err)[-1500:]}


def _matcher(expected: list[str]):
    refs = [re.compile(".*".join(re.escape(part) for part in ref.split("*"))) for ref in expected if ref]
    return lambda line: any(r.search(line) for r in refs)


# `<platform>:<Type>[...]`: a lowercase platform name, then a resource ref (which starts with a capital letter)
PLATFORM_REF = re.compile(r"^([a-z][a-z0-9_]*):(?=[A-Z])")


def split_expected(expected: list[str], platform: str | None) -> tuple[list[str], list[str]]:
    """(refs allowed everywhere, refs allowed only on this platform, the platform prefix removed)."""
    always, here = [], []
    for ref in expected or []:
        m = PLATFORM_REF.match(ref)
        if not m:
            always.append(ref)
        elif platform and m.group(1) == platform:
            here.append(ref[m.end():])
    return always, here


def verdict(first: dict, second: dict, expected: list[str], platform: str | None = None,
            third: dict | None = None) -> dict:
    """The gate over two runs, or three when run 2 needed first-run convergence (each run from agent_result).
    `reason` names the first rule that failed."""
    always, here = split_expected(expected, platform)
    in_always, in_here = _matcher(always), _matcher(here)
    unexpected = [e for e in second["events"] if not (in_always(e) or in_here(e))]
    hits = len(second["events"]) - len(unexpected)
    converging = [e for e in second["events"] if in_here(e) and not in_always(e)]
    errors = (first.get("errors") or []) + (second.get("errors") or []) + ((third or {}).get("errors") or [])
    reason, needs_run3, run3_unexpected = "", False, []
    if first["rc"] not in (0, 2):
        reason = f"run 1 failed (exit {first['rc']})"
    elif errors:
        reason = "a run logged an error"
    elif unexpected:
        reason = "run 2 still applied changes (not idempotent)"
    elif second["rc"] == 2 and not hits:
        reason = "run 2 exited 2 with no change event; green requires exit 0 (no changes, no failures)"
    elif second["rc"] not in (0, 2):
        reason = f"run 2 exited {second['rc']}; only exit 2 caused solely by expected run-2 events is accepted"
    elif converging and third is None:
        needs_run3 = True
        reason = (f"run 2 changed resources only {platform}'s first-run convergence allows; run 3 must be clean "
                  "and was not made")
    elif converging:
        run3_unexpected = [e for e in third["events"] if not in_always(e)]
        if run3_unexpected:
            reason = "run 3 still applied changes (first-run convergence did not settle)"
        elif third["rc"] == 2 and not third["events"]:
            reason = "run 3 exited 2 with no change event"
        elif third["rc"] not in (0, 2):
            reason = f"run 3 exited {third['rc']}"
    return {"green": not reason, "reason": reason, "errors": errors,
            "unexpected": [SILENT + e[len(CHANGED):] if e.startswith(CHANGED) else e
                           for e in (unexpected or run3_unexpected)],
            "expected_hits": hits, "converging": converging, "needs_run3": needs_run3,
            "run3": None if third is None else {"rc": third["rc"], "events": len(third["events"])}}


def gate(first: dict, second: dict, expected: list[str]) -> bool:
    return verdict(first, second, expected)["green"]


def main() -> int:
    try:
        data = json.load(sys.stdin)
        runs = [agent_result(int(r["rc"]), r["out"]) for r in data["runs"]]
        if len(runs) not in (2, 3):
            raise ValueError(f"two or three runs, not {len(runs)}")
        expected = list(data.get("expected") or [])
        platform = data.get("platform") or None
    except (ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"green": False, "reason": f"bad gate input: {exc}"}))
        return 2
    v = verdict(runs[0], runs[1], expected, platform, runs[2] if len(runs) == 3 else None)
    print(json.dumps(v))
    return 0 if v["green"] else 1


if __name__ == "__main__":
    sys.exit(main())
