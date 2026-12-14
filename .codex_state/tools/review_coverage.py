#!/usr/bin/env python3
"""Item-by-item coverage in a review (HQ 2026-12-03 ruling 5).

The review's coverage step judges two lists the engine hands the reviewer: the class's OS-conditional branches
(os_branches.py) and the parameters each run sets (variant_params.py). Until this ruling the reviewer judged them as a
whole, in prose: node_base passed on 2026-11-30 and failed on 2026-12-02 with the same set, tool and instructions, and
nothing in either verdict said which item the two judged differently. Now the verdict records, for every item on both
lists, what shows its effect or names it, and a coverage FAIL names the item:

  {"check": "<check id>", "observes": "<what it observes of this item>"}
        a check of the set shows the item's effect. For a parameter, a check of the run that sets it; for a branch, a
        check of a run whose node kind takes the arm.
  {"row": "<outcome>"}             an open (`uncovered`) row of the set names the item; its outcome text, exactly.
  {"production_unset": true}       a parameter no production node statement sets (the tool's count is 0): the
                                   accepted-gap rule's ground (HQ 2026-11-23 ruling 1c), pending its row or Salatiel's
                                   acceptance list (HQ 2026-12-03 ruling 4).
  {"class_default": true}          a parameter the run sets to the class's literal default: nothing differs.
  {"deferred": true}               a branch of a deferred set (the set runs nothing).
  {"platform_scope": true}         a branch arm taken only on an OS family HQ ruled the class never runs on
                                   (rules/platform_scope.yml, HQ 2026-12-04 ruling 4; the tool's status says so).
  {"not_on_platform": true}        on a review with --platform, an arm taken only on node kinds the platform does not
                                   map, or a parameter of a run it does not map (HQ 2026-12-02 ruling 4: not run there,
                                   never a pass; the platform whose kinds take it judges it; the tool's status says so).
  {"unreachable": true}            an arm recorded unreachable (rules/unreachable_arms.yml, HQ 2026-12-09 (2) ruling 2;
                                   no lab node kind takes it, and its Phase 5 backlog row exists; the tool's status says
                                   so).
  {"gap": "<why>"}                 nothing shows it or names it: a coverage gap. The verdict FAILs and names the item.

  review_coverage.py template <class> [--platform <name>]   the coverage file to fill: every item, with the tool's
                                                            status and leads, each entry still empty
  review_coverage.py verdict <class> --coverage FILE
                                                            the static coverage review (HQ 2026-12-03 (2) ruling 4:
                                                            the reviewer's `<class> --coverage` form): judges the
                                                            committed set without running anything and persists the
                                                            item list and the coverage verdict in
                                                            .codex_state/checks/coverage/<class>/<UTC>.json; each gap
                                                            is routed: a production-set parameter to ruling 4's queue,
                                                            a parameter production does not set to the acceptance
                                                            list, anything else to HQ. It does not replace a --phase3
                                                            review.
  review_coverage.py table                                  the latest static review of every set: verdict, items,
                                                            gaps and where each goes
  review_coverage.py compare <class> [<review> <review>] [--platform <name>]
                                                            two reviews of the class, item by item (default: its last
                                                            two); a review from before this ruling has no items

Items are keyed `branch <path>:<first>-<last>` (an arm's lines) and `param <run> <name>`. Only names are printed,
never a parameter's value.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

KINDS = ("check", "row", "production_unset", "class_default", "deferred", "platform_scope", "not_on_platform",
         "unreachable", "gap")
MIN_TEXT = 15


def branch_key(row: dict) -> str:
    return f"branch {row['path']}:{row['lines']}"


def param_key(row: dict) -> str:
    return f"param {row['run']} {row['param']}"


def items(cls: str, data: dict, platform: str | None = None) -> dict[str, dict]:
    """Every item on the two lists, keyed, with what the tools read of it."""
    import nodes  # noqa: PLC0415
    import os_branches  # noqa: PLC0415
    import phase3  # noqa: PLC0415
    import variant_params as vparams  # noqa: PLC0415
    raw = phase3.raw_set(cls)
    pmap = nodes.platform_map(nodes.load(), platform, cls)
    runs = os_branches.set_runs(raw, pmap) if "deferred" not in raw else {}
    out: dict[str, dict] = {}
    for r in os_branches.coverage(cls, raw, pmap):
        out[branch_key(r)] = {"list": "branch", "arm": r["arm"][:110], "taken_on": r["taken_on"],
                              "status": r["status"], "leads": r["by"]}
    for r in vparams.coverage(cls, raw):
        status = r["status"]
        if pmap is not None and r["run"] in runs and runs[r["run"]] is None:  # a run this platform does not map
            status = (f"{os_branches.NOT_ON_PLATFORM} (the {r['run']} run's node kind is not mapped here; HQ 2026-12-02 "
                      "ruling 4: judged on the platform whose kinds run it)")
        out[param_key(r)] = {"list": "param", "run": r["run"], "param": r["param"], "production": r["production"],
                             "status": status, "leads": [f"{b['judged']}: {b['check']}" for b in r["by"]]}
    return out


def template(cls: str, data: dict, platform: str | None = None) -> dict:
    return {k: {"tool": v, "entry": {}} for k, v in items(cls, data, platform).items()}


def _run_kinds(data: dict, platform: str | None) -> dict:
    import nodes  # noqa: PLC0415
    import os_branches  # noqa: PLC0415
    return os_branches.set_runs(data, nodes.platform_map(nodes.load(), platform, data.get("class")))


def check(cls: str, data: dict, entries: dict, platform: str | None = None) -> tuple[list[str], list[dict], list[str]]:
    """(problems, the record's coverage list, the gap items). A problem is a malformed or unfounded entry: the verdict
    refuses the file, it does not FAIL on it."""
    listed = items(cls, data, platform)
    checks = {c["id"]: c for c in data.get("checks") or []}
    open_rows = {r.get("outcome", "") for r in data.get("outcomes") or [] if "uncovered" in r}
    runs = _run_kinds(data, platform) if "deferred" not in data else {}
    problems, record, gaps = [], [], []
    for k in sorted(set(entries) - set(listed)):
        problems.append(f"{k}: not an item of {cls}'s lists (the set or the tools changed since the template?)")
    for key, tool in listed.items():
        raw = entries.get(key)
        entry = raw.get("entry", raw) if isinstance(raw, dict) else None
        if not isinstance(entry, dict) or len([k for k in KINDS if k in entry]) != 1:
            problems.append(f"{key}: needs exactly one of {', '.join(KINDS)}")
            continue
        kind = next(k for k in KINDS if k in entry)
        if kind == "check":
            c = checks.get(entry["check"])
            if c is None:
                problems.append(f"{key}: no check {entry['check']!r} in the set")
            elif len(str(entry.get("observes", "")).strip()) < MIN_TEXT:
                problems.append(f"{key}: a check entry says what it observes of the item (observes, >= {MIN_TEXT} "
                                "characters)")
            elif tool["list"] == "param" and c.get("variant", "base") != tool["run"]:
                problems.append(f"{key}: check {c['id']} belongs to the {c.get('variant', 'base')} run, not to the "
                                f"{tool['run']} run that sets the parameter")
            elif tool["list"] == "branch" and runs.get(c.get("variant", "base")) not in tool["taken_on"]:
                problems.append(f"{key}: check {c['id']} runs on {runs.get(c.get('variant', 'base'))}, which does not "
                                f"take the arm (taken on: {', '.join(tool['taken_on']) or 'none'})")
        elif kind == "row" and entry["row"] not in open_rows:
            problems.append(f"{key}: no open (`uncovered`) row with that outcome text")
        elif kind == "production_unset" and (tool["list"] != "param" or str(tool["production"]) != "0"):
            problems.append(f"{key}: production_unset needs a parameter whose production count is 0 "
                            f"(it is {tool.get('production', 'not a parameter')})")
        elif kind == "class_default" and tool["status"] != "the class default":
            problems.append(f"{key}: class_default needs the tool's status `the class default` (it is {tool['status']})")
        elif kind == "deferred" and not str(tool["status"]).startswith("deferred set"):
            problems.append(f"{key}: deferred only for a deferred set's branches")
        elif kind == "platform_scope" and not str(tool["status"]).startswith("out of scope (ruled"):
            problems.append(f"{key}: platform_scope only for an arm the tool reports out of scope (rules/platform_scope.yml); "
                            f"its status is {tool['status']}")
        elif kind == "not_on_platform" and not str(tool["status"]).startswith("not run on this platform"):
            problems.append(f"{key}: not_on_platform only for an item the tool reports not run on this platform (a run "
                            f"or arm whose node kind the review's --platform does not map); its status is {tool['status']}")
        elif kind == "unreachable" and not str(tool["status"]).startswith("recorded unreachable"):
            problems.append(f"{key}: unreachable only for an arm the tool reports recorded unreachable "
                            f"(rules/unreachable_arms.yml); its status is {tool['status']}")
        elif kind == "gap" and len(str(entry["gap"]).strip()) < MIN_TEXT:
            problems.append(f"{key}: a gap says why (>= {MIN_TEXT} characters)")
        record.append({"item": key, "tool_status": tool["status"], "entry": entry})
        if kind == "gap":
            gaps.append(key)
    return problems, record, gaps


def describe(entry: dict | None) -> str:
    if not entry:
        return "(no entry)"
    kind = next((k for k in KINDS if k in entry), None)
    if kind == "check":
        return f"check {entry['check']}"
    if kind in ("row", "gap"):
        return f"{kind}: {str(entry[kind])[:80]}"
    return kind or "(malformed)"


def compare(a: dict, b: dict) -> tuple[list[str], bool]:
    """Lines comparing two review records item by item, and whether they agree on every item."""
    lines = []
    for name, r in (("A", a), ("B", b)):
        lines.append(f"{name}: {r.get('at')} {r.get('verdict')} set {str(r.get('content_sha256') or '')[:10]}"
                     + ("" if "coverage" in r else " (no item-by-item coverage: predates HQ 2026-12-03 ruling 5)"))
    if "coverage" not in a or "coverage" not in b:
        return lines, False
    ea = {x["item"]: x for x in a["coverage"]}
    eb = {x["item"]: x for x in b["coverage"]}
    same = True
    for key in sorted(set(ea) | set(eb)):
        da, db = describe((ea.get(key) or {}).get("entry")), describe((eb.get(key) or {}).get("entry"))
        kind_a, kind_b = da.split(":")[0].split(" ")[0], db.split(":")[0].split(" ")[0]
        if key not in ea or key not in eb:
            lines.append(f"ONLY {'B' if key not in ea else 'A'}  {key}: {db if key not in ea else da}")
            same = False
        elif da != db:
            agree = "differs" if (kind_a == "gap") != (kind_b == "gap") else "other evidence"
            lines.append(f"{agree.upper():14} {key}\n    A: {da}\n    B: {db}")
            same = same and agree != "differs"
    if same:
        lines.append("every item judged alike (gap or not) in both reviews")
    return lines, same


def route(tool: dict) -> str:
    """Where a gap goes (HQ 2026-12-03 (2) ruling 4)."""
    if tool["list"] == "param":
        return "acceptance list" if str(tool["production"]) == "0" else "ruling 4 queue"
    return "HQ"


def coverage_dir() -> Path:
    import os  # noqa: PLC0415
    import phase3  # noqa: PLC0415
    return Path(os.environ.get("P8_COVERAGE_DIR") or phase3.REPO / ".codex_state" / "checks" / "coverage")


def static_verdict(cls: str, coverage_file: str) -> int:
    """The static coverage review: the committed set only (a set file that differs from HEAD is refused), nothing run."""
    import datetime as dt  # noqa: PLC0415
    import hashlib  # noqa: PLC0415
    import subprocess  # noqa: PLC0415
    import phase3  # noqa: PLC0415
    path = phase3.set_path(cls)
    rel = path.relative_to(phase3.REPO) if path.is_relative_to(phase3.REPO) else path
    head = subprocess.run(["git", "-C", str(phase3.REPO), "show", f"HEAD:{rel}"], capture_output=True)
    raw = path.read_bytes()
    if head.returncode != 0 or head.stdout != raw:
        print(f"ERROR: {rel} is not the committed set (uncommitted or untracked): the static review judges HEAD only",
              file=sys.stderr)
        return 2
    problems, data, _ = phase3.validate(cls)
    if problems:
        print(f"ERROR: {cls}'s set does not validate; nothing to judge", file=sys.stderr)
        return 2
    try:
        entries = json.loads(Path(coverage_file).read_text())
    except (OSError, ValueError) as e:
        print(f"ERROR: --coverage {coverage_file}: {e}", file=sys.stderr)
        return 2
    listed = items(cls, data)
    bad, record, gaps = check(cls, data, entries if isinstance(entries, dict) else {})
    if bad or not isinstance(entries, dict):
        print("ERROR: the coverage file does not hold:\n" + "\n".join(f"  {x}" for x in bad or ["a JSON object"]),
              file=sys.stderr)
        return 2
    commit = subprocess.run(["git", "-C", str(phase3.REPO), "rev-parse", "--short=12", "HEAD"], capture_output=True,
                            text=True).stdout.strip()
    at = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    routed = [{"item": g, "goes_to": route(listed[g]), "production": listed[g].get("production"),
               "why": next(x["entry"]["gap"] for x in record if x["item"] == g)} for g in gaps]
    out = {"class": cls, "at": at, "form": "coverage (static: nothing run; HQ 2026-12-03 (2) ruling 4)",
           "verdict": "FAIL" if gaps else "PASS", "commit": commit, "check_file_sha256": hashlib.sha256(raw).hexdigest(),
           "content_sha256": phase3.content_sha(raw), "deferred": "deferred" in data, "items": len(record),
           "coverage": record, "coverage_gaps": gaps, "gaps_routed": routed}
    d = coverage_dir() / cls
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{at}.json").write_text(json.dumps(out, indent=1) + "\n")
    kinds: dict[str, int] = {}
    for x in record:
        k = next(iter(x["entry"]))
        kinds[k] = kinds.get(k, 0) + 1
    print(f"COVERAGE {out['verdict']}\nclass {cls}\nset {rel} at {commit}\nitems {len(record)}: "
          + (", ".join(f"{n} {k}" for k, n in sorted(kinds.items())) or "none"))
    for g in routed:
        print(f"gap {g['item']} -> {g['goes_to']}: {g['why']}")
    shown = d / f"{at}.json"
    print(f"persisted {shown.relative_to(phase3.REPO) if shown.is_relative_to(phase3.REPO) else shown}")
    return 0 if not gaps else 1


def table() -> int:
    d = coverage_dir()
    rows = []
    for cdir in sorted(p for p in d.glob("*") if p.is_dir()):
        files = sorted(cdir.glob("*.json"))
        if files:
            rows.append(json.loads(files[-1].read_text()))
    print("| class | verdict | items | gaps | where they go |\n|---|---|---:|---:|---|")
    for r in rows:
        where = "; ".join(f"{g['item']} -> {g['goes_to']}" for g in r.get("gaps_routed") or []) or "-"
        print(f"| {r['class']} | {r['verdict']} | {r['items']} | {len(r['coverage_gaps'])} | {where} |")
    totals: dict[str, int] = {}
    for r in rows:
        for g in r.get("gaps_routed") or []:
            totals[g["goes_to"]] = totals.get(g["goes_to"], 0) + 1
    print(f"\n{len(rows)} sets; {sum(r['verdict'] == 'PASS' for r in rows)} PASS; gaps: "
          + (", ".join(f"{n} to {k}" for k, n in sorted(totals.items())) or "none"))
    return 0


def main(argv: list[str]) -> int:
    import phase3  # noqa: PLC0415
    args = list(argv)
    platform = None
    if "--platform" in args:
        i = args.index("--platform")
        platform = args[i + 1]
        del args[i:i + 2]
    if len(args) >= 2 and args[0] == "template":
        cls = args[1]
        _, data, _ = phase3.validate(cls)
        print(json.dumps(template(cls, data, platform), indent=1))
        return 0
    if len(args) == 4 and args[0] == "verdict" and args[2] == "--coverage":
        return static_verdict(args[1], args[3])
    if args == ["table"]:
        return table()
    if len(args) in (2, 4) and args[0] == "compare":
        cls = args[1]
        d = phase3.records_dir(platform) / "reviews" / cls
        if len(args) == 4:
            paths = [d / (p if p.endswith(".json") else f"{p}.json") for p in args[2:]]
        else:
            paths = sorted(d.glob("*.json"))[-2:]
        if len(paths) != 2:
            print(f"compare: {cls} has fewer than two reviews", file=sys.stderr)
            return 2
        lines, same = compare(*(json.loads(p.read_text()) for p in paths))
        print("\n".join(lines))
        return 0 if same else 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
