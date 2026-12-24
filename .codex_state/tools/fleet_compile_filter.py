#!/usr/bin/env python3
"""The fleet compile's filter (HQ 2026-12-15 (5) item 2; plan: escalations/hq-2026-12-15-2-documentation-report.md §4).
Runs ON the lab master. Everything it prints is built from a whitelist: a machine's label, the fact set, compiled or
not, the resource count, public class names, a fixed vocabulary of error kinds, and a location (a module's file:line,
or "node file:N"). No free text of a compiler message, no quoted literal, no parameter value, no hostname, certname,
file name of the node files or Hiera, and no variable name that is not in public module code ever leaves it.

  fleet_compile_filter.py facts <legacy.json> <full.json> <lab.json> <in.yaml.json> <outdir> <certname>
      write the three fact sets of one machine (outdir/{exported,openvox8,ubuntu2604}/facts/<certname>.yaml) from the
      exported facts (in.yaml.json: {"name", "values"}, converted from YAML by the agent's ruby). legacy.json and
      full.json are `puppet facts show` without and with --show-legacy on the lab master: the legacy names are the
      difference. lab.json gives the lab agent's own puppetversion/aio_agent_version for the OpenVox 8 sets.
      Also writes outdir/names.json: the strings of this machine that must never appear in a result (certname,
      hostname, fqdn, domain, IP addresses). Prints one word: the os family (for the counts), never a name.
  fleet_compile_filter.py prep <modules.txt> <vars.txt> <vocab.txt> <public.json> <missing.txt> <moddir>...
      public.json: {"modules": the module names of the lab's modulepath dirs and of production's module list,
      "variables": the variable names module code reads (vars.txt), "vocabulary": the words of Puppet's own source
      (vocab.txt, built on the master from the agent's lib/puppet)}; missing.txt: production's modules (name and
      version, as `puppet module list` printed them) that no moddir holds.
An error no rule classifies is "other", and its "what" is the message's shape: the location and the node removed,
every quoted literal `<value>`, a number `<n>`, and every other token kept only when it is a word of Puppet's own source
(vocabulary), a public class name or a variable public module code reads; anything else is "…". The closing line the
compile command adds to every failure is left out when a real cause is there.
  fleet_compile_filter.py one <label> <set> <rc> <out> <err> <public.json> <names.json>
      one compile's result as one JSON line (whitelisted fields only) on stdout.
  fleet_compile_filter.py report <results.jsonl> [<missing_modules.txt>]
      the COMPILE RESULTS tables (one per fact set, then the causes grouped).
  fleet_compile_filter.py placeholders <forms.json> <in.yaml.json> <certname> <placeholders.yaml>
      HQ 2026-12-19 (5) item 1: the site's Splunk keys are site keys, kept in production's site Hiera, never here.
      forms.json lists the key forms the copied code looks up (`<x>::splunk_hec::token`, a string;
      `<x>::splunk_hec::tokens`, an Array[String, 1]), where <x> may hold `$clientcert`, `$trusted['certname']` or a
      fact (`$hostname`, `$::fqdn`, `${facts['networking']['fqdn']}`...). Each form is expanded with this machine's
      certname and facts and added to placeholders.yaml (the last, lowest Hiera level) with a placeholder value of its
      shape. A form whose variable this machine lacks is skipped. Prints nothing.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

SETS = ("exported", "openvox8", "ubuntu2604")
SET_TITLES = {
    "exported": "as exported (Puppet 5 agent facts, legacy facts included)",
    "openvox8": "without legacy facts (what an OpenVox 8 agent sends)",
    "ubuntu2604": "as Ubuntu 26.04 (OpenVox 8 facts, os rewritten; Debian-family machines only)",
}
MODULE = "infra_populi"
# The module's own fact (lib/facter/infra_populi_agent.rb) that any agent reports after its first pluginsync from a
# master serving infra_populi. Production's agents: ssldir /var/lib/puppet/ssl, vardir /var/lib/puppet (F1, confirmed
# on a production machine, HQ 2026-12-15 (3)).
AGENT_FACT = {"ssldir": "/var/lib/puppet/ssl", "vardir": "/var/lib/puppet", "statedir": "/var/lib/puppet/state",
              "agent_catalog_run_lockfile": "/var/lib/puppet/state/agent_catalog_run.lock"}
UBUNTU_2604 = {"name": "Ubuntu", "family": "Debian", "release": {"full": "26.04", "major": "26.04"},
               "distro": {"codename": "resolute", "id": "Ubuntu", "description": "Ubuntu 26.04 LTS",
                          "release": {"full": "26.04", "major": "26.04"}}}
HASHMAN = re.compile(r"_(pwd_hash|ssh_key|cname)$")
IDENT = r"[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z0-9_]+)*"


# ---------------------------------------------------------------- facts
def to_yaml(certname: str, values: dict) -> str:
    return f"--- !ruby/object:Puppet::Node::Facts\nname: {json.dumps(certname)}\nvalues: {json.dumps(values, sort_keys=True)}\n"


def fact_sets(legacy_names: set[str], lab: dict, values: dict) -> dict[str, dict | None]:
    exported = {**values, "infra_populi_agent": AGENT_FACT}
    ov8 = {k: v for k, v in values.items() if k not in legacy_names}
    ov8["infra_populi_agent"] = AGENT_FACT
    # what an OpenVox 8 agent reports instead of a Puppet 5 one: its version, and stdlib's service_provider (Puppet 5
    # reports `debian` on Ubuntu even under systemd; OpenVox 8 `systemd`, as the lab's agent does; pass 6, 2026-12-17)
    for k in ("puppetversion", "aio_agent_version", "service_provider"):
        if k in lab and (k != "service_provider" or k in ov8):
            ov8[k] = lab[k]
    family = (values.get("os") or {}).get("family") or values.get("osfamily")
    u = None
    if family == "Debian":
        os_facts = {k: v for k, v in (ov8.get("os") or {}).items() if k not in ("release", "distro")}
        os_facts.update(json.loads(json.dumps(UBUNTU_2604)))
        u = {**ov8, "os": os_facts}
    return {"exported": exported, "openvox8": ov8, "ubuntu2604": u}


def cmd_facts(argv: list[str]) -> int:
    legacy_p, full_p, lab_p, in_p, outdir, certname = argv
    plain = json.loads(Path(legacy_p).read_text())
    full = json.loads(Path(full_p).read_text())
    plain = plain.get("values", plain)
    full = full.get("values", full)
    legacy = set(full) - set(plain)
    lab = json.loads(Path(lab_p).read_text())
    lab = lab.get("values", lab)
    data = json.loads(Path(in_p).read_text())
    values = data.get("values", data)
    for name, v in fact_sets(legacy, lab, values).items():
        if v is None:
            continue
        d = Path(outdir) / name / "facts"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{certname}.yaml").write_text(to_yaml(certname, v))
    net = values.get("networking") or {}
    names = {certname, certname.split(".")[0]}
    for k in ("hostname", "fqdn", "domain", "ipaddress", "ipaddress6"):
        names.add(str(values.get(k) or ""))
    for k in ("hostname", "fqdn", "domain", "ip", "ip6"):
        names.add(str(net.get(k) or ""))
    (Path(outdir) / "names.json").write_text(json.dumps(sorted(n for n in names if n)))
    # the machine's fact names (all sets), for classifying an undefined variable without naming it (pass 11)
    (Path(outdir) / "factnames.json").write_text(json.dumps(sorted(set(values) | set(fact_sets(legacy, lab, values)["openvox8"]))))
    fam = (values.get("os") or {}).get("family") or values.get("osfamily") or "unknown"
    print(fam if re.fullmatch(r"[A-Za-z]+", str(fam)) else "unknown")
    return 0


# ---------------------------------------------------------------- one compile
def where(msg: str) -> str:
    m = re.search(r"\(file: ([^,)]+), line: (\d+)", msg) or re.search(r"\bat ([^\s:]+\.pp):(\d+)", msg)
    if not m:
        return "-"
    path, line = m.group(1), m.group(2)
    mm = re.search(r"/modules/([a-z][a-z0-9_]*)/((?:manifests|templates|functions|lib|types)/[A-Za-z0-9_./-]+)$", path)
    if mm:
        return f"{mm.group(1)}/{mm.group(2)}:{line}"
    if path.endswith("/common.pp"):
        return f"common.pp:{line}"
    if "zz_p8fleet_standins" in path:
        return f"stand-ins:{line}"
    if "/manifests/" in path:
        return f"node file:{line}"
    return "-"


def public_class(name: str, modules: set[str]) -> str:
    """A class, type or function name as an identifier. HQ 2026-12-17 ruling 5: the filter may print identifiers
    (class, type, module and parameter names); values stay hidden, and so do variable names (Hashman's carry users')."""
    return name.strip(":").lower()


CLOSING = re.compile(r"Try 'puppet help|Failed to compile catalog for node|Could not (?:compile|retrieve) catalog")


def shape(msg: str, pub: dict) -> str:
    vocab = set(pub.get("vocabulary", []))
    modules = set(pub.get("modules", []))
    variables = set(pub.get("variables", []))
    s = re.sub(r"\x1b\[[0-9;]*m", "", msg)
    s = re.sub(r"^Error:\s*", "", s)
    s = re.sub(r"^Could not call '[^']*' on '[^']*':\s*", "", s)
    s = re.sub(r"\s*\((?:file|line):[^)]*\)", "", s)
    s = re.sub(r"\s+on node \S+", "", s)
    s = re.sub(r"'[^']*'|\"[^\"]*\"", " <value> ", s)
    s = re.sub(r"[\w-]+(?:[./@][\w-]+)+", " … ", s)  # dotted names, addresses, paths, versions
    out = []
    for tok in re.findall(r"<value>|[A-Za-z_][A-Za-z0-9_]*(?:::[A-Za-z0-9_]+)+|[A-Za-z_][A-Za-z0-9_]*|\d+|\S", s):
        if tok == "<value>" or re.fullmatch(r"[,.:;()\[\]{}=>$-]", tok):
            out.append(tok)
        elif "::" in tok:
            out.append(tok.lower())
        elif tok.isdigit():
            out.append("<n>")
        elif re.fullmatch(r"[A-Za-z]+", tok) and tok.lower() in vocab:
            out.append(tok)
        elif tok in variables:
            out.append(tok)
        else:
            out.append("…")
    text = re.sub(r"(?:… ?)+", "… ", " ".join(out)).strip()
    return text[:200]


def classify(msg: str, pub: dict) -> dict:
    modules = set(pub.get("modules", []))
    variables = set(pub.get("variables", []))
    loc = where(msg)
    m = re.search(r"Could not find (?:declared )?class (?:::)?(" + IDENT + ")", msg)
    if m:
        return {"kind": "unknown class", "what": public_class(m.group(1), modules), "where": loc}
    m = re.search(r"(?:Unknown resource type|Resource type not found|Invalid resource type):? '?(" + IDENT + ")", msg)
    if m:
        return {"kind": "unknown type", "what": public_class(m.group(1), modules | {"file", "exec", "package", "service",
                "user", "group", "cron", "mount", "host", "notify"}), "where": loc}
    m = re.search(r"Unknown function:? '?(" + IDENT + ")", msg)
    if m:
        name = m.group(1).lower()
        return {"kind": "unknown function", "what": name, "where": loc}
    m = re.search(r"Unknown variable:? '?\$?(?:::)?(" + IDENT + ")", msg)
    if m:
        name = m.group(1)
        what = ("a Hashman user variable" if HASHMAN.search(name)
                else name if name in variables
                else "a site variable assigned in common.pp" if name in set(pub.get("common_vars", []))
                else "a fact name (legacy or absent in this set)" if name in set(pub.get("fact_names", []))
                else "a site variable assigned nowhere in the copied code")
        return {"kind": "undefined variable", "what": what, "where": loc}
    m = re.search(r"(?:has no parameter named|no parameter named|Invalid parameter:?) '?(\w+)", msg)
    if m:
        on = re.search(r"Class\[(" + IDENT + r")\]", msg) or re.search(r"\b(" + IDENT + r")\[", msg)
        tgt = public_class(on.group(1), modules) if on else "-"
        return {"kind": "unknown parameter", "what": f"{tgt} {m.group(1)}", "where": loc}
    m = re.search(r"(Class\[" + IDENT + r"\]|" + IDENT + r")(?:\[[^\]]*\])?: parameter '(\w+)'.*?expects", msg)
    if m:
        tgt = m.group(1)
        tgt = public_class(tgt[6:-1] if tgt.startswith("Class[") else tgt, modules)
        return {"kind": "parameter type mismatch", "what": f"{tgt} {m.group(2)}", "where": loc}
    if re.search(r"expects (?:a|an) .* value, got", msg):
        return {"kind": "type mismatch", "what": "-", "where": loc}
    if re.search(r"Duplicate declaration", msg):
        t = re.search(r"Duplicate declaration: (" + IDENT + r")\[", msg)
        return {"kind": "duplicate declaration", "what": public_class(t.group(1), modules | {"file", "exec", "package",
                "service", "user", "group"}) if t else "-", "where": loc}
    if re.search(r"Error while evaluating a Function Call", msg) and loc != "-" and not loc.startswith("node file"):
        return {"kind": "fail() or function error", "what": loc.split("/")[0], "where": loc}
    if re.search(r"Could not find node statement|Could not find default node", msg):
        return {"kind": "no node statement", "what": "-", "where": "-"}
    if re.search(r"Could not find data item|Function lookup\(\) did not find a value", msg):
        k = re.search(r"for the name '(" + IDENT + r")'", msg)
        return {"kind": "Hiera lookup without value", "what": k.group(1) if k else "-", "where": loc}
    m = re.search(r"Could not find resource '(" + IDENT + r")\[[^']*\]' (?:in parameter|for relationship) '?(\w+)", msg)
    if m:
        return {"kind": "missing resource", "what": f"{m.group(1)} (in {m.group(2)})", "where": loc}
    if re.search(r"Syntax error|Could not parse", msg):
        return {"kind": "syntax error", "what": "-", "where": loc}
    if CLOSING.search(msg):
        return {"kind": "closing line", "what": "-", "where": "-"}
    return {"kind": "other", "what": shape(msg, pub), "where": loc}


def error_lines(err: str) -> list[str]:
    """Each Error: line joined with its indented continuation lines (a message ending in `Class[...]:` carries its
    detail on the next lines)."""
    err = re.sub(r"\x1b\[[0-9;]*m", "", err)
    out: list[str] = []
    keep = False
    for ln in err.splitlines():
        if ln.startswith("Error:"):
            out.append(ln)
            keep = True
        elif keep and ln[:1].isspace() and ln.strip():
            out[-1] += " " + ln.strip()
        else:
            keep = False
    return out


def classes_of(out: str) -> tuple[int | None, list[str]]:
    i = out.find('{"tags"')
    if i < 0:
        return None, []
    try:
        cat = json.loads(out[i:])
    except ValueError:
        return None, []
    res = cat.get("resources")
    if not isinstance(res, list):
        return None, []
    cls = sorted({c for c in cat.get("classes", []) if isinstance(c, str) and c.startswith(f"{MODULE}::")})
    return len(res), cls


def scrub(obj, forbidden: list[str], label: str):
    """A last guard: any forbidden string left anywhere becomes the label (never expected: every field is built from a
    whitelist)."""
    s = json.dumps(obj)
    for f in sorted((x for x in forbidden if x and len(x) >= 3), key=len, reverse=True):
        # whole words only (2026-12-17, pass 6: a host named like a word was replaced inside openvpn_server.pp)
        s = re.sub(r"(?<![A-Za-z0-9_-])" + re.escape(f) + r"(?![A-Za-z0-9_-])", label, s)
    return json.loads(s)


def cmd_prep(argv: list[str]) -> int:
    modules_txt, vars_txt, vocab_txt, pub_p, missing_p, *moddirs = argv
    lab = set()
    for d in moddirs:
        if Path(d).is_dir():
            lab |= {p.name for p in Path(d).iterdir() if p.is_dir()}
    prod, missing = set(), []
    if Path(modules_txt).exists():
        for ln in Path(modules_txt).read_text(errors="replace").splitlines():
            m = re.search(r"\s([A-Za-z0-9]+)[-/]([a-z][a-z0-9_]*) \(v?([0-9][^ )]*)", ln)
            if not m:
                continue
            prod.add(m.group(2))
            if m.group(2) not in lab:
                missing.append(f"{m.group(1)}-{m.group(2)} {m.group(3)}")
    variables = [v for v in Path(vars_txt).read_text().split() if re.fullmatch(r"[a-z_][a-z0-9_]*", v)]
    vocab = sorted({w.lower() for w in Path(vocab_txt).read_text().split() if re.fullmatch(r"[A-Za-z]{2,}", w)}
                   | {"a"}) if Path(vocab_txt).exists() else []
    Path(pub_p).write_text(json.dumps({"modules": sorted(lab | prod), "variables": variables, "vocabulary": vocab}))
    Path(missing_p).write_text("\n".join(sorted(set(missing))) + "\n")
    print(f"modules: {len(lab)} on the lab's modulepath; production lists {len(prod)}; {len(set(missing))} of them not on the lab master; "
          f"vocabulary: {len(vocab)} words of Puppet's source")
    return 0


def cmd_one(argv: list[str]) -> int:
    label, set_name, rc, out_p, err_p, pub_p, names_p = argv
    pub = json.loads(Path(pub_p).read_text())
    pub["names"] = json.loads(Path(names_p).read_text()) if Path(names_p).exists() else []
    fn = Path(names_p).with_name("factnames.json")
    pub["fact_names"] = json.loads(fn.read_text()) if fn.exists() else []
    out = Path(out_p).read_text(errors="replace") if Path(out_p).exists() else ""
    err = Path(err_p).read_text(errors="replace") if Path(err_p).exists() else ""
    n, cls = classes_of(out) if rc == "0" else (None, [])
    rec = {"label": label, "set": set_name, "compiled": rc == "0" and n is not None, "resources": n,
           "classes": [c for c in cls if re.fullmatch(IDENT, c)], "causes": []}
    if not rec["compiled"]:
        seen = []
        for ln in error_lines(err):
            c = classify(ln, pub)
            if c not in seen:
                seen.append(c)
        real = [c for c in seen if c["kind"] != "closing line"]
        rec["causes"] = real or seen or [{"kind": "other", "what": "no error line", "where": "-"}]
    print(json.dumps(scrub(rec, pub.get("names", []), label), sort_keys=True))
    return 0


# ---------------------------------------------------------------- report
def cmd_report(argv: list[str]) -> int:
    recs = [json.loads(ln) for ln in Path(argv[0]).read_text().splitlines() if ln.strip()]
    missing = Path(argv[1]).read_text().split("\n") if len(argv) > 1 and Path(argv[1]).exists() else []
    labels = sorted({r["label"] for r in recs})
    print("COMPILE RESULTS")
    print(f"machines: {len(labels)}")
    for s in SETS:
        rs = sorted((r for r in recs if r["set"] == s), key=lambda r: r["label"])
        ok = sum(r["compiled"] for r in rs)
        print(f"\n## Fact set: {SET_TITLES[s]}")
        print(f"compiled {ok} of {len(rs)}" + (f"; not applicable (not Debian-family): {len(labels) - len(rs)}"
                                               if s == "ubuntu2604" else ""))
        print("| label | compiled | resources | infra_populi classes | cause (first) |")
        print("|---|---|---|---|---|")
        for r in rs:
            first = r["causes"][0] if r["causes"] else None
            cause = f"{first['kind']}: {first['what']} @ {first['where']}" if first else ""
            more = f" (+{len(r['causes']) - 1})" if r["causes"] and len(r["causes"]) > 1 else ""
            print(f"| {r['label']} | {'yes' if r['compiled'] else 'NO'} | {r['resources'] if r['resources'] is not None else '-'}"
                  f" | {len(r['classes'])} | {cause}{more} |")
        groups: dict[tuple, list[str]] = defaultdict(list)
        for r in rs:
            for c in r["causes"]:
                groups[(c["kind"], c["what"], c["where"])].append(r["label"])
        if groups:
            print("\nCauses, grouped (a machine can show more than one):")
            print("| kind | what | where | machines | labels |")
            print("|---|---|---|---|---|")
            for (k, w, loc), ls in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
                print(f"| {k} | {w} | {loc} | {len(ls)} | {' '.join(sorted(ls))} |")
    first = [r for r in recs if r["set"] == "exported" and r["compiled"]]
    cc = Counter(c for r in first for c in r["classes"])
    if cc:
        print("\n## infra_populi classes in the compiled catalogs (fact set: as exported)")
        print("| class | machines |")
        print("|---|---|")
        for c, n in sorted(cc.items(), key=lambda kv: (-kv[1], kv[0])):
            print(f"| {c} | {n} |")
    if [m for m in missing if m.strip()]:
        print("\n## Production modules not on the lab master's modulepath (from the bundle's module list)")
        for m in missing:
            if m.strip():
                print(f"- {m.strip()}")
    return 0


# ---------------------------------------------------------------- placeholders for the site's Splunk keys
SPLUNK_FORM = re.compile(r"""\b(?:lookup|hiera)\(\s*(["'])([^"']*::splunk_hec::tokens?)\1""")
PLACEHOLDER = "p8fleet-placeholder-token"
VAR = re.compile(r"\$\{([^}]+)\}|\$(?:::)?([a-z_][a-z0-9_]*)")


def splunk_forms(texts) -> list[str]:
    """The key forms the code looks up, sorted and unique."""
    return sorted({m.group(2) for t in texts for m in SPLUNK_FORM.finditer(t)})


def _resolve(expr: str, cert: str, facts: dict) -> str | None:
    expr = expr.strip().lstrip(":")
    if expr in ("clientcert", "trusted['certname']", 'trusted["certname"]'):
        return cert
    m = re.fullmatch(r"(?:facts)?((?:\[\s*['\"][^'\"]+['\"]\s*\])+)", expr)
    path = re.findall(r"['\"]([^'\"]+)['\"]", m.group(1)) if m and expr.startswith("facts") else [expr]
    v = facts
    for k in path:
        if not isinstance(v, dict) or k not in v:
            return None
        v = v[k]
    return v if isinstance(v, str) else None


def expand(form: str, cert: str, facts: dict) -> str | None:
    missing = False

    def sub(m):
        nonlocal missing
        v = _resolve(m.group(1) or m.group(2), cert, facts)
        if v is None:
            missing = True
            return ""
        return v
    key = VAR.sub(sub, form)
    return None if missing else key


def cmd_placeholders(argv: list[str]) -> int:
    forms = json.loads(Path(argv[0]).read_text())
    facts = json.loads(Path(argv[1]).read_text()).get("values") or {}
    out = Path(argv[3])
    data = json.loads(out.read_text()) if out.exists() and out.read_text().strip() else {}
    for form in forms:
        key = expand(form, argv[2], facts)
        if key:
            data[key] = [PLACEHOLDER] if key.endswith("::tokens") else PLACEHOLDER
    out.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")  # JSON is YAML
    return 0


def main(argv: list[str]) -> int:
    cmds = {"facts": (cmd_facts, 6), "prep": (cmd_prep, None), "one": (cmd_one, 7), "report": (cmd_report, None),
            "placeholders": (cmd_placeholders, 4)}
    if not argv or argv[0] not in cmds:
        print(__doc__, file=sys.stderr)
        return 2
    fn, n = cmds[argv[0]]
    if n is not None and len(argv) - 1 != n:
        print(__doc__, file=sys.stderr)
        return 2
    return fn(argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
