#!/usr/bin/env python3
"""The ruled addition's off-proof (HQ 2026-12-17 ruling 1): with the addition off, the class's compiled catalog is
identical to before.

  ruled_addition.py digest <class> <before-ref>
      compile the class on the lab master (test_class.sh --compile-only --resource-digests) from the repository's tree
      at <before-ref> (the commit before the addition; git archive, deployed through P8_DEPLOY_SRC) and from the
      working tree, each with the class's params fixture and with the class defaults, on Debian and on RedHat facts,
      and compare every resource's parameter digest. Writes
      .codex_state/diagnosis/ruled_additions/<class>.<HEAD>.txt, which ends `RULED_ADDITION_OFF <class>: IDENTICAL`
      or `... DIFFERS (<n> resources)`; exit 0 identical, 1 differs, 2 usage or a compile error.
  ruled_addition.py compare <before.txt> <after.txt>
      the comparison alone, on two saved compile outputs (tests).

A class with a parameter that has no default has no catalog under --defaults: when both sides fail only for the same
required parameters, the record says so and counts no difference (2026-12-24, rsyslog_client's target).

Digests are of parameters, key-sorted (compile/filter.rb): names and digests only, never a value. The fixture and the
defaults are the addition off: a ruled addition is opt-in, and neither the fixture nor the defaults turns it on. The
working tree must hold the class as committed (HEAD), so the record names the code it proves.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]
STATE = REPO / ".codex_state"
LINE = re.compile(r"^RESOURCE_DIGEST (.+?) module:(\S+) (sha256:\S+|withheld.*)$")
RUNS = [("fixture", "debian"), ("fixture", "redhat"), ("defaults", "debian"), ("defaults", "redhat")]


def digests(text: str) -> tuple[dict[str, str], bool]:
    """{Type[title]: digest} from a compile's output, and whether it compiled."""
    res = {m.group(1): m.group(3) for m in map(LINE.match, text.splitlines()) if m}
    failed = "COMPILE_FAILED" in text or not res
    return res, not failed


REQUIRED = re.compile(r"expects a value for parameter '([a-z_][a-z0-9_]*)'")


def required_unset(text: str) -> list[str]:
    """The class parameters a failed compile names as required and unset (a class with a parameter that has no default
    has no catalog under --defaults, before and after alike)."""
    return sorted(set(REQUIRED.findall(text)))


def compare(before: str, after: str) -> list[str]:
    b, b_ok = digests(before)
    a, a_ok = digests(after)
    out = []
    if not b_ok and not a_ok and required_unset(before) and required_unset(before) == required_unset(after):
        return out  # no catalog on either side, for the same required parameters: nothing the addition changed
    if not (b_ok and a_ok):
        out.append(f"compile: before {'ok' if b_ok else 'FAILED'}, after {'ok' if a_ok else 'FAILED'}")
    out += [f"added {k}" for k in sorted(set(a) - set(b))]
    out += [f"removed {k}" for k in sorted(set(b) - set(a))]
    out += [f"changed {k}" for k in sorted(set(a) & set(b)) if a[k] != b[k]]
    return out


def compile_class(cls: str, src: Path | None, params: str, facts: str) -> str:
    env = None
    if src is not None:
        import os
        env = {**os.environ, "P8_DEPLOY_SRC": str(src)}
    cmd = [str(TOOLS / "test_class.sh"), "--compile-only", "--facts", facts, "--resource-digests"]
    if params == "defaults":
        cmd.append("--defaults")
    p = subprocess.run(cmd + [cls], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
    return p.stdout + p.stderr


def cmd_digest(cls: str, before_ref: str) -> int:
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True,
                          text=True, check=True).stdout.strip()
    before = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", before_ref], capture_output=True,
                            text=True)
    if before.returncode != 0:
        print(f"no such commit: {before_ref}", file=sys.stderr)
        return 2
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", "manifests", "templates", "files",
                            "lib"], capture_output=True, text=True).stdout.strip()
    if dirty:
        print("the module's files differ from HEAD: commit the class first (the record proves HEAD's code)",
              file=sys.stderr)
        return 2
    # compile-only reads the facts from the default node: it must be up (a behaviour run leaves it powered off)
    rv = subprocess.run([str(TOOLS / "revert_node.sh")], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if rv.returncode != 0:
        print("the node could not be reverted and started (compile-only reads its facts):\n" + rv.stdout[-400:] + rv.stderr[-400:],
              file=sys.stderr)
        return 2
    lines = [f"# Ruled addition off-proof (HQ 2026-12-17 ruling 1): {cls}'s compiled catalog with the addition off,",
             "# before the addition and now. Resource names and parameter digests only.",
             f"class: {cls}", f"before: {before.stdout.strip()}", f"after: {head}"]
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "tree"
        tree.mkdir()
        arch = subprocess.run(["git", "-C", str(REPO), "archive", before.stdout.strip(), "manifests", "templates",
                               "files", "lib", "metadata.json"], capture_output=True, check=True).stdout
        tar_path = Path(tmp) / "t.tar"
        tar_path.write_bytes(arch)
        with tarfile.open(tar_path) as t:
            t.extractall(tree, filter="data")
        for params, facts in RUNS:
            b = compile_class(cls, tree, params, facts)
            a = compile_class(cls, None, params, facts)
            diff = compare(b, a)
            nb, na = len(digests(b)[0]), len(digests(a)[0])
            if not diff and not digests(b)[1]:
                lines.append(f"{params} / {facts}: no catalog before or after: the class requires "
                             f"{', '.join(required_unset(b))}, which this run leaves unset (the same on both sides)")
            else:
                lines.append(f"{params} / {facts}: before {nb} resources, after {na}: "
                             + ("identical" if not diff else f"{len(diff)} difference(s)"))
            lines += [f"  {d}" for d in diff]
            for side, text in (("before", b), ("after", a)):
                if not digests(text)[1]:
                    err = [ln for ln in text.splitlines() if ln.startswith(("ERROR", "Error", "COMPILE_FAILED"))][:2]
                    lines += [f"  {side}: {e[:200]}" for e in err]
            total += len(diff)
    verdict = "IDENTICAL" if total == 0 else f"DIFFERS ({total} difference(s))"
    lines.append(f"RULED_ADDITION_OFF {cls}: {verdict}")
    out = STATE / "diagnosis" / "ruled_additions" / f"{cls}.{head}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[2:]))
    print(f"written: {out.relative_to(REPO)}")
    return 0 if total == 0 else 1


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "digest":
        return cmd_digest(argv[1], argv[2])
    if len(argv) == 3 and argv[0] == "compare":
        diff = compare(Path(argv[1]).read_text(), Path(argv[2]).read_text())
        print("\n".join(diff) if diff else "identical")
        return 0 if not diff else 1
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
