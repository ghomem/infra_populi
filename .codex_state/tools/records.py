#!/usr/bin/env python3
"""Record helpers (step 3.2) for the harness and record_green.sh. Nothing else writes records.

  records.py stamp [--revert-first] [--fresh-boot ID] --run1-events N [--coverage TEXT] -- <class> [<class> ...]
      Called by test_class.sh on GREEN: writes .codex_state/logs/green/<class>.json (untracked) with the
      CODE hash of the class's files as they went GREEN (comment-only and blank lines of manifests are
      ignored, so adding the header after GREEN keeps the stamp valid; any code change voids it).
      --fresh-boot: the run started on the boot of the latest revert with no agent run since (fresh-check).
  records.py verify-stamp <class>       exit 0 if a GREEN stamp matches the current code, else 1.
  records.py revert-mark <snapshot> [--node KIND]   revert_node.sh, after every revert: reads the node's state token
                                        (boot ID line, last_run_summary sha256 line) on stdin and writes it
                                        as the latest revert (.codex_state/logs/node_revert.json, untracked).
  records.py fresh-check [--node KIND]  the harness, before run 1: token on stdin; exit 0 and print the boot
                                        ID if it equals the latest revert's token, else 1 with the reason.
  records.py verify-fresh <class>       record_green.sh: exit 0 if the class's GREEN stamp started on the
                                        boot of the LATEST revert with no agent run in between, else 1.
  records.py header-check <class>       exit 0 if the manifest gained a migration header naming its
                                        module dependencies (or `none`) versus the baseline, else 1.
  records.py tracker-set <class> [--defect SHORT] [--mock-apply SHORT] [--shrink-local-changes]
      Rewrites the class's migrated_classes.txt line to `<class> Done [from: <baseline>]` or
      `<class> Done [from: <baseline>; upstream defect fixed: SHORT]` (HQ checkpoint-1 ruling 3).
  records.py code-unchanged <class>     exit 0 if the class's code equals HEAD's (comment-only change).
  records.py class-files <class>        the tracked files a record commit may stage for the class.
  records.py header-modules <class>     Forge modules the header names that are installed in the
                                        master's environment (for necessary_modules.txt).

The stamp directory can be redirected with P8_GREEN_DIR, the revert record with P8_REVERT_RECORD (tests).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
sys.path.insert(1, str(TOOLS.parent))
import module_name  # noqa: E402
import baseline  # noqa: E402
import gen_migration_order as generator  # noqa: E402
import pregate  # noqa: E402
import review_class  # noqa: E402

REPO = baseline.REPO
TRACKER = REPO / ".codex_state" / "migrated_classes.txt"
SHORT = re.compile(rf"(?:(?:{module_name.either()})::)?([a-z][a-z0-9_]*)")


def short_name(name: str) -> str:
    match = SHORT.fullmatch(name)
    if not match:
        raise SystemExit(f"ERROR: invalid class name {name!r}")
    return match.group(1)


def green_dir() -> Path:
    return Path(os.environ.get("P8_GREEN_DIR") or REPO / ".codex_state" / "logs" / "green")


DEFAULT_NODE = "ubuntu"  # the original node keeps its record file name (node_revert.json)


def revert_record(node: str = DEFAULT_NODE) -> Path:
    """The latest revert of one lab node (HQ 2026-11-16 item 2: one record per node kind)."""
    if os.environ.get("P8_REVERT_RECORD"):
        return Path(os.environ["P8_REVERT_RECORD"])
    name = "node_revert.json" if node == DEFAULT_NODE else f"node_revert.{node}.json"
    return REPO / ".codex_state" / "logs" / name


def node_opt(argv: list[str]) -> str:
    return argv[argv.index("--node") + 1] if "--node" in argv else DEFAULT_NODE


def read_token(text: str) -> dict:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) != 2 or not re.fullmatch(r"[0-9a-zA-Z-]{4,64}", lines[0]) \
            or not re.fullmatch(r"absent|[0-9a-f]{64}", lines[1]):
        raise SystemExit(f"ERROR: unreadable node state token {text!r} (want: boot ID line, sha256|absent line)")
    return {"boot_id": lines[0], "last_run": lines[1]}


def latest_revert(node: str = DEFAULT_NODE) -> dict | None:
    path = revert_record(node)
    return json.loads(path.read_text()) if path.is_file() else None


def cmd_revert_mark(snapshot: str, node: str = DEFAULT_NODE) -> int:
    token = read_token(sys.stdin.read())
    record = {"node": node, "snapshot": snapshot, **token,
              "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    revert_record(node).parent.mkdir(parents=True, exist_ok=True)
    revert_record(node).write_text(json.dumps(record) + "\n")
    print(f"REVERT_NODE_STATE boot {token['boot_id']} last_run {token['last_run'][:12]}")
    return 0


def cmd_fresh_check(node: str = DEFAULT_NODE) -> int:
    token = read_token(sys.stdin.read())
    latest = latest_revert(node)
    if latest is None:
        print("no revert recorded on this laptop", file=sys.stderr)
        return 1
    if token["boot_id"] != latest["boot_id"]:
        print(f"the node rebooted or was reverted elsewhere since the latest recorded revert ({latest['at']})",
              file=sys.stderr)
        return 1
    if token["last_run"] != latest["last_run"]:
        print(f"an agent run happened since the latest revert ({latest['at']})", file=sys.stderr)
        return 1
    print(token["boot_id"])
    return 0


def cmd_verify_fresh(cls: str) -> int:
    path = green_dir() / f"{cls}.json"
    stamp = json.loads(path.read_text()) if path.is_file() else {}
    revert = stamp.get("revert") or {}
    latest = latest_revert(stamp.get("node") or DEFAULT_NODE)
    if not revert.get("fresh"):
        print(f"STALE NODE for {cls}: the GREEN run at {stamp.get('at')} did not start on a freshly reverted node "
              f"({revert.get('reason') or 'no revert state in the stamp'})", file=sys.stderr)
        return 1
    if latest is None or revert.get("boot_id") != latest.get("boot_id"):
        print(f"STALE NODE for {cls}: the node was reverted again after the GREEN run at {stamp.get('at')}; "
              "the GREEN must come from a run after the latest revert", file=sys.stderr)
        return 1
    print(f"FRESH NODE OK {cls} (GREEN run started on the revert of {latest['at']}, boot {latest['boot_id'][:8]})")
    return 0


def code_lines(path: str, data: bytes) -> bytes:
    if not path.endswith(".pp"):
        return data
    kept = [line for line in data.decode("utf-8", "replace").splitlines()
            if line.strip() and not line.strip().startswith("#")]
    return "\n".join(kept).encode()


def code_hash(cls: str, ref: str | None = None) -> tuple[str, list[str]]:
    """Hash of the class's code in the worktree, or at git `ref` (same file list)."""
    files = pregate.local_class_files(cls)
    digest = hashlib.sha256()
    for path in files:
        if ref is None:
            data = (REPO / path).read_bytes()
        else:
            shown = subprocess.run(["git", "-C", str(REPO), "show", f"{ref}:{path}"], capture_output=True)
            data = shown.stdout if shown.returncode == 0 else b"\0missing"
        digest.update(path.encode() + b"\0" + code_lines(path, data) + b"\0")
    return digest.hexdigest(), files


