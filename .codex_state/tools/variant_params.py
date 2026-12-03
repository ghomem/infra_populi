#!/usr/bin/env python3
"""The parameters each run of a class's check set sets, and whether a check shows their effect or only their rendering
(HQ 2026-12-02 (2), ruling 3: the parameter sweep, a standing input of the review's coverage step like the branch list).

  variant_params.py coverage <class>     each parameter a run's params fixture sets (the base run's and each
                                         variant's), the checks of that run citing the parameter's lines, and whether
                                         one of them shows its effect or they only read what was rendered
  variant_params.py table [<class>...]   the sweep's table for HQ (default: every set)

A run sets a parameter when its params fixture (the one the runner would use: manifest.params_file over the operator's
params directory, then the suite's) names it; a variant's parameter whose value is the base run's is listed under the
base run only. Only parameter names are printed, never a value.

A parameter's lines are those of the class's baseline manifest that read it (`$name`, `${name}`, the declaration
included) and those of the templates the class uses that read it under the same name (`$name` in EPP, `@name` or
`scope['name']` in ERB). A check cites it when its `derived_from` or its row's `from` names one of those lines; a
reference to a whole file (no lines, or a sha256) is a whole-file citation, shown apart: it is how a gap hides.

A check is judged mechanically, as the reviewer's lead, never as the verdict (state: see STATE below):
  - effect: it runs on the peer, or it mutates (an action judged on its effect), or its probe runs a command that is
    not a file reader or a configuration validator (curl, logger, ss, runuser, getent, systemctl, ...);
  - rendering: its probe only reads files and validates configuration (grep, cat, stat, cmp, a digest, a catalog read,
    `rsyslogd -N1`, `nginx -t`, ...).
A parameter is
  - "effect shown" when a check of a run that sets it, citing its lines, is an effect check;
  - "state read only" when the checks citing its lines read the system's state at most (a cron entry, the loaded
    ruleset, a package installed, a user's groups: commands of STATE);
  - "rendering only" when only rendering checks cite its lines;
  - "whole-file citation only" when no check cites its lines but one cites a whole file that reads it;
  - "accepted gap" when an `uncovered` row's accepted_gap lists it, "named by an open row" when an open row names it;
  - "the class default" when the fixture's value is the parameter's literal default (nothing to show);
  - otherwise "NOT SHOWN".
"production" is the count of production node statements that set the parameter (fleet_variants.py: names and counts
only; `undeterminable` for a class of the passwd/ layer, which is never read).

The review tool hands this list to the reviewer: `phase3.py spot` prints `coverage` after the OS branches, and
`phase3.py verdict` records it with the review.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(REPO / "spec" / "behaviour" / "lib"))
import module_name  # noqa: E402
import os_branches  # noqa: E402

# Commands that only read files or validate configuration: a probe made of these shows what was rendered.
READERS = {
    "grep", "egrep", "fgrep", "cat", "zcat", "stat", "test", "[", "[[", "awk", "sed", "sort", "uniq", "head", "tail",
    "wc", "cut", "tr", "cmp", "diff", "sha256sum", "sha1sum", "md5sum", "ls", "readlink", "realpath", "find", "echo",
    "printf", "true", "false", "jq", "file", "basename", "dirname", "xargs", "tee", "python3", "python", "p8_count",
    "p8_digest", "p8_rc", "base64", "od", "xxd", "column", "paste", "comm", "nl", "rev", "fold", "expr", "seq", ":",
    "openssl", "md5", "hostname", "uname", "whoami", "exit", "return", "local", "export", "set", "cd", "eval", "read", "wait", "sleep", "date",
    # configuration validators: they show the rendered text is accepted, not that it acts
    "rsyslogd", "nginx", "sshd", "named-checkconf", "named-checkzone", "visudo", "apache2ctl", "apachectl",
    "postconf", "postfix", "puppet", "dnsmasq", "haproxy", "chronyd", "systemd-analyze", "logrotate", "mysqld",
}
# Commands that read the system's state (a cron entry, the loaded ruleset, a package installed, a user's groups): more
# than a file's text, but not the class doing its job.
STATE = {"systemctl", "iptables", "ip6tables", "iptables-save", "ip6tables-save", "nft", "getent", "id", "groups",
         "dpkg", "dpkg-query", "rpm", "crontab", "sysctl", "findmnt", "mount", "timedatectl", "apt-cache", "apt-mark",
         "update-alternatives", "lsattr", "getfacl", "snap", "flatpak", "localectl", "hostnamectl", "lsmod", "modinfo"}
DOCKER_STATE = re.compile(r"\bdocker\s+(inspect|ps|images|image\s+(inspect|ls)|network\s+(inspect|ls)|volume\s+(inspect|ls))\b")
KEYWORDS = {"if", "then", "else", "elif", "fi", "for", "in", "do", "done", "while", "until", "case", "esac", "!", "{",
            "}", "(", ")", "function", "time"}
SPLIT = re.compile(r"\$\(|`|\|\||&&|[|;&()\n]")


def unquote(script: str) -> str:
    """The script with quoted text blanked: a single-quoted string is data; a double-quoted one keeps only its command
    substitutions (`$(...)`), which run."""
    out, i, n = [], 0, len(script)
    while i < n:
        ch = script[i]
        if ch == "\\":
            out.append("  ")
            i += 2
        elif ch == "'":
            j = script.find("'", i + 1)
            j = n if j < 0 else j
            out.append(" " * (j + 1 - i))
            i = j + 1
        elif ch == '"':
            j, depth, keep = i + 1, 0, []
            while j < n and (script[j] != '"' or depth):
                if script.startswith("$(", j):
                    depth += 1
                    keep.append(" $(")
                    j += 2
                    continue
                if script[j] == ")" and depth:
                    depth -= 1
                    keep.append(") ")
                elif script[j] == "\\":
                    keep.append("  ")
                    j += 2
                    continue
                else:
                    keep.append(script[j] if depth else " ")
                j += 1
            out.append(" " + "".join(keep) + " ")
            i = j + 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def commands(script: str) -> list[str]:
    """The command names a probe runs (first word of each simple command; assignments and keywords skipped)."""
    out = []
    script = re.sub(r"<<-?\s*'?(\w+)'?.*?\n.*?\n\s*\1\s*(\n|$)", "\n", script, flags=re.S)  # heredoc bodies are data
    script = re.sub(r"\d*[<>]+&?\d*-?(?:\s*[^\s|;&()<>]+)?", " ", unquote(script))  # redirections
    for part in SPLIT.split(script):
        words = part.strip().split()
        if words[:1] in (["for"], ["case"], ["select"]):
            continue
        while words and (words[0] in KEYWORDS or re.match(r"^\w+=", words[0])):
            words = words[1:]
        if words and not words[0].startswith(("#", "'", '"', ">", "<", "-")) and re.match(r"^[\w./\[:-]+$", words[0]):
            out.append(words[0].rsplit("/", 1)[-1])
    return out


def judge_check(c: dict) -> tuple[str, list[str]]:
    """('effect'|'state'|'rendering', the reasons)."""
    if c.get("host") == "peer":
        return "effect", ["runs on the peer"]
    if "mutates" in c:
        return "effect", ["mutates (an action judged on its effect)"]
    probe = str(c.get("probe", ""))
    others = sorted({w for w in commands(probe) if w not in READERS} |
                    {f"openssl {m}" for m in re.findall(r"\bopenssl\s+(s_client|s_time|ocsp)\b", unquote(probe))})
    if not others:
        return "rendering", []
    docker_reads = "docker" in others and DOCKER_STATE.search(unquote(probe)) and not re.search(
        r"\bdocker\s+(run|pull|exec|login|start|stop|restart)\b", unquote(probe))
    if set(others) - {"docker"} <= STATE and ("docker" not in others or docker_reads):
        return "state", others
    return "effect", others


def usage_lines(param: str, path: str, text: str) -> list[int]:
    if path.endswith(".erb"):
        pat = re.compile(rf"@{param}\b|scope\[['\"](?:::)?{param}['\"]\]|lookupvar\(['\"](?:::)?{param}['\"]\)")
    else:
        pat = re.compile(rf"\$\{{?(?:::)?{param}\b")
    comment = path.endswith(".pp")  # a template's `#` line is output text: what it interpolates is rendered
    return [i for i, line in enumerate(text.splitlines(), 1)
            if pat.search(line) and not (comment and line.lstrip().startswith("#"))]


def class_defaults(files: list[tuple[str, str]], cls: str) -> dict:
    """The literal defaults of the class's (or define's) parameters, from its baseline manifest: name -> value, for the
    literals JSON can hold (booleans, numbers, strings, undef, empty arrays and hashes); anything else is left out."""
    text = next((t for p, t in files if p == f"manifests/{cls}.pp"), "")
    m = re.search(r"\b(?:class|define)\s+[\w:]+\s*\((.*?)\)\s*(?:inherits\s+[\w:]+\s*)?\{", text, re.S)
    out = {}
    for name, lit in re.findall(r"\$(\w+)\s*=\s*([^,\n]+?)\s*,?\s*(?:#.*)?$", m.group(1) if m else "", re.M):
        lit = lit.strip()
        if lit in ("true", "false"):
            out[name] = lit == "true"
        elif lit == "undef":
            out[name] = None
        elif re.fullmatch(r"-?\d+", lit):
            out[name] = int(lit)
        elif re.fullmatch(r"'[^']*'|\"[^\"$]*\"", lit):
            out[name] = lit[1:-1]
        elif re.fullmatch(r"\[\s*\]", lit):
            out[name] = []
        elif re.fullmatch(r"\{\s*\}", lit):
            out[name] = {}
    return out


def run_fixtures(cls: str, data: dict, params_dirs: list[Path] | None = None) -> dict:
    """Run name -> (node kind, the params its fixture sets as a dict, the fixture's path)."""
    from behaviour import manifest, setfile  # noqa: PLC0415
    if params_dirs is None:
        import behaviour_lab  # noqa: PLC0415
        params_dirs = [behaviour_lab.params_dir(), REPO / "spec" / "behaviour" / "fixtures" / "params"]
    runs = os_branches.set_runs(data)
    out = {}
    for run, kind in runs.items():
        v = next((v for v in data.get("variants") or [] if v["name"] == run), {})
        variant = v.get("params") if run != "base" else None
        if run != "base" and not variant:
            out[run] = (kind, {}, None)  # a variant with no params fixture of its own (another node kind, a fixture)
            continue
        f = manifest.params_file(cls, cls, kind, variant, params_dirs)
        try:
            params = json.loads(f.read_text()) if f else {}
        except (OSError, ValueError):
            params = {}
        out[run] = (kind, params if isinstance(params, dict) else {}, f)
    del setfile
    return out


def production(cls: str, param: str) -> str:
    import fleet_variants  # noqa: PLC0415
    if cls not in fleet_variants.PASSWD_LAYER and not fleet_variants.fleet_dir().is_dir():
        return "unknown (no fleet data here)"
    try:
        return str(fleet_variants.count(cls, param))
    except (OSError, SystemExit):
        return "unknown (fleet data not readable)"


def coverage(cls: str, data: dict | None = None, params_dirs: list[Path] | None = None,
             prod=production) -> list[dict]:
    """One row per (parameter, run that sets it)."""
    if data is None:
        import phase3  # noqa: PLC0415
        data = yaml.safe_load(phase3.set_path(cls).read_text())
    if "deferred" in data:
        return []
    _, files = os_branches.class_files(cls)
    default_path = f"manifests/{cls}.pp"
    fixtures = run_fixtures(cls, data, params_dirs)
    defaults = class_defaults(files, cls)
    base_params = fixtures.get("base", (None, {}, None))[1]
    checks = {c["id"]: c for c in data.get("checks") or []}
    row_of = {cid: r for r in data.get("outcomes") or [] for cid in r.get("checks") or []}
    open_rows = [r for r in data.get("outcomes") or [] if "uncovered" in r]
    rows = []
    for run, (kind, params, _) in fixtures.items():
        for p in params:
            if run != "base" and p in base_params and params[p] == base_params[p]:
                continue
            lines = {path: usage_lines(p, path, text) for path, text in files}
            lines = {k: v for k, v in lines.items() if v}
            row = {"param": p, "run": run, "kind": kind, "lines": {k: v for k, v in lines.items()},
                   "production": prod(cls, p), "status": None, "by": [], "whole_file": []}
            if p in defaults and defaults[p] == params[p]:
                row["status"] = "the class default"  # the fixture names it, but nothing differs from leaving it out
            for cid, c in checks.items():
                if c.get("variant", "base") != run:
                    continue
                refs = [r for ref in c.get("derived_from") or [] for r in os_branches.ref_ranges(ref)]
                refs += os_branches.parse_from((row_of.get(cid) or {}).get("from", ""), default_path)
                specific = [(pa, a, b) for pa, a, b in refs if b < 10 ** 9]
                whole = {pa for pa, a, b in refs if b >= 10 ** 9}
                if any(os_branches.overlaps(specific, path, n, n) for path, ns in lines.items() for n in ns):
                    kind_, why = judge_check(c)
                    row["by"].append({"check": cid, "judged": kind_, "why": why})
                elif whole & set(lines):
                    row["whole_file"].append(cid)
            for r in open_rows:
                u = r["uncovered"]
                if p in (u.get("accepted_gap") or []):
                    row["status"] = "accepted gap"
                elif re.search(rf"\b{re.escape(p)}\b", f"{r.get('outcome', '')} {u.get('why', '')} {u.get('lifted_by', '')}") \
                        and not row["status"]:
                    row["status"] = "named by an open row"
            if row["status"] == "the class default":
                pass
            elif any(b["judged"] == "effect" for b in row["by"]):
                row["status"] = "effect shown"
            elif any(b["judged"] == "state" for b in row["by"]):
                row["status"] = row["status"] or "state read only"
            elif row["by"]:
                row["status"] = row["status"] or "rendering only"
            elif row["whole_file"]:
                row["status"] = row["status"] or "whole-file citation only"
            else:
                row["status"] = row["status"] or "NOT SHOWN"
            rows.append(row)
    return rows


def lines_text(lines: dict) -> str:
    return "; ".join(f"{p}:{','.join(map(str, ns))}" for p, ns in lines.items()) or "read nowhere in its files"


def show_coverage(cls: str, rows: list[dict], out=print) -> None:
    if not rows:
        out(f"PARAMETERS {cls}: no run's params fixture sets one (or the set is deferred)")
        return
    weak = sum(r["status"] not in ("effect shown", "accepted gap", "the class default") for r in rows)
    out(f"PARAMETERS {cls}: {len(rows)} set by its runs, {weak} not shown in effect (variant_params.py; "
        "HQ 2026-12-02 (2) ruling 3)")
    out("  (effect/state/rendering is the tool's reading of each probe's commands: a lead, judge it)")
    for r in rows:
        out(f"- {r['param']} [{r['run']} run, on {r['kind']}] production: {r['production']}")
        out(f"    read at: {lines_text(r['lines'])}")
        out(f"    {r['status']}" + "".join(
            f"\n      {b['judged']}: check {b['check']}" + (f" ({', '.join(b['why'])})" if b["why"] else "")
            for b in r["by"]) + (f"\n      whole-file citation: {', '.join(r['whole_file'])}" if r["whole_file"] else ""))


def record(rows: list[dict]) -> list[dict]:
    """What a verdict keeps."""
    return [{"param": r["param"], "run": r["run"], "production": r["production"], "status": r["status"],
             "by": [f"{b['judged']}: {b['check']}" for b in r["by"]]} for r in rows]


def cmd_table(classes: list[str]) -> int:
    import phase3  # noqa: PLC0415
    classes = classes or sorted(p.stem for p in phase3.sets_dir().glob("*.yml"))
    print("| class | parameter | run | production | coverage |")
    print("|---|---|---|---:|---|")
    totals: dict[str, int] = {}
    none = []
    for cls in classes:
        rows = coverage(cls)
        if not rows:
            none.append(cls)
            continue
        for r in rows:
            totals[r["status"]] = totals.get(r["status"], 0) + 1
            by = ", ".join(f"{b['check']} ({b['judged']})" for b in r["by"])
            wf = f"; whole file: {', '.join(r['whole_file'])}" if r["whole_file"] and not r["by"] else ""
            print(f"| {cls} | {r['param']} | {r['run']} | {r['production']} | {r['status']}"
                  f"{': ' + by if by else ''}{wf} |")
    print("\n" + ", ".join(f"{n} {k}" for k, n in sorted(totals.items())))
    print(f"\nNo parameter set by a run, or a deferred set ({len(none)}): {', '.join(none)}")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "coverage":
        cls = module_name.short(argv[1])
        show_coverage(cls, coverage(cls))
        return 0
    if argv[:1] == ["table"]:
        return cmd_table([module_name.short(c) for c in argv[1:]])
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
