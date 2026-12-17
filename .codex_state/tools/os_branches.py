#!/usr/bin/env python3
"""The OS-conditional branches of a class, and which row of its check set exercises each (HQ 2026-12-02 rulings on the
canary stop, ruling 3).

  os_branches.py list <class>              every OS-family and OS-release branch of the class's baseline manifest and
                                           the templates it uses, with the lab node kinds that take each arm
  os_branches.py coverage <class> [--platform <name>]
                                           the same, with each arm's coverage by the class's check set: exercised (a
                                           check of a row citing the arm's lines runs on a node kind that takes the
                                           arm), named by an open row (one naming the arm's platform, or for
                                           an arm no lab kind takes, the missing node kind), in a deferred set,
                                           taken on no lab node kind, or NOT COVERED
  os_branches.py table [--catalogs <debian dir> <redhat dir>] [<class>...]
                                           the sweep's table for HQ (default: every set), optionally with the
                                           difference between each class's Debian and RedHat compiled catalogs

A branch is an `if`/`elsif`/`unless`/`else` chain, a `case` or a selector whose condition reads an OS fact
(`$facts['os'][...]`, the legacy `$::osfamily`/`$::operatingsystem*`/`$::lsbdist*`, a local variable set from one, and
`@`/`scope` reads of them in a template). The lines are the baseline's (the class's pin, baseline.py), which is what
the rows' `from` and the checks' `derived_from` cite. A branch only in the current code (a local change) is listed as
such. Which node kinds take an arm is evaluated from each kind's OS facts in .codex_state/lab/nodes.yml (os_family,
os_name, os_release, os_codename); a condition the evaluator cannot decide is shown as undecided, never as taken.

The review tool hands this list to the reviewer: `phase3.py spot` prints `coverage` as its last section, and
`phase3.py verdict` records it with the review (ruling 3: a standing input of the coverage step).
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))

import baseline  # noqa: E402
import module_name  # noqa: E402

# ------------------------------------------------------------------ OS facts

# Facter paths the conditions read, and the legacy top-scope names of the same facts.
FACT_KEYS = {"family", "name", "release.major", "release.full", "distro.codename"}
LEGACY = {"osfamily": "family", "operatingsystem": "name", "operatingsystemmajrelease": "release.major",
          "operatingsystemrelease": "release.full", "lsbdistcodename": "distro.codename",
          "lsbdistrelease": "release.full", "lsbmajdistrelease": "release.major"}
FACT_RE = re.compile(
    r"""(?:\$(?:::)?facts|@facts|scope\[['"](?:::)?facts['"]\])\[['"]os['"]\]((?:\[['"]\w+['"]\])+)"""
    r"""|(?:\$(?:::)?|@|scope\[['"](?:::)?)(""" + "|".join(LEGACY) + r""")\b(?:['"]\])?""")


def fact_key(m: re.Match) -> str | None:
    if m.group(2):
        return LEGACY[m.group(2)]
    key = ".".join(re.findall(r"\w+", m.group(1)))
    return key if key in FACT_KEYS else None


def kind_facts(node: dict) -> dict:
    """A node kind's OS facts as Facter reports them (os.family, os.name, os.release.major/full, os.distro.codename);
    a fact the inventory does not give is unknown (None)."""
    rel = node.get("os_release")
    return {"family": node.get("os_family"), "name": node.get("os_name"), "release.major": rel,
            "release.full": rel, "distro.codename": node.get("os_codename")}


# ------------------------------------------------------------------ masking (structure without strings and comments)

def mask(text: str) -> str:
    """The text with comment and string contents blanked (newlines kept), so braces and keywords are structural."""
    out, i, n = list(text), 0, len(text)
    while i < n:
        c = text[i]
        if c == "#":
            while i < n and text[i] != "\n":
                out[i] = " "
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            while i < n and not text.startswith("*/", i):
                out[i] = out[i] if text[i] == "\n" else " "
                i += 1
            if i < n:
                out[i] = out[i + 1] = " "
                i += 2
        elif c in "'\"":
            i += 1
            while i < n and text[i] != c:
                if text[i] == "\\":
                    out[i] = " "
                    i += 1
                if i < n and text[i] != "\n":
                    out[i] = " "
                i += 1
            i += 1
        elif c == "/" and re.search(r"[=!]~\s*$", text[max(0, i - 12):i]):  # a regex literal after =~ / !~
            i += 1
            while i < n and text[i] not in "/\n":
                out[i] = " "
                i += 1
            i += 1
        else:
            i += 1
    return "".join(out)


def match_brace(masked: str, i: int) -> int:
    """The index of the brace closing the one at i."""
    depth = 0
    for j in range(i, len(masked)):
        if masked[j] == "{":
            depth += 1
        elif masked[j] == "}":
            depth -= 1
            if depth == 0:
                return j
    return len(masked) - 1


def line_of(text: str, i: int) -> int:
    return text.count("\n", 0, i) + 1


# ------------------------------------------------------------------ branches

@dataclass
class Arm:
    label: str             # `if <cond>`, `elsif <cond>`, `else`, `case <expr>: 'RedHat'`, ...
    start: int             # first line (the condition's line)
    end: int               # last line of its body
    test: tuple            # ("if", cond) | ("not", [conds before]) | ("case", expr, labels)
    taken: dict = field(default_factory=dict)   # kind -> True | False | None (undecided)


@dataclass
class Branch:
    path: str
    kind: str              # if | case | selector
    line: int
    reads: list            # the OS facts the condition reads
    arms: list
    guards: list = field(default_factory=list)   # enclosing non-OS conditions: "line N: <cond>"
    local_change: bool = False
    cond: str = ""         # the condition or the case/selector expression


def aliases(text: str) -> dict:
    """Local variables set from an OS fact: `$os_family = $facts['os']['family']` -> {'os_family': 'family'}; and
    (2026-12-14, HQ 2026-12-14 (3) ruling 2) variables set on one line from an expression that reads one, such as local
    change #45's `$native_password_plugin = $facts['os']['name'] == 'Ubuntu' and versioncmp(...) > 0` ->
    {'native_password_plugin': ('expr', '<the expression>')}, decided where they are read."""
    out: dict = {}
    assigns = list(re.finditer(r"^\s*\$(\w+)\s*=\s*(\S.*?)\s*$", text, re.M))
    for m in assigns:
        f = FACT_RE.fullmatch(m.group(2))
        if f and fact_key(f):
            out[m.group(1)] = fact_key(f)
    for m in assigns:
        name, expr = m.group(1), m.group(2)
        if name in out or expr.endswith(("{", "(", "[", ",", "?")) or "?" in expr:
            continue  # a multi-line value, or a selector (puppet_branches lists those itself)
        if FACT_RE.search(expr) or any(re.search(rf"\$(?:::)?{re.escape(a)}\b", expr) for a in out):
            out[name] = ("expr", expr)
    return out


def _var_names(cond: str) -> list[str]:
    """The variables a condition reads: `$x`, `$::x`, and a template's `@x`."""
    return re.findall(r"(?:\$(?:::)?|@)(\w+)", cond)


def os_reads(cond: str, alias: dict, _seen: frozenset = frozenset()) -> list[str]:
    reads = [k for m in FACT_RE.finditer(cond) if (k := fact_key(m))]
    for v in _var_names(cond):
        if v in alias and v not in _seen:
            a = alias[v]
            reads += os_reads(a[1], alias, _seen | {v}) if isinstance(a, tuple) else [a]
    return sorted(set(reads))


def puppet_branches(path: str, text: str) -> list[Branch]:
    masked = mask(text)
    alias = aliases(text)
    found: list[tuple[int, int, Branch | None, str]] = []   # (start, end, OS branch or None, condition)
    for m in re.finditer(r"\b(if|unless|case)\b", masked):
        if m.start() and masked[m.start() - 1] in "$@_:":
            continue
        if re.match(r"\s*=>", masked[m.end():]):  # a resource attribute (an exec's `unless =>`), not a conditional
            continue
        word, i = m.group(1), m.end()
        brace = masked.find("{", i)
        if brace < 0:
            continue
        cond = text[i:brace].strip()
        if word == "case":
            close = match_brace(masked, brace)
            arms, labels = [], []
            body = masked[brace + 1:close]
            for a in re.finditer(r"([^{}:]+?):\s*\{", body):  # depth-1 arms: `<labels>: {`
                start = brace + 1 + a.start(1)
                if depth_at(masked, brace + 1, start) != 0:
                    continue
                ob = brace + 1 + a.end() - 1
                lab = [x.strip() for x in split_top(re.sub(r"#[^\n]*", "", text[start:ob - 1]).rstrip().rstrip(":"))]
                labels.append(lab)
                arms.append(Arm(f"case {cond}: {', '.join(lab)}", line_of(text, start),
                                line_of(text, match_brace(masked, ob)), ("case", cond, lab, list(labels[:-1]))))
            reads = os_reads(cond, alias)
            found.append((brace, close, Branch(path, "case", line_of(text, m.start()), reads, arms, cond=cond)
                          if reads else None, arms))
            continue
        if word == "if" and re.search(r"\belse\s*$", masked[max(0, m.start() - 12):m.start()]):
            continue
        # an if/unless chain with its elsif/else arms
        arms, conds, j = [], [], m.start()
        start_line = line_of(text, m.start())
        neg = word == "unless"
        close = match_brace(masked, brace)
        arms.append(Arm(f"{word} {cond}", start_line, line_of(text, close), ("not" if neg else "if", cond, [])))
        conds.append(("unless" if neg else "if", cond))
        end = close
        while True:
            rest = masked[end + 1:]
            em = re.match(r"\s*elsif\b", rest)
            if em:
                k = end + 1 + em.end()
                ob = masked.find("{", k)
                c2 = text[k:ob].strip()
                cl = match_brace(masked, ob)
                arms.append(Arm(f"elsif {c2}", line_of(text, k), line_of(text, cl), ("if", c2, list(conds))))
                conds.append(("if", c2))
                end = cl
                continue
            em = re.match(r"\s*else\s*\{", rest)
            if em:
                ob = end + em.end()
                cl = match_brace(masked, ob)
                arms.append(Arm("else", line_of(text, end + 1 + em.start() + len(rest[:em.end()]) - len(
                    rest[:em.end()].lstrip())), line_of(text, cl), ("else", None, list(conds))))
                end = cl
            break
        reads = sorted({r for _, c in conds for r in os_reads(c, alias)})
        found.append((m.start(), end, Branch(path, "if", start_line, reads, arms, cond=cond) if reads else None,
                      arms))
    # selectors: `<OS value> ? { 'RedHat' => ..., default => ... }`
    for m in re.finditer(r"\?\s*\{", masked):
        before = text[max(0, m.start() - 160):m.start()].rstrip()
        sm = re.search(r"(\$(?:::)?[\w:]+(?:\[['\"]\w+['\"]\])*|\(.*\))\s*$", before)
        if not sm:
            continue
        expr = sm.group(1)
        reads = os_reads(expr, alias)
        if not reads:
            continue
        ob = m.end() - 1
        cl = match_brace(masked, ob)
        arms, seen = [], []
        pos = ob + 1
        for part in split_top(text[ob + 1:cl], keep_pos=True):
            seg, off = part
            if "=>" not in seg:
                continue
            lab = [x.strip() for x in split_top(re.sub(r"#[^\n]*", "", seg.split("=>", 1)[0]))]
            ln = line_of(text, ob + 1 + off + (len(seg) - len(seg.lstrip())))
            arms.append(Arm(f"{expr} ? {', '.join(lab)}", ln, ln, ("case", expr, lab, list(seen))))
            seen.append(lab)
        del pos
        found.append((ob, cl, Branch(path, "selector", line_of(text, m.start()), reads, arms, cond=expr), arms))
    out = []
    for s, e, br, _ in found:
        if br is None:
            continue
        br.guards = [f"{a.start}-{a.end}: {' '.join(a.label.split())[:70]}" for s2, e2, b2, arms2 in found
                     if b2 is None and s2 < s and e <= e2 for a in arms2 if a.start <= br.line <= a.end]
        br.parents = [(b2, s2, e2) for s2, e2, b2, _ in found if b2 is not None and b2 is not br and s2 < s and e <= e2]
        out.append(br)
    return sorted(out, key=lambda b: b.line)


def depth_at(masked: str, start: int, pos: int) -> int:
    d = 0
    for ch in masked[start:pos]:
        d += ch == "{"
        d -= ch == "}"
    return d


def split_top(s: str, keep_pos: bool = False):
    """Split at commas outside brackets, braces, parentheses and quotes."""
    parts, depth, cur, q, start = [], 0, "", None, 0
    for i, ch in enumerate(s):
        if q:
            q = None if ch == q else q
        elif ch in "'\"":
            q = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append((cur, start) if keep_pos else cur)
            cur, start = "", i + 1
            continue
        cur += ch
    if cur.strip():
        parts.append((cur, start) if keep_pos else cur)
    return parts


def erb_branches(path: str, text: str, alias: dict | None = None) -> list[Branch]:
    """`<% if ... %>` / `<% elsif %>` / `<% else %>` / `<% end %>` (ERB) and `<% if ... { %>` / `<% } %>` (EPP). `alias`:
    what the template's variables carry from the manifest (template_alias)."""
    tmpl_alias = alias or {}
    out, stack = [], []
    for m in re.finditer(r"<%-?(.*?)-?%>", text, re.S):
        code, ln = m.group(1).strip(), line_of(text, m.start())
        head = re.match(r"(if|unless|elsif|else|end|case|when)\b\s*(.*?)\s*(\{|\})?\s*$", code, re.S)
        opener = re.search(r"\b(do|begin)\b\s*(\|[^|]*\|)?\s*$|\{\s*(\|[^|]*\|)?\s*$", code)
        word = head.group(1) if head else None
        if code.startswith("}") and stack:  # EPP: `} else {`, `} elsif x {`, `}`
            inner = code[1:].strip()
            word = "else" if inner.startswith("else") else "elsif" if inner.startswith("elsif") else "end"
            head = re.match(r"(?:else|elsif)\s*(.*?)\s*\{?\s*$", inner)
        if word in ("if", "unless", "case") or (word is None and opener):
            cond = head.group(2) if word else ""
            stack.append({"word": word or "block", "line": ln, "arms": [[word or "block", cond, ln]]})
        elif word in ("elsif", "else", "when") and stack:
            arm = stack[-1]["arms"][-1]
            arm.append(ln - 1)
            stack[-1]["arms"].append([word, head.group(2) if head else "", ln])
        elif word == "end" and stack:
            top = stack.pop()
            top["arms"][-1].append(ln - 1)
            if top["word"] in ("if", "unless"):
                conds = [a[1] for a in top["arms"] if a[0] in ("if", "unless", "elsif")]
                reads = sorted({r for c in conds for r in os_reads(c, tmpl_alias)})
                if not reads:
                    continue
                arms, prev = [], []
                for w, c, s, e in top["arms"]:
                    test = ("else", None, list(prev)) if w == "else" else (
                        "not" if w == "unless" else "if", c, list(prev))
                    arms.append(Arm(f"{w} {c}".strip(), s, e, test))
                    if w != "else":
                        prev.append(("unless" if w == "unless" else "if", c))
                b = Branch(path, "if", top["line"], reads, arms)
                b.parents = []
                out.append(b)
    return out


# ------------------------------------------------------------------ evaluating a condition on a node kind's facts

TOKEN = re.compile(r"""\s*(?:(?P<str>'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")|(?P<re>/(?:[^/\\]|\\.)*/)|(?P<num>\d+(?:\.\d+)?)"""
                   r"""|(?P<op>==|!=|=~|!~|>=|<=|&&|\|\||[<>!()\[\],])|(?P<fact>\$(?:::)?facts(?:\[['"]\w+['"]\])+"""
                   r"""|@facts(?:\[['"]\w+['"]\])+|@\w+)|(?P<var>\$(?:::)?[\w:]+)|(?P<word>\w+))""")
UNKNOWN = object()


class Regex(str):
    pass


def evaluate(cond: str, facts: dict, alias: dict):
    """True, False, or None (undecided) for a condition on these facts."""
    toks, pos = [], 0
    cond = cond.strip()
    while pos < len(cond):
        m = TOKEN.match(cond, pos)
        if not m or m.end() == pos:
            return None
        pos = m.end()
        kind = m.lastgroup
        v = m.group(kind)
        if kind == "str":
            toks.append(("val", v[1:-1]))
        elif kind == "re":
            toks.append(("val", Regex(v[1:-1])))
        elif kind == "num":
            toks.append(("val", v))
        elif kind in ("fact", "var"):
            f = FACT_RE.fullmatch(v)
            key = fact_key(f) if f else alias.get(re.sub(r"^(\$(::)?|@)", "", v))
            if isinstance(key, tuple):  # a variable set from an OS expression: decided from the same facts
                inner = evaluate(key[1], facts, {k: a for k, a in alias.items() if a is not key})
                toks.append(("val", UNKNOWN if inner is None else inner))
            else:
                toks.append(("val", facts.get(key) if key else UNKNOWN))
        elif kind == "word" and v in ("and", "or", "in", "not"):
            toks.append(("op", v))
        elif kind == "word" and v in ("true", "false"):
            toks.append(("val", v == "true"))
        elif kind == "word":
            toks.append(("fn", v))
        else:
            toks.append(("op", {"&&": "and", "||": "or"}.get(v, v)))
    try:
        val, rest = _or(toks)
    except (IndexError, ValueError, TypeError):
        return None
    if rest:
        return None
    return val if isinstance(val, bool) else None


def _or(t):
    a, t = _and(t)
    while t and t[0] == ("op", "or"):
        b, t = _and(t[1:])
        a = True if (a is True or b is True) else (None if (a is None or b is None) else False)
    return a, t


def _and(t):
    a, t = _not(t)
    while t and t[0] == ("op", "and"):
        b, t = _not(t[1:])
        a = False if (a is False or b is False) else (None if (a is None or b is None) else True)
    return a, t


def _not(t):
    if t and t[0] == ("op", "!"):
        a, t = _not(t[1:])
        return (None if a is None else not a), t
    return _cmp(t)


def _vercmp(a: str, b: str) -> int:
    pa, pb = [int(x) for x in re.findall(r"\d+", a)], [int(x) for x in re.findall(r"\d+", b)]
    return (pa > pb) - (pa < pb)


def _primary(t):
    kind, v = t[0]
    if (kind, v) == ("op", "("):
        val, t = _or(t[1:])
        if t[:1] != [("op", ")")]:
            raise ValueError
        return val, t[1:]
    if (kind, v) == ("op", "["):
        items, t = [], t[1:]
        while t[0] != ("op", "]"):
            x, t = _primary(t)
            items.append(x)
            if t[0] == ("op", ","):
                t = t[1:]
        return items, t[1:]
    if kind == "fn" and t[1:2] == [("op", "(")]:
        args, t = [], t[2:]
        while t[0] != ("op", ")"):
            x, t = _primary(t)
            args.append(x)
            if t[0] == ("op", ","):
                t = t[1:]
        t = t[1:]
        if v == "versioncmp" and len(args) == 2:
            if any(a in (None, UNKNOWN) for a in args):
                return UNKNOWN, t
            return str(_vercmp(str(args[0]), str(args[1]))), t
        return UNKNOWN, t
    if kind == "val":
        return v, t[1:]
    raise ValueError


def _cmp(t):
    a, t = _primary(t)
    if t and t[0][0] == "op" and t[0][1] in ("==", "!=", "=~", "!~", "<", ">", "<=", ">=", "in"):
        op = t[0][1]
        b, t = _primary(t[1:])
        if a in (None, UNKNOWN) or b in (None, UNKNOWN):
            return None, t
        if op in ("==", "!="):
            eq = str(a).lower() == str(b).lower() if not isinstance(a, bool) else a == b
            return eq if op == "==" else not eq, t
        if op in ("=~", "!~"):
            hit = bool(re.search(str(b), str(a)))
            return hit if op == "=~" else not hit, t
        if op == "in":
            return (str(a).lower() in [str(x).lower() for x in b]) if isinstance(b, list) else str(a) in str(b), t
        try:
            x, y = float(a), float(b)
        except ValueError:
            x, y = _vercmp(str(a), str(b)), 0
        return {"<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y}[op], t
    if a is UNKNOWN:
        return None, t
    return a, t


def label_matches(value, label: str):
    label = label.strip()
    if label == "default":
        return True
    if value is None:
        return None
    if label.startswith("/") and label.endswith("/"):
        return bool(re.search(label[1:-1], str(value)))
    if label[:1] in "'\"":
        return str(value).lower() == label[1:-1].lower()
    if isinstance(value, bool) and label in ("true", "false"):  # a boolean subject's bare labels (2026-12-10)
        return value is (label == "true")
    return None


def and_terms(cond: str) -> list[str]:
    """The top-level `and` (or `&&`) terms of a condition; one term when it has none. Parentheses, quotes and the
    regular expressions of =~ / !~ do not split."""
    terms, depth, start, i, q, rx = [], 0, 0, 0, None, False
    while i < len(cond):
        c = cond[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif rx:
            if c == "\\":
                i += 2
                continue
            if c == "/":
                rx = False
        elif c in "'\"":
            q = c
        elif c == "/" and re.search(r"[=!]~\s*$", cond[:i]):
            rx = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif depth == 0:
            m = re.match(r"\s+and\s+|\s*&&\s*", cond[i:])
            if m and (cond[i:i + 2] == "&&" or (i and cond[i].isspace())):
                terms.append(cond[start:i].strip())
                i += m.end()
                start = i
                continue
        i += 1
    terms.append(cond[start:].strip())
    return [x for x in terms if x]


def os_part(cond: str, alias: dict) -> str:
    """For `<OS test> and <parameter test>`: the OS terms only. A term that reads no OS fact depends on the run's
    parameters (its fixture), which the reviewer judges, as for an OS arm nested in a parameter's condition (2026-12-17,
    mariadb_server's local change #50). A condition without such a term is returned as it is."""
    terms = and_terms(cond)
    keep = [x for x in terms if os_reads(x, alias)]
    return " and ".join(f"({x})" for x in keep) if keep and len(keep) < len(terms) else cond


def arm_taken(arm: Arm, facts: dict, alias: dict):
    test = arm.test
    if test[0] in ("if", "not", "else"):
        prior = []
        for w, c in test[2]:
            reduced = os_part(c, alias)
            v = evaluate(reduced, facts, alias)
            if reduced != c and v is True:
                v = None  # its parameter term may be false: a later arm may still be taken
            prior.append(None if v is None else (not v if w == "unless" else v))
        if test[1]:
            test = (test[0], os_part(test[1], alias), test[2])
        if any(p is True for p in prior):
            return False
        if test[0] == "else":
            return None if any(p is None for p in prior) else True
        v = evaluate(test[1], facts, alias)
        v = None if v is None else (not v if test[0] == "not" else v)
        if v is False:
            return False
        return None if (v is None or any(p is None for p in prior)) else True
    # case / selector: the first matching label wins
    _, expr, labels, before = test
    v = evaluate_value(expr, facts, alias)
    for lab in before:
        hits = [label_matches(v, x) for x in lab if x.strip() != "default"]
        if any(h is True for h in hits):
            return False
        if any(h is None for h in hits):
            return None
    hits = [label_matches(v, x) for x in labels]
    if any(h is True for h in hits):
        return True
    return None if any(h is None for h in hits) else False


def evaluate_value(expr: str, facts: dict, alias: dict):
    raw = expr.strip()
    expr = raw.strip("()").strip()
    f = FACT_RE.fullmatch(expr)
    if f and fact_key(f):
        return facts.get(fact_key(f))
    name = re.sub(r"^(\$(::)?|@)", "", expr)
    if name in alias:
        a = alias[name]
        return evaluate(a[1], facts, alias) if isinstance(a, tuple) else facts.get(a)
    # a selector whose subject is a boolean expression, `(<cond>) ? { true => ..., default => ... }` (local change #30's;
    # found 2026-12-10): decided as an if-condition is, True/False, or None when the condition cannot be decided
    if raw.startswith("(") and raw.endswith(")"):
        return evaluate(raw[1:-1], facts, alias)
    return None


# ------------------------------------------------------------------ a class's branches

def nodes_data() -> dict:
    import nodes  # noqa: PLC0415
    return nodes.load()


def class_files(cls: str) -> tuple[baseline.Baseline, list[tuple[str, str]]]:
    base = baseline.for_class(cls)
    out = []
    for p in baseline.class_paths(cls, base.commit, base.upstream):
        if not (p.endswith(".pp") or p.endswith(".erb") or p.endswith(".epp")):
            continue
        raw = baseline.git_show(base.upstream, base.commit, p)
        if raw is not None:
            out.append((p, raw.decode("utf-8", "replace")))
    return base, out


def template_alias(manifests: list[str], path: str) -> dict:
    """What a template's variables carry from the class's manifests (HQ 2026-12-14 (3) ruling 2): an ERB template reads
    the class's variables as `@name`; an EPP template reads the parameters its `epp('<module>/<path>', {...})` call
    passes, `'<param>' => $<variable>`."""
    out: dict = {}
    rel = path.split("templates/", 1)[-1]
    for text in manifests:
        alias = aliases(text)
        if path.endswith(".erb"):
            out.update(alias)
            continue
        for m in re.finditer(r"epp\(\s*['\"][\w-]+/([^'\"]+)['\"]\s*,\s*\{(.*?)\}\s*\)", text, re.S):
            if m.group(1) != rel:
                continue
            for pm in re.finditer(r"['\"](\w+)['\"]\s*=>\s*\$(?:::)?(\w+)", m.group(2)):
                if pm.group(2) in alias:
                    out[pm.group(1)] = alias[pm.group(2)]
    return out


def branches(cls: str, kinds: dict | None = None) -> list[Branch]:
    kinds = kinds if kinds is not None else nodes_data()["nodes"]
    base, files = class_files(cls)
    out: list[Branch] = []
    base_manifests = [t for p, t in files if p.endswith(".pp")]
    for path, text in files:
        alias = aliases(text) if path.endswith(".pp") else template_alias(base_manifests, path)
        found = puppet_branches(path, text) if path.endswith(".pp") else erb_branches(path, text, alias)
        for b in found:
            for arm in b.arms:
                arm.taken = {k: arm_taken(arm, kind_facts(n), alias) for k, n in kinds.items()}
            for parent, _, _ in getattr(b, "parents", []):  # a nested arm is taken only where its parent arm is
                outer = next((a for a in parent.arms if a.start <= b.line <= a.end), None)
                if outer:
                    for arm in b.arms:
                        for k in arm.taken:
                            pk = outer.taken.get(k)
                            arm.taken[k] = False if pk is False or arm.taken[k] is False else (
                                None if pk is None or arm.taken[k] is None else True)
        out += found
    # branches in the current code that the baseline lacks (a local change); their lines are the current file's
    cur = REPO / "manifests" / f"{cls}.pp"
    if cur.is_file():
        btext = dict(files).get(f"manifests/{cls}.pp", "")
        balias = aliases(btext)
        known = {signature(b, balias) for b in puppet_branches(f"manifests/{cls}.pp", btext)}
        ctext = cur.read_text()
        alias = aliases(ctext)
        for b in puppet_branches(f"manifests/{cls}.pp", ctext):
            if signature(b, alias) in known:
                continue
            b.local_change = True
            for arm in b.arms:
                arm.taken = {k: arm_taken(arm, kind_facts(n), alias) for k, n in kinds.items()}
            out.append(b)
        # the class's templates in the current code (HQ 2026-12-14 (3) ruling 2: local change #45's template arm was not
        # listed): a branch the baseline's template lacks, its variables read through the current manifest
        for path, btext in files:
            if path.endswith(".pp") or not (REPO / path).is_file():
                continue
            talias_base = template_alias(base_manifests, path)
            known_t = {signature(b, talias_base) for b in erb_branches(path, btext, talias_base)}
            talias = template_alias([ctext], path)
            for b in erb_branches(path, (REPO / path).read_text(), talias):
                if signature(b, talias) in known_t:
                    continue
                b.local_change = True
                for arm in b.arms:
                    arm.taken = {k: arm_taken(arm, kind_facts(n), talias) for k, n in kinds.items()}
                out.append(b)
    return out


def signature(b: Branch, alias: dict) -> tuple:
    """A branch's identity across the migration: its kind, its condition with every OS fact read named by its Facter
    path (a legacy `$::osfamily` and `$facts['os']['family']` read the same), and its arms' labels."""
    def norm(s: str) -> str:
        s = FACT_RE.sub(lambda m: f"<{fact_key(m)}>", s)
        s = re.sub(r"\$(?:::)?(\w+)", lambda m: (f"<{alias[m.group(1)][1] if isinstance(alias[m.group(1)], tuple) else alias[m.group(1)]}>"
                                                  if m.group(1) in alias else m.group(0)), s)
        return re.sub(r"[\s()]+", "", s)
    return (b.kind, norm(b.cond), tuple(norm(a.label.rsplit(": ", 1)[-1]) if b.kind != "if" else a.label.split(" ")[0]
                                        for a in b.arms))


# ------------------------------------------------------------------ coverage by the check set

def parse_from(spec: str, default_path: str) -> list[tuple[str, int, int]]:
    """`manifests/x.pp:3, 5-9; templates/y.erb:1-4 (note)` -> [(path, 3, 3), (path, 5, 9), ...]; a path with no
    lines covers the whole file."""
    out = []
    # the notes go first: a `;` inside one is not a separator, and a number in one (`local change #23`) is not a line
    # (found 2026-12-09: rsyslog_base's "(...; local change #23 ...)" read as line 23)
    for seg in re.split(r";\s*", re.sub(r"\([^)]*\)", "", str(spec))):
        seg = seg.strip()
        m = re.match(r"((?:manifests|templates|files)/\S+?)(?::|\s|$)(.*)", seg)
        path, rest = (m.group(1).rstrip(":"), m.group(2)) if m else (default_path, seg)
        nums = re.findall(r"(\d+)(?:\s*-\s*(\d+))?", rest)
        if not nums:
            out.append((path, 1, 10 ** 9))
        for a, b in nums:
            out.append((path, int(a), int(b or a)))
    return out


def ref_ranges(ref: dict) -> list[tuple[str, int, int]]:
    lines = str(ref.get("lines", ""))
    if not lines:
        return [(ref["path"], 1, 10 ** 9)]
    return [(ref["path"], int(a), int(b or a)) for a, b in re.findall(r"(\d+)(?:\s*-\s*(\d+))?", lines)]


def overlaps(ranges, path: str, a: int, b: int) -> bool:
    return any(p == path and s <= b and a <= e for p, s, e in ranges)


PLATFORM_WORDS = {"RedHat": r"red ?hat|rhel|\bel\s?\d|centos|rocky|alma",
                  "Debian": r"debian|ubuntu"}


def names_arm(row: dict, arm: Arm, kinds: dict) -> bool:
    """Whether an open row's text names the platform the arm is taken on (its family, OS name or release)."""
    text = " ".join(str(row.get(k, "")) for k in ("outcome",)) + " " + json.dumps(row.get("uncovered") or {})
    for k, t in arm.taken.items():
        if t is not True:
            continue
        n = kinds[k]
        if re.search(PLATFORM_WORDS.get(n.get("os_family"), "^$"), text, re.I):
            return True
        if n.get("os_release") and str(n["os_release"]) in text:
            return True
    return False


def names_missing_kind(row: dict) -> bool:
    """Whether an open row is lifted by a node kind (not a capability): for an arm no lab node kind takes, the row that
    cites it and names the kind that would take it (HQ 2026-12-02 (2) ruling 5)."""
    lifted = str((row.get("uncovered") or {}).get("lifted_by", ""))
    return bool(lifted) and not lifted.startswith("capability:")


NOT_ON_PLATFORM = "not run on this platform"


def default_platform_kinds(kinds: dict) -> set[str] | None:
    """The default platform runs every kind except those another platform maps a set's kind to (the 26.04 kinds stand
    in for the 24.04 ones there and run nothing on the default platform). None when the inventory names no platforms."""
    try:
        plats = (nodes_data().get("platforms") or {})
    except Exception:  # noqa: BLE001  (a synthetic inventory in tests)
        return None
    other = {k for p in plats.values() if not p.get("default") for k in (p.get("nodes") or {}).values()}
    # a kind a platform maps for one class only (`classes`, HQ 2026-12-13 (3) ruling 3) is that platform's too
    other |= {k for p in plats.values() if not p.get("default")
              for cm in (p.get("classes") or {}).values() for k in (cm or {}).values()}
    return (set(kinds) - other) if other else None


def not_on_platform_status(taken_on: list[str]) -> str:
    return (f"{NOT_ON_PLATFORM} (taken only on {', '.join(taken_on)}, which it does not map; HQ 2026-12-02 ruling 4: "
            "judged on the platform whose kinds take it)")


def set_runs(data: dict, platform_map: dict | None = None) -> dict:
    """Run name -> node kind it runs on (the base run and each variant), with a platform's node map applied."""
    base = (data.get("apply") or {}).get("node", "ubuntu")
    runs = {"base": base, **{v["name"]: v.get("node", base) for v in data.get("variants") or []}}
    if platform_map is not None:
        runs = {r: platform_map.get(k) for r, k in runs.items()}
    return runs


def coverage(cls: str, data: dict | None = None, platform_map: dict | None = None,
             kinds: dict | None = None) -> list[dict]:
    """One row per arm: where it is taken, and what of the set covers it."""
    kinds = kinds if kinds is not None else nodes_data()["nodes"]
    if data is None:
        import phase3  # noqa: PLC0415
        data = yaml.safe_load(phase3.set_path(cls).read_text())
    default_path = f"manifests/{cls}.pp"
    runs = set_runs(data, platform_map) if "deferred" not in data else {}
    import platform_scope  # noqa: PLC0415  (HQ 2026-12-04 ruling 4)
    import unreachable_arms  # noqa: PLC0415  (HQ 2026-12-09 (2) ruling 2)
    scope_excludes = platform_scope.excluded(cls)
    checks = {c["id"]: c for c in data.get("checks") or []}
    # On another platform (HQ 2026-12-02 ruling 4) only the kinds it maps run: an arm taken only on other kinds is not
    # run there (judged on the platform whose kinds take it), never a pass and never a gap of this platform.
    platform_kinds = {v for v in platform_map.values() if v} if platform_map is not None else default_platform_kinds(kinds)
    rows = []
    for b in branches(cls, kinds):
        for arm in b.arms:
            on = sorted(k for k, t in arm.taken.items() if t is True)
            undecided = sorted(k for k, t in arm.taken.items() if t is None)
            row = {"path": b.path, "line": b.line, "kind": b.kind, "arm": arm.label, "lines": f"{arm.start}-{arm.end}",
                   "reads": b.reads, "taken_on": on, "undecided_on": undecided, "guards": b.guards,
                   "local_change": b.local_change, "status": None, "by": []}
            if "deferred" in data:
                row["status"] = f"deferred set ({data['deferred'].get('needs')})"
                rows.append(row)
                continue
            if b.local_change:
                row["status"] = "local change (current code; its row in rules/local_changes.md)"
            run_kind = lambda c: runs.get(c.get("variant", "base"))  # noqa: E731
            for orow in data.get("outcomes") or []:
                rng = parse_from(orow.get("from", ""), default_path)
                hit = overlaps(rng, b.path, arm.start, arm.end)
                if "checks" in orow:
                    for cid in orow["checks"]:
                        c = checks.get(cid) or {}
                        k = run_kind(c)
                        cites = overlaps([r for ref in c.get("derived_from") or [] for r in ref_ranges(ref)],
                                         b.path, arm.start, arm.end)
                        if (hit or cites) and k and arm.taken.get(k) is True:
                            row["by"].append(f"exercised: check {cid} ({c.get('variant', 'base')} run on {k})")
                elif hit and (names_arm(orow, arm, kinds) or (not on and not undecided and names_missing_kind(orow))):
                    row["by"].append(f"open row: {orow.get('outcome', '')[:90]}")
            if row["by"]:
                row["status"] = row["status"] or ("exercised" if any(x.startswith("exercised") for x in row["by"])
                                                  else "named by an open row")
            elif platform_kinds is not None and on and not undecided and not set(on) & platform_kinds:
                # before any label: an arm this platform does not run is that, a local change's arm included (2026-12-10)
                row["status"] = not_on_platform_status(on) + ("; a local change's arm" if b.local_change else "")
            elif scope_excludes and on and not undecided and all(
                    (kinds.get(k) or {}).get("os_family") == scope_excludes for k in on):
                row["status"] = row["status"] or platform_scope.status(cls)
            elif not on and not undecided and (rec := unreachable_arms.find(cls, b.path, f"{arm.start}-{arm.end}")):
                row["status"] = row["status"] or unreachable_arms.status(rec)  # HQ 2026-12-09 (2) ruling 2
            elif not on and not undecided:
                row["status"] = row["status"] or "taken on no lab node kind"
            else:
                row["status"] = row["status"] or "NOT COVERED"
            rows.append(row)
    return rows


# ------------------------------------------------------------------ output

def show_coverage(cls: str, rows: list[dict], out=print) -> None:
    if not rows:
        out(f"OS BRANCHES {cls}: none in its manifest or templates")
        return
    open_ = sum(r["status"] == "NOT COVERED" for r in rows)
    out(f"OS BRANCHES {cls}: {len(rows)} arms, {open_} NOT COVERED (os_branches.py; HQ 2026-12-02 ruling 3)")
    out("  (an arm inside a parameter's condition counts as exercised by a check citing it on a node kind that takes it;"
        " judge whether that run's fixture takes the parameter's arm too)")
    for r in rows:
        where = f"{r['path']}:{r['lines']}"
        taken = ", ".join(r["taken_on"]) or "none"
        und = f"; undecided on {', '.join(r['undecided_on'])}" if r["undecided_on"] else ""
        out(f"- {where} [{r['kind']}] {r['arm'][:110]}")
        out(f"    taken on: {taken}{und}" + (f"; inside {'; '.join(r['guards'])[:120]}" if r["guards"] else ""))
        out(f"    {r['status']}" + "".join(f"\n      {x}" for x in r["by"]))


def catalog_resources(cls: str, deb: Path, rh: Path) -> tuple[set, set] | None:
    """The resources only the Debian catalog has, and those only the RedHat one has (compile-only outputs, one
    <class>.txt per class); None when either did not compile."""
    def res(d: Path):
        f = d / f"{cls}.txt"
        if not f.is_file() or "CATALOG:" not in f.read_text():
            return None
        return {l.strip() for l in f.read_text().splitlines() if re.match(r"\s+[A-Z][\w:]*\[", l)}
    a, b = res(deb), res(rh)
    return None if a is None or b is None else (a - b, b - a)


def catalog_diff(cls: str, deb: Path, rh: Path) -> str:
    d = catalog_resources(cls, deb, rh)
    if d is None:
        return "–"
    a, b = d
    if not (a or b):
        return "same"
    return f"Debian only {len(a)}, RedHat only {len(b)}"


def cmd_table(classes: list[str], catalogs: tuple[Path, Path] | None) -> int:
    import phase3  # noqa: PLC0415
    kinds = nodes_data()["nodes"]
    classes = classes or sorted(p.stem for p in phase3.sets_dir().glob("*.yml"))
    print("| class | branch (baseline lines) | arm | taken on | coverage |" + (" catalogs |" if catalogs else ""))
    print("|---|---|---|---|---|" + ("---|" if catalogs else ""))
    totals: dict[str, int] = {}
    without = []
    for cls in classes:
        rows = coverage(cls, kinds=kinds)
        cat = catalog_diff(cls, *catalogs) if catalogs else None
        if not rows:
            without.append(cls + (f" (catalogs: {cat})" if cat and cat != "same" else ""))
            continue
        for r in rows:
            totals[r["status"].split(" (")[0]] = totals.get(r["status"].split(" (")[0], 0) + 1
            by = "; ".join(x.split(": ", 1)[1] for x in r["by"])
            cov = r["status"] + (f": {by}" if by else "")
            taken = ", ".join(r["taken_on"]) or "none"
            if r["undecided_on"]:
                taken += f" (undecided: {', '.join(r['undecided_on'])})"
            guard = f" inside {'; '.join(r['guards'])}" if r["guards"] else ""
            print(f"| {cls} | {r['path']}:{r['line']} {r['kind']}{guard} | `{r['arm'][:80]}` ({r['lines']}) | {taken} | "
                  f"{cov} |" + (f" {cat} |" if catalogs else ""))
    print("\n" + ", ".join(f"{n} {k}" for k, n in sorted(totals.items())))
    plain = [c.split(" (")[0] for c in without]
    if catalogs:
        print("\nNo OS branch of their own, but the Debian and RedHat catalogs differ (the branch is in a class or module"
              " they use):\n")
        print("| class | Debian only | RedHat only | the set's runs |")
        print("|---|---|---|---|")
        for cls in plain:
            d = catalog_resources(cls, *catalogs)
            if d is None or not (d[0] or d[1]):
                continue
            data = yaml.safe_load(phase3.set_path(cls).read_text())
            runs = "deferred" if "deferred" in data else ", ".join(f"{r} on {k}" for r, k in set_runs(data).items())
            fmt = lambda xs: ", ".join(sorted(xs)[:6]) + (f" (+{len(xs) - 6})" if len(xs) > 6 else "")  # noqa: E731
            print(f"| {cls} | {fmt(d[0]) or '–'} | {fmt(d[1]) or '–'} | {runs} |")
    print(f"\nNo OS branch in their own manifest or templates ({len(without)}): {', '.join(plain)}")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "list":
        for b in branches(module_name.short(argv[1])):
            print(f"{b.path}:{b.line} [{b.kind}] reads {', '.join(b.reads)}" + (" (local change)" if b.local_change
                                                                                else ""))
            for a in b.arms:
                print(f"  {a.start}-{a.end} {a.label[:100]}: taken on "
                      f"{', '.join(k for k, t in a.taken.items() if t) or 'none'}")
        return 0
    if len(argv) >= 2 and argv[0] == "coverage":
        cls = module_name.short(argv[1])
        pmap = None
        if "--platform" in argv:
            import nodes  # noqa: PLC0415
            pmap = nodes.platform_map(nodes.load(), argv[argv.index("--platform") + 1], cls)
        show_coverage(cls, coverage(cls, platform_map=pmap))
        return 0
    if argv[:1] == ["table"]:
        rest, cats = argv[1:], None
        if "--catalogs" in rest:
            i = rest.index("--catalogs")
            cats = (Path(rest[i + 1]), Path(rest[i + 2]))
            rest = rest[:i] + rest[i + 3:]
        return cmd_table([module_name.short(c) for c in rest], cats)
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
