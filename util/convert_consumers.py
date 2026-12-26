#!/usr/bin/env python3
"""Consumer conversion for the module rename, applied at the cutover (Phase 2 rename plan, mechanics 4; HQ rulings on
round 9 "E. Phase 2 rename": prepared and tested on synthetic fixtures, applied at cutover, with a check that fails on
any leftover old name; HQ review of the behaviour suite, ruling 8). Never run here against a real consumer: the
fleet's repositories and the production master are converted by their owners at the cutover.

  convert_consumers.py convert <dir> [--to <name>] [--dry-run] [--quiet]
      every text file under <dir> (node definitions of puppet-nodes or meaningful_puppet, Hiera data with its
      automatic parameter keys and values, Hashman's generated user declarations, the operator's params directory):
      each form of the old name becomes the new one's (`puppet_infrastructure::` -> `infra_populi::`,
      `Puppet_infrastructure::` -> `Infra_populi::`, `puppet-infrastructure` -> `infra-populi`, e.g. a localdir path);
      then every file or directory named with the old name is renamed (params files `puppet_infrastructure::x.json`).
      Prints each changed line and each renamed path; with --quiet (production data: Hiera, whose per-node file
      names are certnames) only the counts, never a line, a value or a name (HQ 2026-12-15 (3), the compile run).
      Then the MySQL rule (HQ 2026-12-15 (3) ruling 1, finding F2): the class that was `mysql_server` up to
      release-0.9.10 is `mariadb_server` from upstream 874f854 on, with the same parameters, and `mysql_server` is now
      a different class (Oracle MySQL). A declaration of `mysql_server` (resource-like, `include`/`require`/`contain`,
      or its automatic parameter keys in Hiera) is the old API unless a parameter only the new class has is visible
      (`ssl_chain`, `ssl_key`, `ssl_cert`, `base_dir`, `version`; the first four have no default, so a declaration
      without them cannot compile as the new class). An old-API declaration becomes `mariadb_server`, its Hiera keys
      move with it, and so do `Class[...]` references in the files that declared it. Only parameter names are printed.
  convert_consumers.py check <dir> [--quiet]
      exit 1 and list every leftover of the old name (content and names), every old-API `mysql_server` (or one
      that sets parameters of both APIs) and every firewall `action` (the firewall rule below); exit 0 when none is
      left.
  The firewall rule (HQ 2026-12-17 ruling 5): `convert` also turns `action =>` into `jump =>` inside every
  `firewall { ... }` body of a .pp file (puppetlabs-firewall 8 dropped `action`).
  The node-class rule (HQ 2026-12-19 (5) item 4): OpenVox 8 refuses a top-level class named like a node statement under
  the same directory. `convert` renames the class by adding `_config`, never the node statement: its definition
  (`class <n>`), its declarations (`include`/`require`/`contain <n>`, `class { '<n>': }`) and its references
  (`Class['<n>']`). `check` reports a leftover. Neither prints the name.

<name> defaults to metadata.json's (module_name.py). Symlinks are not followed; binary files are left alone (and
reported by `check` if their bytes name the module). Exit 0 done/clean, 1 leftovers, 2 usage.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import module_name  # noqa: E402

OLD = module_name.OLD


def pairs(new: str) -> list[tuple[str, str]]:
    return list(zip(module_name.forms(OLD), module_name.forms(new)))


def walk(root: Path):
    """Every path under root, deepest first (so a renamed directory's contents are renamed before it). A git
    repository's own data (any .git directory) is never walked: its logs and messages are git's, not the site's
    (HQ 2026-12-25 (3), batch 1's lab check: convert had rewritten logs/HEAD and COMMIT_EDITMSG)."""
    for d, dirs, files in os.walk(root, topdown=False, followlinks=False):
        if ".git" in Path(d).relative_to(root).parts:
            continue
        for f in files:
            yield Path(d) / f
        for s in dirs:
            if s != ".git":
                yield Path(d) / s


def renamed(path: Path, new: str) -> Path:
    name = path.name
    for a, b in pairs(new):
        name = name.replace(a, b)
    return path.with_name(name)


QUIET = False


def say(text: str) -> None:
    if not QUIET:
        print(text)


def convert(root: Path, new: str, dry: bool) -> int:
    for path in walk(root):  # every collision refused before anything is written
        target = renamed(path, new)
        if target != path and target.exists():
            raise SystemExit(f"REFUSED: {target.relative_to(root)} exists; nothing converted")
    changed = 0
    for path in walk(root):
        if path.is_file() and not path.is_symlink():
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            after = text
            for a, b in pairs(new):
                after = after.replace(a, b)
            if after != text:
                changed += 1
                for n, (x, y) in enumerate(zip(text.split("\n"), after.split("\n")), 1):
                    if x != y:
                        say(f"{path.relative_to(root)}:{n}: {x.strip()}  =>  {y.strip()}")
                if not dry:
                    path.write_text(after, encoding="utf-8")
    for path in walk(root):
        target = renamed(path, new)
        if target != path:
            say(f"rename {path.relative_to(root)}  =>  {target.relative_to(root)}")
            changed += 1
            if not dry:
                path.rename(target)
    return changed


def leftovers(root: Path) -> list[str]:
    out = []
    forms = [f.encode() for f in module_name.forms(OLD)]
    for path in walk(root):
        rel = path.relative_to(root)
        if any(f in path.name for f in module_name.forms(OLD)):
            out.append(f"{rel}: named with the old name")
        if path.is_file() and not path.is_symlink():
            data = path.read_bytes()
            for n, line in enumerate(data.split(b"\n"), 1):
                if any(f in line for f in forms):
                    out.append(f"{rel}:{n}: names the old module")
    return out


# The MySQL rule (F2). Parameter names from the two classes' signatures: cf477c6's mysql_server = today's
# mariadb_server (root_pw, rw_user, rw_hash, ro_user, ro_hash, custom_mysqld_configs, custom_mariadb_configs,
# generate_certificates); 874f854's mysql_server (root_pw, ssl_chain, ssl_key, ssl_cert, base_dir, version).
OLD_API_ONLY = {"rw_user", "rw_hash", "ro_user", "ro_hash", "custom_mysqld_configs", "custom_mariadb_configs",
                "generate_certificates"}
NEW_API_ONLY = {"ssl_chain", "ssl_key", "ssl_cert", "base_dir", "version"}
PP_SUFFIXES = {".pp"}
DATA_SUFFIXES = {".yaml", ".yml", ".json"}


def _names() -> str:
    return "|".join(re.escape(n) for n in {OLD, module_name.MODULE})


def _resource_decls(text: str):
    """(start, end, header span, parameter names) of each resource-like `class { '<mod>::mysql_server': ... }`."""
    head = re.compile(r"class\s*\{\s*(['\"])(?:::)?(?:%s)::mysql_server\1\s*:" % _names())
    for m in head.finditer(text):
        depth, i = 0, m.start()
        for i in range(text.index("{", m.start()), len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    break
        body = text[m.end():i]
        yield m.start(), i, (m.start(), m.end()), set(re.findall(r"\b([a-z_][a-z0-9_]*)\s*=>", body))


def _include_decls(text: str):
    return list(re.finditer(r"\b(?:include|require|contain)\s+(?:::)?(?:%s)::mysql_server\b" % _names(), text))


def _hiera_keys(text: str):
    return list(re.finditer(r"(?:%s)::mysql_server::([a-z_][a-z0-9_]*)" % _names(), text))


def mysql_scan(root: Path) -> dict:
    """Every mysql_server declaration under root and its API: per resource-like declaration from its own parameters;
    for the include forms from the parameters Hiera under root gives the class."""
    hiera_params: set[str] = set()
    decls = []  # (path, line, kind, params, api)
    for path in walk(root):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if path.suffix in DATA_SUFFIXES:
            hiera_params |= {m.group(1) for m in _hiera_keys(text)}
        if path.suffix in PP_SUFFIXES:
            for start, _e, _h, params in _resource_decls(text):
                decls.append((path, text.count("\n", 0, start) + 1, "class", params))
            for m in _include_decls(text):
                decls.append((path, text.count("\n", 0, m.start()) + 1, "include", None))

    def api(params: set[str]) -> str:
        old, new = params & OLD_API_ONLY, params & NEW_API_ONLY
        return "both" if old and new else "new" if new else "old"
    out = []
    for path, line, kind, params in decls:
        seen = params if params is not None else hiera_params
        out.append({"path": path, "line": line, "kind": kind, "params": sorted(seen), "api": api(seen)})
    return {"decls": out, "hiera_api": api(hiera_params) if hiera_params else None, "hiera_params": sorted(hiera_params)}


def mysql_problems(root: Path) -> list[str]:
    scan, out = mysql_scan(root), []
    for d in scan["decls"]:
        rel = d["path"].relative_to(root)
        if d["api"] == "old":
            out.append(f"{rel}:{d['line']}: mysql_server declared with the old API (parameters seen: "
                       f"{', '.join(d['params']) or 'none'}): it is mariadb_server now")
        elif d["api"] == "both":
            out.append(f"{rel}:{d['line']}: mysql_server with parameters of both APIs ({', '.join(d['params'])}): "
                       "decide by hand")
    if scan["hiera_api"] == "old" and not scan["decls"]:
        out.append(f"Hiera sets mysql_server's old-API parameters ({', '.join(scan['hiera_params'])}): "
                   "they are mariadb_server's now")
    return out


def mysql_convert(root: Path, dry: bool) -> int:
    """Old-API mysql_server -> mariadb_server (declarations, their files' references, Hiera keys). Returns changes."""
    scan = mysql_scan(root)
    if any(d["api"] == "both" for d in scan["decls"]):
        return 0  # left for `check` to report; nothing guessed
    to_convert = {d["path"] for d in scan["decls"] if d["api"] == "old"}
    # Hiera keys move when they are old-API ones, or (root_pw only) when every declaration under root is old-API
    hiera_old = bool(set(scan["hiera_params"]) & OLD_API_ONLY) or (
        bool(to_convert) and not any(d["api"] == "new" for d in scan["decls"]))
    ref = re.compile(r"((?:%s)|(?:%s))::(?:mysql_server|Mysql_server)\b" % (
        _names(), "|".join(re.escape(n[:1].upper() + n[1:]) for n in {OLD, module_name.MODULE})))
    changed = 0
    for path in walk(root):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(root)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        after = text
        if path in to_convert:
            after = ref.sub(lambda m: m.group(1) + ("::Mariadb_server" if m.group(0).endswith("Mysql_server")
                                                    else "::mariadb_server"), text)
        elif path.suffix in DATA_SUFFIXES and hiera_old:
            after = re.sub(r"((?:%s))::mysql_server::" % _names(), r"\1::mariadb_server::", text)
        if after != text:
            changed += 1
            for n, (x, y) in enumerate(zip(text.split("\n"), after.split("\n")), 1):
                if x != y:
                    say(f"{rel}:{n}: mysql_server -> mariadb_server (the old API)")
            if not dry:
                path.write_text(after, encoding="utf-8")
    return changed


# HQ 2026-12-17 ruling 5: the firewall type as the node files use it. puppetlabs-firewall 8 (the module's pin) dropped
# `action` for `jump`; of the parameters the node files give firewall resources (proto, dport, action, source, chain;
# counted by the existing filter, 2026-12-17), it is the only one renamed or dropped, and no dport value uses the old
# `a-b` range form. Inside a `firewall { ... }` body, `action =>` becomes `jump =>` (values unchanged: the module's
# own classes made the same translation). `check` reports a leftover.
FIREWALL_BODY = re.compile(r"\bfirewall\s*\{")
ACTION = re.compile(r"(?<![\w$])action(\s*=>)")


def firewall_bodies(text: str):
    """(start, end) of every `firewall { ... }` body."""
    for m in FIREWALL_BODY.finditer(text):
        depth, j = 1, m.end()
        while j < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            j += 1
        yield m.end(), j - 1


def firewall_scan(root: Path) -> list[tuple[Path, int]]:
    out = []
    for path in walk(root):
        if not path.is_file() or path.is_symlink() or path.suffix != ".pp":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for a, b in firewall_bodies(text):
            for m in ACTION.finditer(text, a, b):
                out.append((path, text.count("\n", 0, m.start()) + 1))
    return out


def firewall_problems(root: Path) -> list[str]:
    return [f"{p.relative_to(root)}:{n}: firewall `action` (puppetlabs-firewall 8: `jump`)" for p, n in firewall_scan(root)]


def firewall_convert(root: Path, dry: bool) -> int:
    changed = 0
    for path in sorted({p for p, _ in firewall_scan(root)}):
        text = path.read_text(encoding="utf-8")
        spans = list(firewall_bodies(text))
        out, pos = [], 0
        for a, b in spans:
            out.append(text[pos:a])
            out.append(ACTION.sub(r"jump\1", text[a:b]))
            pos = b
        out.append(text[pos:])
        after = "".join(out)
        if after != text:
            changed += 1
            say(f"{path.relative_to(root)}: firewall action -> jump")
            if not dry:
                path.write_text(after, encoding="utf-8")
    return changed


# HQ 2026-12-19 (5) item 4 (fleet compile labels m011, m069; cutover row 26): OpenVox 8 refuses a class and a node
# statement of one name ("Node '<n>' is already defined; cannot be redefined as a class"). Only a node name that is a
# valid class name can clash (an FQDN cannot). The class is renamed by adding `_config`; the node statement stays.
NODE_STMT = re.compile(r"^\s*node\s+((?:['\"][^'\"]+['\"]\s*,?\s*)+)", re.M)
CLASS_NAME = re.compile(r"[a-z][a-z0-9_]*")
SUFFIX = "_config"


def pp_texts(root: Path):
    for path in walk(root):
        if path.is_file() and not path.is_symlink() and path.suffix == ".pp":
            try:
                yield path, path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue


def node_names(root: Path) -> set[str]:
    names: set[str] = set()
    for _, text in pp_texts(root):
        for m in NODE_STMT.finditer(text):
            names |= set(re.findall(r"['\"]([^'\"]+)['\"]", m.group(1)))
    return {n for n in names if CLASS_NAME.fullmatch(n)}


def node_class_patterns(name: str) -> list[re.Pattern]:
    """Every place a class of this top-level name is defined, declared or referenced: group `pre` is the text before
    the name, the name follows it."""
    n = re.escape(name)
    return [re.compile(rf"(?P<pre>^\s*class\s+(?:::)?){n}(?=\s*[({{])", re.M),
            re.compile(rf"(?P<pre>\b(?:include|require|contain)\s+['\"]?(?:::)?){n}(?=['\"]?(?![\w:]))"),
            re.compile(rf"(?P<pre>\bclass\s*\{{\s*['\"](?:::)?){n}(?=['\"]\s*:)"),
            re.compile(rf"(?P<pre>\bClass\[\s*['\"](?:::)?){n}(?=['\"]\s*\])")]


def node_class_scan(root: Path) -> list[tuple[Path, int, re.Match]]:
    out = []
    names = node_names(root)
    for path, text in pp_texts(root):
        for name in names:
            for pat in node_class_patterns(name):
                for m in pat.finditer(text):
                    out.append((path, text.count("\n", 0, m.start()) + 1, m))
    return out


def node_class_problems(root: Path) -> list[str]:
    return [f"{p.relative_to(root)}:{n}: a class named like a node statement (OpenVox 8: rename the class, add {SUFFIX})"
            for p, n, _ in node_class_scan(root)]


def node_class_convert(root: Path, dry: bool) -> int:
    names = node_names(root)
    changed = 0
    for path, text in pp_texts(root):
        after = text
        for name in names:
            for pat in node_class_patterns(name):
                after = pat.sub(lambda m, name=name: m.group("pre") + name + SUFFIX, after)
        if after != text:
            changed += 1
            say(f"{path.relative_to(root)}: a class named like a node statement -> <name>{SUFFIX}")
            if not dry:
                path.write_text(after, encoding="utf-8")
    return changed


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("convert", "check") or not Path(argv[1]).is_dir():
        print(__doc__)
        return 2
    root = Path(argv[1])
    global QUIET
    QUIET = "--quiet" in argv
    if argv[0] == "check":
        found = leftovers(root) + mysql_problems(root) + firewall_problems(root) + node_class_problems(root)
        for line in found:
            say(line)
        print(f"CONVERSION CHECK {'FAIL' if found else 'PASS'}: {len(found)} leftover(s) under {root}")
        return 1 if found else 0
    new = argv[argv.index("--to") + 1] if "--to" in argv else module_name.MODULE
    if new == OLD:
        print(f"REFUSED: the target name is the old one ({OLD}); give --to <new name> before the rename")
        return 2
    n = convert(root, new, "--dry-run" in argv)
    if "--dry-run" not in argv:
        n += mysql_convert(root, False)
        n += firewall_convert(root, False)
        n += node_class_convert(root, False)
    else:  # the rename was not written: report the MySQL rule on what the names would become
        n += sum(1 for d in mysql_scan(root)["decls"] if d["api"] == "old")
        n += len({p for p, _ in firewall_scan(root)})
        n += len({p for p, _, _ in node_class_scan(root)})
    print(f"{'would change' if '--dry-run' in argv else 'changed'} {n} file(s) or name(s) under {root}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