def cmd_code_unchanged(cls: str) -> int:
    if code_hash(cls)[0] != code_hash(cls, "HEAD")[0]:
        print(f"CODE CHANGED in {cls} since HEAD: a records fix may change comments and the tracker only",
              file=sys.stderr)
        return 1
    print(f"CODE UNCHANGED {cls} (comments/tracker only)")
    return 0


def head() -> str:
    return subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()


def cmd_stamp(argv: list[str]) -> int:
    if "--" not in argv:
        raise SystemExit("ERROR: stamp needs `-- <class> ...`")
    opts, classes = argv[:argv.index("--")], argv[argv.index("--") + 1:]
    revert_first = "--revert-first" in opts
    run1 = opts[opts.index("--run1-events") + 1] if "--run1-events" in opts else "0"
    coverage = opts[opts.index("--coverage") + 1] if "--coverage" in opts else ""
    fresh_boot = opts[opts.index("--fresh-boot") + 1] if "--fresh-boot" in opts else ""
    stale = opts[opts.index("--stale-reason") + 1] if "--stale-reason" in opts else "fresh-check not run"
    revert = {"fresh": True, "boot_id": fresh_boot} if fresh_boot else {"fresh": False, "reason": stale}
    node = node_opt(opts)
    names = [short_name(c) for c in classes]
    green_dir().mkdir(parents=True, exist_ok=True)
    for cls in names:
        sha, files = code_hash(cls)
        record = {"class": cls, "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "code_sha256": sha, "files": files, "targets": names, "revert_first": revert_first,
                  "run1_events": int(run1), "head": head(), "node": node, "revert": revert,
                  "coverage": [l for l in coverage.splitlines() if l.startswith("COVERAGE ")]}
        (green_dir() / f"{cls}.json").write_text(json.dumps(record, indent=1) + "\n")
        print(f"GREEN_STAMP {cls} {sha[:12]}")
    return 0


