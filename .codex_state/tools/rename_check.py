#!/usr/bin/env python3
"""The rename's proof (Phase 2 rename plan, mechanics 1: "the rename's equivalent of DIFF A"; HQ review of the behaviour
suite, ruling 8: over the whole tree). Independent of rename_module.py: it reads the same scope file but shares no
code with the tool that applied it.

  rename_check.py <ref> <new name>     compare the tree at <ref> (the `pre-rename` tag) with the working tree

PASS only if, over every tracked file:
  - the set of files is the same (a rename renames no file: none is named after the module);
  - an excluded file (history, sources) is byte-identical;
  - a check set (spec/behaviour/checks/*.yml), read as YAML, has the same structure; everything under a kept key
    (derived_from: the baseline's quotations) is identical and every other string is its old value with each form of
    the old name replaced;
  - every other file has the same lines, each equal to its old line with each form of the old name replaced outside
    the protected spans, or to the scope's declared `also` change;
  - no form of the old name is left outside the protected spans and kept keys;
  - no old-name value flows unseen from an excluded file into live code (HQ 2026-12-13 ruling 2): a name a live Python
    file (not a test) takes from an excluded module, whose value carries a form of the old name (assigned there, or through the
    module's own names that use it), is declared in the working tree's scope, either the module as an `old-name-api`
    (its users handle the old name on purpose) or the use as a `frozen-use <consumer> <module>.<name>` saying how the
    consumer maps it. The line comparison cannot see such a flow: the consumer's text names no old form (it is how
    fixtures_move.py's write step kept the move's /opt/<old>/ path as the lab's localdir, unseen).

  rename_check.py --frozen-uses       only that last check, on the working tree (exit 0 PASS, 1 FAIL)
Prints each problem; exit 0 PASS, 1 FAIL, 2 usage.
"""

from __future__ import annotations

import ast
import fnmatch
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
OLD_FORMS = ("puppet_infrastructure", "Puppet_infrastructure", "puppet-infrastructure")
SETS = re.compile(r"spec/behaviour/checks/[^/]+\.yml")


def git(*args: str, text: bool = True):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=text, check=True).stdout


def read_scope(raw: str) -> dict:
    sc = {"exclude": [], "protect": [], "keep_yaml": set(), "also": {}, "api": set(), "frozen_use": set()}
    for line in raw.splitlines():
        body = line.split(" -- ", 1)[0].strip()
        if not body or body.startswith("#"):
            continue
        word, _, rest = body.partition(" ")
        rest = rest.strip()
        if word == "exclude":
            sc["exclude"].append(re.compile(re.escape(rest).replace(r"\*\*", ".*").replace(r"\*", "[^/]*") + r"\Z"))
        elif word == "protect":
            sc["protect"].append(re.compile(rest))
        elif word == "keep-yaml":
            sc["keep_yaml"].add(rest)
        elif word == "old-name-api":
            sc["api"].add(rest)
        elif word == "frozen-use":
            consumer, _, name = rest.partition(" ")
            sc["frozen_use"].add((consumer, name.strip()))
        elif word == "also":
            path, old, new = [x.strip() for x in rest.split("|")]
            sc["also"].setdefault(path, {})[old] = new
    return sc


def new_forms(new: str) -> tuple[str, str, str]:
    return (new, new[0].upper() + new[1:], new.replace("_", "-"))


def mapped(old_line: str, sc: dict, news: tuple[str, ...]) -> str:
    """The old line as the rename must leave it: forms replaced, protected spans untouched."""
    keep = [False] * len(old_line)
    for p in sc["protect"]:
        for m in p.finditer(old_line):
            keep[m.start():m.end()] = [True] * (m.end() - m.start())
    out, i = [], 0
    while i < len(old_line):
        for o, n in zip(OLD_FORMS, news):
            if old_line.startswith(o, i) and not any(keep[i:i + len(o)]):
                out.append(n)
                i += len(o)
                break
        else:
            out.append(old_line[i])
            i += 1
    return "".join(out)


def leftovers(text: str, sc: dict) -> int:
    clean = text
    for p in sc["protect"]:
        clean = p.sub("", clean)
    return sum(clean.count(o) for o in OLD_FORMS)


def check_set(path: str, old: str, new: str, sc: dict, news) -> list[str]:
    a, b = yaml.safe_load(old), yaml.safe_load(new)
    problems = []

    def walk(x, y, where, kept):
        if kept:
            if x != y:
                problems.append(f"{path}: {where} is kept as written ({'/'.join(sorted(sc['keep_yaml']))}) but changed")
            return
        if isinstance(x, dict) and isinstance(y, dict) and list(x) == list(y):
            for k in x:
                walk(x[k], y[k], f"{where}.{k}", k in sc["keep_yaml"])
        elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
            for i, (u, v) in enumerate(zip(x, y)):
                walk(u, v, f"{where}[{i}]", False)
        elif isinstance(x, str) and isinstance(y, str):
            if y != mapped(x, sc, news) or leftovers(y, sc):
                problems.append(f"{path}: {where} is not its old value renamed")
        elif x != y:
            problems.append(f"{path}: {where} changed beyond the rename")
    walk(a, b, "", False)
    return problems


