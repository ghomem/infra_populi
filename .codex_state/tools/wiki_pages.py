#!/usr/bin/env python3
"""The wiki's generated pages, printed as Markdown from the repository itself (HQ 2026-12-25 (2): "Generated pages
(the class table, the Hiera reference) come from a tool in the repository, not from hand").

  wiki_pages.py classes [--repo DIR] [--approval FILE]   the class table: every class and define, what it does, and
                                                          where the behaviour suite verified it
  wiki_pages.py hiera   [--repo DIR]                      the Hiera reference: every key the module looks up

Sources (nothing else is read):
  classes  manifests/*.pp (class or define; its "### Purpose" comment), spec/behaviour/checks/<class>.yml (purpose, the
           node kinds of its runs), .codex_state/approval_report.md (the behaviour state per class, on the default
           platform and on 26.04; the accepted findings; retired classes) and .codex_state/lab/nodes.yml (each kind's OS).
  hiera    every lookup() call in manifests/*.pp (its key names, default and the class that makes it) and
           util/master/common.yaml.template (what the master installer writes).
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

DEFAULT_REPO = Path(__file__).resolve().parents[2]

# ------------------------------------------------------------------ Puppet literals (enough for lookup()'s arguments)


class Var(str):
    """A Puppet variable reference, kept as its text ($name or ${name}...)."""


class Bare(str):
    """A bare word (a type such as String, a function name)."""


def _parse(text, i):
    """One Puppet literal at text[i:] (after whitespace): string, array, hash, number, boolean, variable or bare word.
    Returns (value, next index)."""
    while i < len(text) and text[i].isspace():
        i += 1
    c = text[i]
    if c in "'\"":
        j, out = i + 1, []
        while text[j] != c:
            if text[j] == "\\" and text[j + 1] in (c, "\\"):
                j += 1
            out.append(text[j])
            j += 1
        s = "".join(out)
        return (s if c == "'" else _interpolated(s)), j + 1
    if c == "[":
        items, i = [], i + 1
        while True:
            while text[i].isspace() or text[i] == ",":
                i += 1
            if text[i] == "]":
                return items, i + 1
            v, i = _parse(text, i)
            items.append(v)
    if c == "{":
        d, i = {}, i + 1
        while True:
            while text[i].isspace() or text[i] == ",":
                i += 1
            if text[i] == "}":
                return d, i + 1
            k, i = _parse(text, i)
            m = re.compile(r"\s*=>").match(text, i)
            i = m.end()
            v, i = _parse(text, i)
            d[str(k)] = v
    if c == "$":
        m = re.compile(r"\$(\{[^}]*\}|[A-Za-z0-9_:]+)(\[[^\]]*\])*").match(text, i)
        return Var(m.group(0)), m.end()
    m = re.compile(r"-?\d+(\.\d+)?").match(text, i)
    if m:
        return (float(m.group(0)) if m.group(1) else int(m.group(0))), m.end()
    m = re.compile(r"[A-Za-z_][A-Za-z0-9_:]*").match(text, i)
    if m:
        w = m.group(0)
        consts = {"true": True, "false": False, "undef": None}
        return (consts[w] if w in consts else Bare(w)), m.end()
    raise ValueError(f"cannot parse at {text[i:i + 30]!r}")


def _interpolated(s):
    """A double-quoted string: interpolations kept as text, marked when present."""
    return Var(s) if "$" in s else s


def call_args(text, start):
    """The arguments of the call whose '(' is at text[start]: (list of values, index after ')')."""
    args, i = [], start + 1
    while True:
        while text[i].isspace() or text[i] == ",":
            i += 1
        if text[i] == ")":
            return args, i + 1
        v, i = _parse(text, i)
        args.append(v)


def strip_comments(text):
    """The manifest with every '#' comment blanked (outside strings), keeping offsets and line numbers."""
    out, i, quote = [], 0, None
    while i < len(text):
        c = text[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < len(text):
                out.append(text[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "'\"":
            quote = c
            out.append(c)
        elif c == "#":
            while i < len(text) and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def simple_assignments(code):
    """$name = <one literal or expression on one line>, as {name: right-hand text} (the first one of each name)."""
    found = {}
    for m in re.finditer(r"^\s*\$([a-z_][a-z0-9_]*)\s*=\s*(.+?)\s*$", code, re.M):
        found.setdefault(m.group(1), m.group(2))
    return found


def resolve(name, assigns):
    """A key name with ${clientcert} as <certname>, and a variable assigned a quoted constant in the same file replaced
    by that constant; any other variable stays as <$name>."""
    def sub(m):
        var = m.group(1) or m.group(2)
        if var in ("clientcert", "trusted['certname']", "facts['clientcert']"):
            return "<certname>"
        lit = re.fullmatch(r"'([^'$]*)'|\"([^\"$]*)\"", assigns.get(var, ""))
        return next(g for g in lit.groups() if g is not None) if lit else f"<${var}>"
    return re.sub(r"\$\{([^}]*)\}|\$([a-z_][a-z0-9_]*)", sub, name)


def manifest_lookups(path):
    """Every lookup() in one manifest: dicts {names, default (or MISSING), line}."""
    text = path.read_text()
    code = strip_comments(text)
    assigns = simple_assignments(code)
    found = []
    for m in re.finditer(r"\blookup\s*\(", code):
        args, _ = call_args(code, m.end() - 1)
        if not args:
            continue
        default = MISSING
        first = args[0]
        if isinstance(first, dict):
            names = first.get("name")
            if "default_value" in first:
                default = first["default_value"]
        else:
            names = first
            if len(args) >= 4:
                default = args[3]
        names = names if isinstance(names, list) else [names]
        if isinstance(default, Var) and default.startswith("$") and not default.startswith("${"):
            rhs = assigns.get(default[1:].split("[")[0])
            default = Var(rhs) if rhs else default
        found.append({"names": [resolve(str(n), assigns) for n in names], "default": default,
                      "line": code.count("\n", 0, m.start()) + 1})
    return found


class _Missing:
    def __repr__(self):
        return "MISSING"


MISSING = _Missing()

# ------------------------------------------------------------------ manifests and check sets


def manifest_kind(path):
    m = re.search(r"^\s*(class|define)\s+[a-z_:]+", strip_comments(path.read_text()), re.M)
    return m.group(1) if m else "class"


def manifest_purpose(path):
    """The comment line(s) under '### Purpose', joined."""
    lines = path.read_text().splitlines()
    for n, line in enumerate(lines):
        if line.startswith("### Purpose"):
            out = []
            for nxt in lines[n + 1:]:
                if not nxt.startswith("#") or nxt.startswith("###"):
                    break
                out.append(nxt.lstrip("#").strip())
            return " ".join(x for x in out if x)
    return ""


def first_clause(text, limit=120):
    """The first clause of a purpose: parentheses dropped, cut at the first ': ', '; ' or sentence end; a short label
    before ': ' ("A base firewall: ...") keeps the clause after it. Then cut at a word boundary within LIMIT
    characters."""
    t = " ".join(str(text).split())
    while True:
        u = re.sub(r"\s*\([^()]*\)", "", t)
        if u == t:
            break
        t = u
    parts = re.split(r"(:\s|;\s|\.\s|\.$)", t, maxsplit=2)
    out = parts[0].strip()
    if len(parts) > 2 and parts[1].startswith(":") and len(out) < 40 and parts[2]:
        out = f"{out}: {parts[2].strip()}"
    if len(out) > limit:
        cut = out[:limit]
        for sep in (", ", " "):
            k = cut.rfind(sep)
            if k > limit // 2:
                cut = cut[:k]
                break
        out = cut.rstrip(",") + " …"
    return out


def set_kinds(check_set):
    """The node kinds a check set's runs use beyond the default variant's: apply.node and every variant's node."""
    kinds = set()
    apply = check_set.get("apply") or {}
    if apply.get("node"):
        kinds.add(apply["node"])
    for v in check_set.get("variants") or []:
        if v.get("node"):
            kinds.add(v["node"])
    return kinds