def cmd_verify_stamp(cls: str) -> int:
    path = green_dir() / f"{cls}.json"
    if not path.is_file():
        print(f"NO GREEN STAMP for {cls}: run the harness to GREEN first", file=sys.stderr)
        return 1
    stamp = json.loads(path.read_text())
    sha, _ = code_hash(cls)
    if stamp.get("code_sha256") != sha:
        print(f"STALE GREEN STAMP for {cls}: the code changed after the GREEN run at {stamp.get('at')}; "
              "re-run the harness", file=sys.stderr)
        return 1
    print(f"GREEN STAMP OK {cls} ({stamp.get('at')}, run 1 {stamp.get('run1_events')} events, "
          f"{'reverted first' if stamp.get('revert_first') else 'not reverted first'})")
    return 0


def header_added(cls: str) -> list[str]:
    base = baseline.for_class(cls)
    upstream = (baseline.git_show(base.upstream, base.commit, f"manifests/{cls}.pp") or b"").decode("utf-8", "replace")
    local = (REPO / f"manifests/{cls}.pp").read_text(encoding="utf-8")
    added, _ = review_class.diff_lines("\n".join(review_class.header_block(upstream)),
                                       "\n".join(review_class.header_block(local)))
    return [line for line in added if review_class.is_comment(line)]


def cmd_header_check(cls: str) -> int:
    added = header_added(cls)
    if not added:
        print(f"NO HEADER on manifests/{cls}.pp: add the 2-line migration header before the class line",
              file=sys.stderr)
        return 1
    if not any(re.search(r"depend", line, re.I) for line in added):
        print(f"HEADER on manifests/{cls}.pp does not state module dependencies (or `none`)", file=sys.stderr)
        return 1
    # same claim parser as the reviewer's header_modules check (offline: known Forge authors only)
    unversioned = [forge for forge, version in review_class.module_claims(added, {"modules": {}}) if not version]
    if unversioned:
        print(f"HEADER on manifests/{cls}.pp names {', '.join(unversioned)} without a version (x.y.z) — the reviewer "
              "reads every `author-module` in the header as a dependency claim", file=sys.stderr)
        return 1
    problems = review_class.run2_justification_problems(cls, (REPO / f"manifests/{cls}.pp").read_text(encoding="utf-8"))
    if problems:
        print(f"HEADER on manifests/{cls}.pp: " + "; ".join(problems), file=sys.stderr)
        return 1
    print(f"HEADER OK {cls}: " + " | ".join(line.strip() for line in added))
    return 0


def local_marker(cls: str, current: str, rows: list[int], shrink: bool) -> str:
    """The `local changes` marker for the class's rows in rules/local_changes.md (HQ batch-12 ruling 4): the row
    numbers, generated, so the marker grows with the list. It never loses a number without `shrink`. A legacy
    free-text marker is replaced by the numbers."""
    listed = generator.local_change_numbers(current)
    lost = [n for n in listed or [] if n not in rows]
    if lost and not shrink:
        raise SystemExit(f"ERROR: the tracker marker for {cls} lists {', '.join(f'#{n}' for n in lost)}, which "
                         "rules/local_changes.md no longer gives the class; a marker shrinks only with "
                         "--shrink-local-changes")
    if current and listed is None and not rows and not shrink:
        raise SystemExit(f"ERROR: the tracker carries `local change: {current}` for {cls} but rules/local_changes.md "
                         "has no row for it; removing the marker needs --shrink-local-changes")
    return ", ".join(f"#{n}" for n in rows)


def ruled_marker(cls: str, current: str, rows: list[int]) -> str:
    """The `ruled additions` marker for the class's rows in rules/ruled_additions.md (HQ 2026-12-17 ruling 1), generated
    like the local changes'. It never loses a number: a row is not removed while the addition is in the class."""
    listed = generator.local_change_numbers(current) or []
    lost = [n for n in listed if n not in rows]
    if lost:
        raise SystemExit(f"ERROR: the tracker marker for {cls} lists ruled addition(s) {', '.join(f'#{n}' for n in lost)}, "
                         "which rules/ruled_additions.md no longer gives the class")
    return ", ".join(f"#{n}" for n in rows)


