#!/usr/bin/env python3
"""The reviewer's rename mode: mechanical evidence that a class came through the module rename unchanged (HQ review of
the behaviour suite, ruling 9). For every class: its diff is the rename only, and its re-verification on the public
runner after the rename is green and gives the same verdict, check for check, as the run its last review judged before
it. For the selected classes the reviewer also runs the class itself (`phase3.py run <class> --role reviewer`) and
its run must agree with the re-verification.

  rename_review.py selection             the classes the reviewer re-runs: every class whose node-visible names
                                         change, and a random 15% of the rest (seeded by the rename commit: chosen
                                         by neither the author nor the reviewer)
  rename_review.py check <class>         the evidence, one line per check, and whether this class is re-run
  rename_review.py verdict <class> --evidence TEXT [--evidence ...]
                                         persists .codex_state/reviews/rename/<class>/<UTC>.json; PASS = every check ok

A check that failed before the rename only for a recorded environment reason (rules/environment_rulings.yml) and passes
after it is not a rename difference (HQ 2026-11-29 rulings on the rename re-verification, ruling 1): the comparison
leaves it out, and the evidence and the verdict say so (`environment_lifted`). Only that direction: a ruled check that
passed before and fails after is a difference like any other.

The rename is the commit after the `pre-rename` tag whose subject starts `P2: rename module`. A class's node-visible
names change when its manifest names the module outside a class or define reference (a file path, a unit or instance
name, a resource title), when a template or file it renders names it outside a `scope[...]` lookup (the rendered text
reaches the node), or when it reads the local directory (`filesystem::localdir`, which the rename moves in the lab).
"""

from __future__ import annotations

import datetime as dt
import json
import random
import re
import subprocess
import sys
from pathlib import Path

import yaml

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
import behaviour_sample  # noqa: E402
import rename_check  # noqa: E402  (the proof's own rules, applied to one class's files)

TAG = "pre-rename"
OLD_FORMS = rename_check.OLD_FORMS
RESULTS = REPO / ".codex_state" / "checks" / "results"
OUT = REPO / ".codex_state" / "reviews" / "rename"
ENVIRONMENT = REPO / ".codex_state" / "rules" / "environment_rulings.yml"
REF = re.compile(r"""(?:template|epp|file)\(\s*['"](?:puppet_infrastructure|infra_populi)/([^'"]+)['"]"""
                 r"""|puppet:///modules/(?:puppet_infrastructure|infra_populi)/([^'"\s,)\]]+)""")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, check=True).stdout


def show(ref: str, path: str) -> str | bytes | None:
    """A file at a commit: text, or bytes for a binary file, or None where it does not exist."""
    p = subprocess.run(["git", "-C", str(REPO), "show", f"{ref}:{path}"], capture_output=True)
    if p.returncode != 0:
        return None
    try:
        return p.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return p.stdout


def rename_commit() -> tuple[str, dt.datetime] | None:
    for line in git("log", "--reverse", "--format=%H %ct %s", f"{TAG}..HEAD").splitlines():
        sha, ts, subject = line.split(" ", 2)
        if subject.startswith("P2: rename module"):
            return sha, dt.datetime.fromtimestamp(int(ts), dt.timezone.utc)
    return None


def classes() -> list[str]:
    return sorted(p.stem for p in (REPO / "spec" / "behaviour" / "checks").glob("*.yml"))


def class_files(cls: str, ref: str = TAG) -> list[str]:
    """The class's manifest and the templates and files it renders, as they were before the rename."""
    manifest = f"manifests/{cls}.pp"
    text = git("show", f"{ref}:{manifest}")
    out = [manifest]
    for m in REF.finditer(text):
        if m.group(1):
            out.append(f"templates/{m.group(1)}")
        elif m.group(2):
            prefix = f"files/{m.group(2)}"
            out += [p for p in git("ls-tree", "-r", "--name-only", ref, prefix).splitlines()]
    return sorted(set(out))


def node_visible(cls: str) -> list[str]:
    """Why the class's node-visible names change (empty when they do not)."""
    why = []
    for path in class_files(cls):
        text = show(TAG, path)
        if not isinstance(text, str):  # absent, or binary (an image names nothing)
            continue
        for n, line in enumerate(text.split("\n"), 1):
            code = line.split("#", 1)[0] if path.endswith(".pp") else line
            if path.endswith(".pp"):
                code = re.sub(r"[Pp]uppet_infrastructure::\w", "", code)  # class and define references
                code = re.sub(r"""(?:template|epp|file)\(\s*['"]puppet_infrastructure/|puppet:///modules/puppet_"""
                              r"""infrastructure/""", "", code)
            else:
                code = re.sub(r"""scope\[['"]puppet_infrastructure::""", "", code)  # a lookup, not rendered
            if any(f in code for f in OLD_FORMS):
                why.append(f"{path}:{n} names the module in what reaches the node")
        if path.endswith(".pp") and re.search(r"filesystem::localdir|\$localdir\b", text):
            why.append(f"{path} reads the local directory, which the rename moves")
    return why