# ------------------------------------------------------------------ the approval report


def approval(path):
    """{class: {kinds, default, p2604}}, findings [(class, check, variant)], retired [names], by_hand [names]."""
    text = path.read_text()
    rows = {}
    sect = text.split("## One row per class", 1)[1].split("\n## ", 1)[0]
    for line in sect.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5 or cells[0] in ("class", "") or set(cells[0]) <= set("-:"):
            continue
        rows[cells[0]] = {"kinds": {k.strip() for k in cells[2].split("+") if k.strip()},
                          "default": cells[3], "p2604": cells[4]}
    findings = []
    fsect = text.split("### Behaviour findings", 1)[1].split("\n### ", 1)[0] if "### Behaviour findings" in text else ""
    for m in re.finditer(r"^- \*\*([a-z0-9_]+)\*\* — ([a-z0-9-]+)(?: \(variant ([a-z0-9_-]+)\))?", fsect, re.M):
        findings.append((m.group(1), m.group(2), m.group(3)))
    retired = re.findall(r"Retired: ([a-z0-9_, ]+)\.", text)
    by_hand = re.findall(r"Owner-validated: ([a-z0-9_, ]+)\.", text)
    split = lambda xs: [x.strip() for x in ",".join(xs).split(",") if x.strip()]
    return rows, findings, split(retired), split(by_hand)