def tracker_text(text: str, cls: str, base_name: str, defect: str, mock: str = "", local: str = "",
                 ruled: str = "") -> str:
    marker = (f"[from: {base_name}" + (f"; upstream defect fixed: {defect}" if defect else "")
              + (f"; local changes: {local}" if local else "") + (f"; ruled additions: {ruled}" if ruled else "")
              + (f"; mock-apply: {mock}" if mock else "") + "]")
    new_line = f"{cls} Done {marker}"
    want = generator.TrackerEntry(cls, True, base_name, defect, mock, local_change=local, ruled_addition=ruled)
    if generator.parse_tracker_line(new_line) != want:
        raise SystemExit(f"ERROR: marker does not parse back: {new_line!r}")
    lines, hits = [], 0
    for line in text.splitlines():
        entry = generator.parse_tracker_line(line)
        if entry is not None and entry.name == cls:
            lines.append(new_line)
            hits += 1
        else:
            lines.append(line)
    if hits != 1:
        raise SystemExit(f"ERROR: migrated_classes.txt has {hits} lines for {cls}; expected 1")
    return "\n".join(lines) + "\n"


def cmd_tracker_set(cls: str, argv: list[str]) -> int:
    defect = argv[argv.index("--defect") + 1].strip() if "--defect" in argv else ""
    mock = argv[argv.index("--mock-apply") + 1].strip() if "--mock-apply" in argv else ""
    if "--local-change" in argv:
        raise SystemExit("ERROR: --local-change is gone (HQ batch-12 ruling 4): the marker lists the class's rows of "
                         "rules/local_changes.md and is generated on every record")
    shrink = "--shrink-local-changes" in argv
    fixture = generator.parse_plan().get(cls)
    standin = bool(fixture and fixture.node_fixture) and fixture.node_fixture not in review_class.test_asset_fixtures()
    if bool(mock) != standin:
        raise SystemExit(f"ERROR: --mock-apply is required exactly when the plan gives {cls} a stand-in node_fixture "
                         f"(plan: {fixture.node_fixture if fixture else None!r}; test assets: rules/test_asset_fixtures.txt)")
    current = generator.read_tracker(TRACKER).get(cls)
    local = local_marker(cls, current.local_change if current is not None else "",
                         review_class.local_change_numbers(cls), shrink)
    if current is not None and current.defect_fixed and current.defect_fixed != defect:
        # 2026-11-17: a --fix without --defect silently dropped linux_policies_user's ruled-defect marker
        raise SystemExit(f"ERROR: the tracker carries `upstream defect fixed: {current.defect_fixed}` for {cls}; repeat "
                         f"--defect \"{current.defect_fixed}\" (a different marker needs a ruled upstream_defects.md change)")
    ruled = ruled_marker(cls, current.ruled_addition if current is not None else "",
                         review_class.ruled_addition_numbers(cls))
    base_name = baseline.for_class(cls).name
    TRACKER.write_text(tracker_text(TRACKER.read_text(encoding="utf-8"), cls, base_name, defect, mock, local, ruled))
    extra = (f"; upstream defect fixed: {defect}" if defect else "") + (f"; local changes: {local}" if local else "") \
        + (f"; ruled additions: {ruled}" if ruled else "") + (f"; mock-apply: {mock}" if mock else "")
    print(f"TRACKER {cls} Done [from: {base_name}{extra}]")
    return 0


def cmd_header_modules(cls: str) -> int:
    inv = review_class.master_inventory()
    env = {m["forge"] for m in inv["modules"].values() if m["kind"] == "env"}
    for forge, _version in review_class.module_claims(header_added(cls), inv):
        if forge in env:
            print(forge)
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["stamp"]:
        return cmd_stamp(argv[1:])
    if len(argv) in (2, 4) and argv[0] == "revert-mark":
        return cmd_revert_mark(argv[1], node_opt(argv))
    if argv[:1] == ["fresh-check"] and len(argv) in (1, 3):
        return cmd_fresh_check(node_opt(argv))
    if len(argv) >= 2 and argv[0] in ("verify-stamp", "verify-fresh", "header-check", "tracker-set", "class-files",
                                         "header-modules", "code-unchanged"):
        cls = short_name(argv[1])
        if argv[0] == "verify-stamp":
            return cmd_verify_stamp(cls)
        if argv[0] == "verify-fresh":
            return cmd_verify_fresh(cls)
        if argv[0] == "header-check":
            return cmd_header_check(cls)
        if argv[0] == "tracker-set":
            return cmd_tracker_set(cls, argv[2:])
        if argv[0] == "code-unchanged":
            return cmd_code_unchanged(cls)
        if argv[0] == "class-files":
            print("\n".join(pregate.local_class_files(cls)))
            return 0
        return cmd_header_modules(cls)
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