def selection() -> tuple[list[str], list[str]]:
    rc = rename_commit()
    if rc is None:
        raise SystemExit("no `P2: rename module` commit after the pre-rename tag")
    visible = [c for c in classes() if node_visible(c)]
    rest = [c for c in classes() if c not in visible]
    sample = sorted(random.Random(rc[0]).sample(rest, round(0.15 * len(rest))))
    return visible, sample


def results(cls: str, role: str) -> list[dict]:
    out = []
    for p in sorted((RESULTS / cls).glob(f"*-{role}.json")):
        r = json.loads(p.read_text())
        r["_at"] = dt.datetime.strptime(r["at"], "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
        out.append(r)
    return out


def green(r: dict) -> bool:
    runs = [r] + list((r.get("variants") or {}).values())
    return all((x.get("apply") or {}).get("green") for x in runs) and r.get("valid")


def diff_rows(a: dict, b: dict, common_only: bool = False) -> list[tuple]:
    """Verdict differences, check for check, as (run, key, before, after). common_only: the checks both runs hold (a set
    changed after the rename keeps its old checks' verdicts; its new checks are judged by the set's own phase 3
    review)."""
    out = []
    pairs = [("base", a, b)] + [(f"variant {n}", v, (b.get("variants") or {}).get(n) or {})
                                for n, v in (a.get("variants") or {}).items()
                                if not common_only or n in (b.get("variants") or {})]
    for run, x, y in pairs:
        vx, vy = behaviour_sample.verdicts(x), behaviour_sample.verdicts(y)
        keys = set(vx) & set(vy) if common_only else set(vx) | set(vy)
        out += [(run, k, vx.get(k), vy.get(k)) for k in sorted(keys, key=str) if vx.get(k) != vy.get(k)]
    return out


def render(rows: list[tuple]) -> list[str]:
    return [f"{run} {k[0]} {k[1]}: before {x!r}, after {y!r}" for run, k, x, y in rows]


def differences(a: dict, b: dict, common_only: bool = False) -> list[str]:
    return render(diff_rows(a, b, common_only))


def environment_rulings(cls: str) -> dict[str, dict]:
    """The class's checks HQ ruled environment-limited: check id -> its entry in rules/environment_rulings.yml."""
    rows = yaml.safe_load(ENVIRONMENT.read_text()) if ENVIRONMENT.is_file() else None
    return {r["check"]: r for r in rows or [] if isinstance(r, dict) and r.get("class") == cls}


def environment_lifted(cls: str, rows: list[tuple]) -> tuple[list[tuple], list[str]]:
    """HQ 2026-11-29 ruling 1: a check that failed before only for a recorded environment reason and passes after is
    not a rename difference. Leaves out its rows (its verdict, action rc and mismatch) and the run's outcome when that
    moved from FINDINGS to ALL_PASS by those checks alone; returns the rows left and one note per lifted check."""
    ruled = environment_rulings(cls)
    lifted = {(run, k[1]) for run, k, x, y in rows if k[0] == "applied" and k[1] in ruled and x is False and y is True}
    left = [r for r in rows if (r[0], r[1][1]) not in lifted or r[1][0] not in ("applied", "action rc", "mismatch")]
    for run in {run for run, _ in lifted}:
        outcome = [r for r in left if r[0] == run and r[1] == ("outcome", "")]
        others = [r for r in left if r[0] == run and r[1] != ("outcome", "")]
        if outcome and not others and outcome[0][2:] == ("FINDINGS", "ALL_PASS"):
            left.remove(outcome[0])
    notes = [f"{run} {cid}: failed before the rename for a recorded environment reason ({ruled[cid]['ruling']}; "
             f"{ruled[cid]['escalation']}) and passes after: not a rename difference (HQ 2026-11-29 ruling 1)"
             for run, cid in sorted(lifted)]
    return left, notes


def reviewed_as_it_stands(cls: str, raw: bytes) -> dict | None:
    """The set's latest phase 3 review, when it passed the set file exactly as it stands."""
    files = sorted((REPO / ".codex_state" / "checks" / "reviews" / cls).glob("*.json"))
    last = json.loads(files[-1].read_text()) if files else {}
    ok = last.get("verdict") == "PASS" and last.get("check_file_sha256") == __import__("hashlib").sha256(raw).hexdigest()
    return last if ok else None


def evidence(cls: str) -> dict:
    rc = rename_commit()
    if rc is None:
        raise SystemExit("no `P2: rename module` commit after the pre-rename tag")
    sha, when = rc
    checks, notes, env_notes = {}, [], []
    # 1. the class's own files and its check set: the rename only
    sc = rename_check.read_scope(git("show", f"{TAG}:.codex_state/rules/rename_scope.txt"))
    news = rename_check.new_forms(json.loads(git("show", f"{sha}:metadata.json"))["name"])
    problems = []
    for path in class_files(cls) + [f"spec/behaviour/checks/{cls}.yml"]:
        old, new = show(TAG, path), show(sha, path)
        if not isinstance(old, str) or not isinstance(new, str):
            if old != new:
                problems.append(f"{path}: changed (binary or missing)")
            continue
        if path.endswith(".yml"):
            problems += rename_check.check_set(path, old, new, sc, news)
        elif [rename_check.mapped(l, sc, news) for l in old.split("\n")] != new.split("\n"):
            problems.append(f"{path}: not the rename of its old content")
    checks["rename_only"] = "fail" if problems else "ok"
    notes += problems or [f"{len(class_files(cls)) + 1} files, each its old content renamed"]
    # 2. the re-verification after the rename: green, the same verdicts as the run the last review judged before it
    data = yaml.safe_load((REPO / "spec" / "behaviour" / "checks" / f"{cls}.yml").read_text())
    after = [r for r in results(cls, "author") if r["_at"] > when]
    before = [r for r in results(cls, "reviewer") if r["_at"] < when]
    if "deferred" in data:
        checks["reverified"] = "ok"
        notes.append("deferred set: no behaviour run; the harness re-verification is the reviewer's own (`review_class.py "
                     "check`)")
    elif not after:
        checks["reverified"] = "fail"
        notes.append("no author run after the rename")
    else:
        a = after[-1]
        raw = (REPO / "spec" / "behaviour" / "checks" / f"{cls}.yml").read_bytes()
        at_rename = show(sha, f"spec/behaviour/checks/{cls}.yml")
        changed = (at_rename.encode() if isinstance(at_rename, str) else at_rename) != raw
        if before:
            rows, env_notes = environment_lifted(cls, diff_rows(before[-1], a, common_only=changed))
            diff = render(rows)
        else:
            diff = ["no reviewed run before the rename"]
        review = reviewed_as_it_stands(cls, raw) if changed else None
        if changed and not review:
            diff.append("the set changed after the rename (HQ 2026-11-27 items 1-8): its new checks need a phase 3 review "
                        "PASS of the set as it stands (reviewer `<class> --phase3`)")
        checks["reverified"] = "ok" if green(a) and not diff else "fail"
        notes.append(f"after the rename: {a['at']}-author {a['outcome']}, apply {'green' if green(a) else 'NOT green'}")
        if changed and review:
            notes.append(f"the set changed after the rename: its checks held before keep their verdicts; the set as it "
                         f"stands passed phase 3 review {review['at']}")
        notes += env_notes
        notes += diff or [f"identical to {before[-1]['at']}-reviewer check for check"
                          + (" (the checks both hold)" if changed else "")
                          + (", but for the environment-lifted checks above" if env_notes else "")]
    # 3. the selected classes: the reviewer's own run after the rename agrees with the author's
    visible, sample = selection()
    if cls in visible or cls in sample:
        mine = [r for r in results(cls, "reviewer") if r["_at"] > when]
        if "deferred" in data:
            checks["rerun"] = "ok"
        elif not mine or not after:
            checks["rerun"] = "fail"
            notes.append(f"selected ({'node-visible names change' if cls in visible else 'random 15%'}): run "
                         f"`phase3.py run {cls} --role reviewer`, then check again")
        else:
            diff = differences(after[-1], mine[-1])
            checks["rerun"] = "ok" if green(mine[-1]) and not diff else "fail"
            notes.append(f"re-run {mine[-1]['at']}-reviewer: " + ("agrees with the author's run" if not diff
                                                                  else "; ".join(diff)))
    set_now = show(sha, f"spec/behaviour/checks/{cls}.yml")
    return {"class": cls, "rename_commit": sha, "checks": checks, "notes": notes,
            "set_sha256": __import__("hashlib").sha256(set_now.encode() if isinstance(set_now, str)
                                                       else set_now or b"").hexdigest(),
            "selected": "node-visible" if cls in visible else "random" if cls in sample else None,
            "node_visible": node_visible(cls), "environment_lifted": env_notes}


def main(argv: list[str]) -> int:
    if argv[:1] == ["selection"]:
        visible, sample = selection()
        print(f"node-visible ({len(visible)}): {' '.join(visible)}")
        print(f"random 15% of the rest ({len(sample)}): {' '.join(sample)}")
        return 0
    if len(argv) >= 2 and argv[0] in ("check", "verdict"):
        e = evidence(argv[1])
        for k, v in e["checks"].items():
            print(f"{k}: {v}")
        for n in e["notes"] + e["node_visible"]:
            print(f"  {n}")
        print(f"selected for re-run: {e['selected'] or 'no'}")
        if argv[0] == "check":
            return 0
        given = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--evidence"]
        if not given:
            raise SystemExit("ERROR: verdict needs at least one --evidence")
        verdict = "PASS" if all(v == "ok" for v in e["checks"].values()) else "FAIL"
        at = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        (OUT / argv[1]).mkdir(parents=True, exist_ok=True)
        path = OUT / argv[1] / f"{at}.json"
        path.write_text(json.dumps({**e, "at": at, "verdict": verdict, "evidence": given}, indent=1) + "\n")
        lifted = f" ({len(e['environment_lifted'])} environment-lifted check(s), HQ 2026-11-29 ruling 1)" \
            if e["environment_lifted"] else ""
        print(f"VERDICT {verdict}{lifted}\npersisted {path.relative_to(REPO)}")
        return 0 if verdict == "PASS" else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