def carriers(text: str) -> set[str]:
    """The top-level names of a module whose value carries a form of the old name: an assignment whose text names one,
    then every top-level function or assignment that uses such a name (to a fixed point)."""
    tree = ast.parse(text)
    out: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and any(o in ast.get_source_segment(text, node) for o in OLD_FORMS):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            out |= {t.id for t in targets if isinstance(t, ast.Name)}
    grew = True
    while grew:
        grew = False
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names = [node.name]
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                names = [t.id for t in (node.targets if isinstance(node, ast.Assign) else [node.target])
                         if isinstance(t, ast.Name)]
            else:
                continue
            used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
            for name in names:
                if name not in out and used & out:
                    out.add(name)
                    grew = True
    return out


def taken(text: str, module: str) -> set[str]:
    """The names a file takes from `module`: `import module [as m]` then `m.<name>`, or `from module import <name>`."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    aliases, out = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            aliases |= {a.asname or a.name for a in node.names if a.name == module}
        elif isinstance(node, ast.ImportFrom) and node.module == module:
            out |= {a.name for a in node.names}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases:
            out.add(node.attr)
    return out


def frozen_flows(files: dict[str, str], sc: dict) -> list[str]:
    """Every undeclared flow of an old-name value from an excluded module into a live Python file, and every declared
    use that no longer exists."""
    excluded = {p for p in files if p.endswith(".py") and any(e.match(p) for e in sc["exclude"])}
    problems, seen = [], set()
    for src in sorted(excluded):
        module = Path(src).stem
        if src in sc["api"] or module.startswith("test_"):
            continue
        try:
            carry = carriers(files[src])
        except SyntaxError:
            continue
        for consumer in sorted(p for p in files if p.endswith(".py") and p not in excluded
                               and not Path(p).name.startswith("test_")):  # a test asserts on the frame on purpose
            for name in sorted(taken(files[consumer], module) & carry):
                seen.add((consumer, f"{module}.{name}"))
                if (consumer, f"{module}.{name}") not in sc["frozen_use"]:
                    problems.append(f"{consumer}: takes {module}.{name} from {src}, an excluded file, and its value "
                                    f"carries the old name: map it to the current name and declare "
                                    f"`frozen-use {consumer} {module}.{name}` (or the module as an old-name-api)")
    for consumer, name in sorted(u for u in sc["frozen_use"] - seen if u[0] in files):
        problems.append(f"frozen-use {consumer} {name}: declared, but no such use is left")
    return problems


def tree_files() -> dict[str, str]:
    out = {}
    for path in git("ls-files", "*.py").splitlines():
        try:
            out[path] = (REPO / path).read_text()
        except (OSError, UnicodeDecodeError):
            continue
    return out


def main(argv: list[str]) -> int:
    if argv == ["--frozen-uses"]:
        problems = frozen_flows(tree_files(), read_scope((REPO / ".codex_state/rules/rename_scope.txt").read_text()))
        for p in problems:
            print(p)
        print(f"FROZEN_USES {'PASS' if not problems else 'FAIL'}: {len(problems)} problem(s)")
        return 0 if not problems else 1
    if len(argv) != 2:
        print(__doc__)
        return 2
    ref, new = argv
    news = new_forms(new)
    sc = read_scope(git("show", f"{ref}:.codex_state/rules/rename_scope.txt"))  # excluded: the same at both
    before = set(git("ls-tree", "-r", "--name-only", ref).splitlines())
    after = set(git("ls-files").splitlines())
    problems = [f"file added: {p}" for p in sorted(after - before)] + [f"file removed: {p}" for p in sorted(before - after)]
    checked = 0
    for path in sorted(before & after):
        old = git("show", f"{ref}:{path}", text=False)
        now = (REPO / path).read_bytes()
        if any(e.match(path) for e in sc["exclude"]):
            if old != now:
                problems.append(f"{path}: excluded (kept as written) but changed")
            continue
        try:
            old_t, now_t = old.decode("utf-8"), now.decode("utf-8")
        except UnicodeDecodeError:
            if old != now:
                problems.append(f"{path}: binary file changed")
            continue
        checked += 1
        ol, nl = old_t.split("\n"), now_t.split("\n")
        if len(ol) != len(nl):
            problems.append(f"{path}: {len(ol)} lines before, {len(nl)} after")
            continue
        if SETS.fullmatch(path):
            # each line kept or renamed (a kept derived_from line stays as written), comments renamed; the YAML
            # check below decides which values had to be renamed
            for n, (a, b) in enumerate(zip(ol, nl), 1):
                if b not in (a, mapped(a, sc, news)) or (a.lstrip().startswith("#") and b != mapped(a, sc, news)):
                    problems.append(f"{path}:{n}: not the rename of its old line")
            problems += check_set(path, old_t, now_t, sc, news)
            continue
        also = sc["also"].get(path, {})
        for n, (a, b) in enumerate(zip(ol, nl), 1):
            want = a.replace(a.strip(), also[a.strip()]) if a.strip() in also else mapped(a, sc, news)
            if b != want:
                problems.append(f"{path}:{n}: not the rename of its old line")
        if leftovers(now_t, sc):
            problems.append(f"{path}: {leftovers(now_t, sc)} form(s) of the old name left outside protected spans")
    now_scope = REPO / ".codex_state/rules/rename_scope.txt"
    if now_scope.is_file():  # the declarations describe the working tree, so they are read from it
        problems += frozen_flows(tree_files(), read_scope(now_scope.read_text()))
    for p in problems:
        print(p)
    print(f"RENAME_CHECK {'PASS' if not problems else 'FAIL'}: {checked} files checked against {ref}, "
          f"{len(problems)} problem(s)")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