# ------------------------------------------------------------------ the class table

STATE = {"pass": "verified", "deferred": "not yet (needs an outside service)", "stale": "re-check pending",
         "not-run": "—", "": "—"}


def class_table(repo, approval_file=None):
    repo = Path(repo)
    nodes = yaml.safe_load((repo / ".codex_state/lab/nodes.yml").read_text())
    family = {k: v.get("os_family") for k, v in nodes["nodes"].items()}
    rows, findings, retired, by_hand = approval(Path(approval_file) if approval_file else
                                                repo / ".codex_state/approval_report.md")
    out = [
        "# Classes",
        "",
        "<!-- Generated by `python3 .codex_state/tools/wiki_pages.py classes` from the repository; do not edit by hand. -->",
        "",
        "Every class and define of infra_populi, what it does, and where the module's behaviour suite verified it: the "
        "class applied by an OpenVox 8 agent on a fresh machine of that release, then checked from outside. "
        "\"verified\" means every check passed; \"—\" means the suite does not run the class there (RHEL 9: no RHEL "
        "run; Ubuntu: a class for RHEL only).",
        "",
        "| class | type | what it does | Ubuntu 24.04 | RHEL 9 | Ubuntu 26.04 |",
        "|---|---|---|---|---|---|",
    ]
    known = []
    for pp in sorted((repo / "manifests").glob("*.pp")):
        name = pp.stem
        sfile = repo / "spec/behaviour/checks" / f"{name}.yml"
        cset = yaml.safe_load(sfile.read_text()) if sfile.exists() else {}
        what = first_clause(cset.get("purpose") or manifest_purpose(pp) or "")
        row = rows.get(name)
        if row is None:
            state = "validated by hand" if name in by_hand else "—"
            out.append(f"| {name} | {manifest_kind(pp)} | {what} | {state} | — | — |")
            continue
        kinds = row["kinds"] | set_kinds(cset)
        on_rhel = any(family.get(k) == "RedHat" for k in kinds)
        on_ubuntu = any(family.get(k) == "Debian" for k in kinds)
        mine = [f for f in findings if f[0] == name]
        cols = {}
        for col, applies in (("u24", on_ubuntu), ("rhel", on_rhel)):
            if not applies:
                cols[col] = "—"
            elif row["default"] == "finding":
                hit = any((family.get(variant_node(cset, f[2])) == "RedHat") == (col == "rhel") for f in mine)
                cols[col] = "verified, with a known finding" if hit else "verified"
            else:
                cols[col] = STATE.get(row["default"], row["default"])
        p = row["p2604"]
        cols["u26"] = "verified, with a known finding" if p == "finding" else STATE.get(p, p)
        if not on_ubuntu:
            cols["u26"] = "—"
        for f in mine:
            where = "RHEL 9" if family.get(variant_node(cset, f[2])) == "RedHat" else "Ubuntu"
            known.append(f"- **{name}** ({where}): `{f[1]}`")
        out.append(f"| {name} | {manifest_kind(pp)} | {what} | {cols['u24']} | {cols['rhel']} | {cols['u26']} |")
    if known:
        out += ["", "## Known findings", "",
                "Accepted as known: on that release the behaviour the check names differs from what the class intends.", "",
                *known]
    if retired:
        out += ["", "## Retired", "", *[f"- **{r}**: removed from the module; a node that still declares it fails to "
                                        "compile (see [[Moving from puppet_infrastructure to infra_populi]])."
                                        for r in retired]]
    return "\n".join(out) + "\n"


def variant_node(cset, variant):
    """The node kind of a set's variant (None: the default variant), from the set."""
    for v in cset.get("variants") or []:
        if v.get("name") == variant and v.get("node"):
            return v["node"]
    return (cset.get("apply") or {}).get("node") or "ubuntu"


# ------------------------------------------------------------------ the Hiera reference


def fmt_default(d):
    if d is MISSING:
        return "**required**"
    if isinstance(d, bool):
        return f"`{str(d).lower()}`"
    if d is None:
        return "`undef`"
    if isinstance(d, Var):
        return f"`{d}`"
    if isinstance(d, str):
        return f"`'{d}'`"
    return f"`{d}`"


def template_keys(repo):
    """{key: 'set' | 'commented'} for util/master/common.yaml.template; @@CERTNAME@@ becomes <certname>."""
    keys = {}
    path = Path(repo) / "util/master/common.yaml.template"
    if not path.exists():
        return keys
    for line in path.read_text().splitlines():
        line = line.replace("@@MAIL_ON@@", "")
        m = re.match(r"^(#\s?)?((?:(?:@@CERTNAME@@|<certname>)::)?[a-z_][a-z0-9_]*(?:::[a-z_][a-z0-9_]*)+):(\s|$)", line)
        if m:
            key = m.group(2).replace("@@CERTNAME@@", "<certname>")
            keys.setdefault(key, "commented" if m.group(1) else "set")
    return keys


def hiera_reference(repo):
    repo = Path(repo)
    keys = {}
    for pp in sorted((repo / "manifests").glob("*.pp")):
        for lk in manifest_lookups(pp):
            names = lk["names"]
            per_node = [n for n in names if n.startswith("<certname>::")]
            generic = [n for n in names if not n.startswith("<certname>::")]
            for key in generic or per_node[:1]:
                e = keys.setdefault(key, {"readers": set(), "defaults": set(), "per_node": set(),
                                          "only_per_node": not generic})
                e["readers"].add(pp.stem)
                e["defaults"].add(fmt_default(lk["default"]))
                e["per_node"].update(p for p in per_node if p != key)
    tkeys = template_keys(repo)
    out = [
        "# Hiera reference",
        "",
        "<!-- Generated by `python3 .codex_state/tools/wiki_pages.py hiera` from the repository; do not edit by hand. -->",
        "",
        "Use this page when a node fails to compile on a missing key (the agent's error names it), or when you want to "
        "change a default and need the key's name.",
        "",
        "Every Hiera key infra_populi looks up, the classes that read it, and its default. A **required** key has no "
        "default: a node that declares one of its classes fails to compile without it. Some required keys are read on "
        "one branch only (one OS family, or when a parameter turns a feature on), so a node that does not take that "
        "branch does not need them. A key with a `<certname>::` "
        "form is read for one node first (`<certname>` is the node's certificate name), then in its plain form. The "
        "master installer writes the keys marked \"written\" into "
        "`/etc/puppetlabs/code/environments/production/data/common.yaml`; \"commented\" means the line is there, "
        "commented out, with the default.",
        "",
        "| key | default | read by | for one node | installer |",
        "|---|---|---|---|---|",
    ]
    for key in sorted(keys, key=lambda k: (k.split("::")[0] if not k.startswith("<") else k.split("::")[1], k)):
        e = keys[key]
        node = ", ".join(f"`{p}`" for p in sorted(e["per_node"])) or ("only this form" if e["only_per_node"] else "")
        inst = {"set": "written", "commented": "commented"}.get(tkeys.get(key), "")
        out.append(f"| `{key}` | {' or '.join(sorted(e['defaults']))} | {', '.join(sorted(e['readers']))} | {node} | {inst} |")
    module_keys = sorted(k for k in tkeys if k not in keys and not k.startswith("<certname>"))
    if module_keys:
        out += ["", "## Keys of other modules in the installer's file", "",
                "These are parameters of Forge modules' classes (Hiera's automatic parameter lookup), not read by "
                "infra_populi itself. The installer writes them; `util/master/common.yaml.template` says why.", "",
                *[f"- `{k}` ({'written' if tkeys[k] == 'set' else 'commented'})" for k in module_keys]]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("page", choices=("classes", "hiera"))
    ap.add_argument("--repo", default=str(DEFAULT_REPO))
    ap.add_argument("--approval", help="the approval report to read (default: the repository's)")
    a = ap.parse_args(argv)
    sys.stdout.write(class_table(a.repo, a.approval) if a.page == "classes" else hiera_reference(a.repo))
    return 0


if __name__ == "__main__":
    sys.exit(main())
