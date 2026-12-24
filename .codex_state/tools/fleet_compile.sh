#!/usr/bin/env bash
# The remote script's lines are written for the master's shell to expand, so they are single-quoted on purpose.
# shellcheck disable=SC2016
# ---------------------------------------------------------------------------
# HQ 2026-12-15 (5) item 2: the fleet compile (plan: escalations/hq-2026-12-15-2-documentation-report.md §4). Compiles
# every production machine's catalog on the lab master against infra_populi, under three fact sets, and applies nothing.
# Run after fleet_compile_bundle.sh put Salatiel's bundle in /root/p8-fleet on the master. The master only: no node is
# started. Under the lab lock (lab_exec.sh). At its end it removes the environment and /root/p8-fleet (the bundle, the
# labels, the facts, the Hiera data, its work files) and the caches the compiles wrote under a machine's name, and
# checks the removal, whatever the outcome.
#
#   .codex_state/tools/fleet_compile.sh                       build, send, compile, print COMPILE RESULTS, remove
#   .codex_state/tools/fleet_compile.sh --print-remote <file> write the script the master runs, send nothing (tests)
#
# The environment `fleetcompile`, beside the harness's `production` (never touched):
#   modules/infra_populi       this repository at HEAD (git archive; the commit is printed)
#   modules/meaningful_puppet  ~/work/meaningful_puppet at its HEAD, converted for the rename (convert_consumers.py)
#   manifests/                 puppet-nodes' node files by the existing filter (every group but deleted/, tests/ and the
#                              passwd/ layer, which is never read) and its top-level common.pp (the site variables the
#                              node files read), converted; in common.pp the value of every variable whose name looks
#                              secret (the export's rule: password|pwd|pass|secret|token|credential|private|key|hash) is
#                              a placeholder of the same shape (a hash or array keeps its structure and hash keys, every scalar leaf replaced)
#   modules/meaningful_puppet/files/<name>  an empty stand-in for each file its code reads that the repository lacks
#                              (generated on the production master)
#   manifests/zz_p8fleet_standins.pp  an empty class for each passwd* class the node files declare and nothing defines
#                              (the passwd/ layer), and a placeholder for each Hashman user variable they read
#                              ($::<user>_pwd_hash, _ssh_key, _cname; HQ 2026-12-15 (3): placeholders)
#   hiera.yaml + its datadir   the bundle's, already converted by the install step; eyaml levels are read as plain YAML
#                              (no keys: an encrypted value is a stand-in string)
#   modulepath                 modules : production's (the lab Puppetfile's pins) : the base modulepath
# Fact sets (fleet_compile_filter.py facts): as exported; without legacy facts (the names `puppet facts show
# --show-legacy` adds on the lab master), with the lab agent's version; as Ubuntu 26.04 (Debian-family machines only).
# Every set carries the module's own fact infra_populi_agent with production's agent paths (F1), as any agent reports
# it after its first pluginsync from a master serving infra_populi.
# Output: counts on the way, then COMPILE RESULTS (fleet_compile_filter.py report): labels, error kinds, public class
# names, module file:line. Never a hostname, certname, node-file name, value or compiler message text.
# P8_FLEET_DIR (default ~/work/puppet-nodes), P8_COMPANY_DIR (default ~/work/meaningful_puppet).
# Exit: the remote script's (0 done, 1 refused or failed); 2 usage.
# ---------------------------------------------------------------------------
set -euo pipefail
TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${TOOLS}/../.." && pwd)"
FLEET="${P8_FLEET_DIR:-$HOME/work/puppet-nodes}"
COMPANY="${P8_COMPANY_DIR:-$HOME/work/meaningful_puppet}"

print_remote=""
if [[ "${1:-}" == "--print-remote" ]]; then
  [[ -n "${2:-}" ]] || { echo "usage: fleet_compile.sh [--print-remote <file>]" >&2; exit 2; }
  print_remote="$2"
elif [[ $# -gt 0 ]]; then
  echo "usage: fleet_compile.sh [--print-remote <file>]" >&2; exit 2
fi
[[ -d "$FLEET" && -f "$FLEET/common.pp" ]] || { echo "no puppet-nodes clone with common.pp at ${FLEET}" >&2; exit 2; }
[[ -d "$COMPANY/manifests" ]] || { echo "no meaningful_puppet clone at ${COMPANY}" >&2; exit 2; }

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
env="$work/env"
mkdir -p "$env/modules/infra_populi" "$env/modules/meaningful_puppet" "$env/manifests"
commit="$(git -C "$REPO" rev-parse --short HEAD)"
git -C "$REPO" archive HEAD manifests templates files lib metadata.json | tar -C "$env/modules/infra_populi" -xf -
company_commit="$(git -C "$COMPANY" rev-parse --short HEAD)"
git -C "$COMPANY" archive HEAD | tar -C "$env/modules/meaningful_puppet" -xf -
fleet_commit="$(git -C "$FLEET" rev-parse --short HEAD 2>/dev/null || echo unknown)"

# The node files (relative paths kept), common.pp scrubbed, the stand-ins, and the public variable names; counts only.
python3 - "$FLEET" "$env" "$REPO" <<'PY'
import re, shutil, sys
from pathlib import Path
fleet, env, repo = (Path(a) for a in sys.argv[1:4])
# the modules on the compile's modulepath (the lab's Puppetfile, the site draft): their main classes are not site classes
# (pass 10, 2026-12-17: a stand-in for `gitlab` shadowed the module's class on 6 machines)
module_names = {"infra_populi", "meaningful_puppet"}
for pf in (repo / ".codex_state/lab/Puppetfile", repo / ".codex_state/lab/site_Puppetfile.draft", repo / "Puppetfile"):
    if pf.is_file():
        module_names |= set(re.findall(r"^mod\s+['\"][A-Za-z0-9]+[-/]([a-z][a-z0-9_]*)['\"]", pf.read_text(), re.M))
SKIP = {"deleted", "tests", "passwd"}
SECRET = re.compile(r"password|pwd|pass|secret|token|credential|private|key|hash", re.I)
HASHMAN = re.compile(r"_(pwd_hash|ssh_key|cname)$")
nodes = []
for p in sorted(fleet.rglob("*.pp")):
    rel = p.relative_to(fleet).parts
    if ".git" in rel or len(rel) < 2 or rel[0] in SKIP:
        continue
    dst = env / "manifests" / Path(*rel)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(p, dst)
    nodes.append(dst)

def value_end(text, i):
    """The end of the expression that starts at i: brackets and quotes balanced, up to the newline at depth 0."""
    depth, q = 0, None
    while i < len(text):
        c = text[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "'\"":
            q = c
        elif c in "[{(":
            depth += 1
        elif c in "]})":
            depth -= 1
        elif c == "\n" and depth <= 0:
            return i
        i += 1
    return i

def leaves_scrubbed(text):
    """A hash or array literal with its structure and hash keys kept and every scalar leaf replaced ('p8-scrubbed', 0
    for a number); variables, booleans and undef stay. A lookup by key and a walk over the structure still work."""
    toks = re.findall(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|=>|[\[\]{}(),]|\s+|\$[\w:]+|[^\s\[\]{}(),'\"=]+|=", text)
    out = []
    for i, t in enumerate(toks):
        nxt = next((x for x in toks[i + 1:] if not x.isspace()), "")
        if t.isspace() or t in ("[", "]", "{", "}", "(", ")", ",", "=>", "=") or t.startswith("$") \
                or t in ("true", "false", "undef") or nxt == "=>":
            out.append(t)
        elif re.fullmatch(r"-?\d+(\.\d+)?", t):
            out.append("0")
        else:
            out.append("'p8-scrubbed'")
    return "".join(out)


common = (fleet / "common.pp").read_text()
out, pos, scrubbed = [], 0, 0
for m in re.finditer(r"^[ \t]*\$(\w+)[ \t]*=[ \t]*", common, re.M):
    if m.start() < pos or not SECRET.search(m.group(1)):
        continue
    end = value_end(common, m.end())
    first = common[m.end():m.end() + 1]
    ph = leaves_scrubbed(common[m.end():end]) if first in "[{" else None
    if ph is None:
        ph = "0" if re.match(r"\d", first) else "'p8-scrubbed'"
    out.append(common[pos:m.end()] + ph)
    pos = end
    scrubbed += 1
out.append(common[pos:])
(env / "manifests" / "common.pp").write_text("".join(out))

# HQ 2026-12-19 (5) item 1: the key forms of the site's Splunk keys the copied code looks up, for the placeholder
# level built on the master (fleet_compile_filter.py placeholders); the count only is printed
sys.path.insert(0, str(repo / ".codex_state" / "tools"))
import fleet_compile_filter  # noqa: E402
_all = [p.read_text(errors="replace") for p in (env / "manifests").rglob("*.pp")]
_all += [p.read_text(errors="replace") for p in (env / "modules" / "meaningful_puppet").rglob("*.pp")]
splunk = fleet_compile_filter.splunk_forms(_all)
import json as _json  # noqa: E402
(env / "p8fleet_splunk_forms.json").write_text(_json.dumps(splunk) + "\n")
print(f"Splunk keys: {len(splunk)} lookup form(s) get placeholder values on the master (site keys; names not printed)")

# HQ 2026-12-19 (5) item 4 (cutover row 26): a top-level class named like a node statement is renamed by adding
# `_config` (convert_consumers.py's node-class rule), never the node statement; done before the stand-ins, so the
# renamed class gets one like any site class defined outside the copied files
sys.path.insert(0, str(repo / ".codex_state" / "tools"))
import convert_consumers  # noqa: E402
convert_consumers.QUIET = True
_root = env / "manifests"
_texts = [t for _, t in convert_consumers.pp_texts(_root)]
renamed = sum(1 for n in convert_consumers.node_names(_root)
              if any(p.search(t) for p in convert_consumers.node_class_patterns(n) for t in _texts))
convert_consumers.node_class_convert(_root, False)

texts = [p.read_text(errors="replace") for p in nodes]
company = [p.read_text(errors="replace") for p in (env / "modules" / "meaningful_puppet").rglob("*.pp")]
module = [p.read_text(errors="replace") for p in (env / "modules" / "infra_populi" / "manifests").rglob("*.pp")]
ref = set()
for t in texts:
    for m in re.finditer(r"\b(?:include|require|contain)\s+['\"]?(?:::)?([a-z][\w:]*)|\bclass\s*\{\s*['\"](?:::)?([a-z][\w:]*)['\"]", t):
        ref.add(m.group(1) or m.group(2))
defined = set()
for t in texts + company:
    defined |= set(re.findall(r"^\s*class\s+(?:::)?([a-z][\w:]*)", t, re.M))
# every top-level (not namespaced) class the node files declare and no visible file defines: the site's classes of the
# passwd/ layer (never read), not only the passwd* ones (pass 8, 2026-12-17: two are named like node statements, and
# their stand-in shows whether OpenVox 8 accepts a class named like a node)
nodenames = set()
for t in texts:
    nodenames |= set(re.findall(r"^\s*node\s+['\"]([^'\"]+)['\"]", t, re.M))
# pass 9: a stand-in class named exactly like a node statement makes OpenVox 8 refuse the whole environment ("Node ... is
# already defined; cannot be redefined as a class"): left out, so the machines that declare it show that cause alone
passwd = sorted(n for n in ref - defined - module_names if "::" not in n and n not in nodenames)
clashing = sorted(n for n in ref - defined - module_names if "::" not in n and n in nodenames)
params = {n: set() for n in passwd}  # the parameter names the node files pass to each stand-in (resource-like form)
# never a stand-in parameter: `name`/`title` (a class cannot declare them: the final pass, 2026-12-24, a syntax error in
# the stand-ins stopped every machine) and the metaparameters, which every class accepts without declaring them
RESERVED_PARAMS = {"name", "title", "alias", "audit", "before", "loglevel", "noop", "notify", "require", "schedule",
                   "stage", "subscribe", "tag"}
for t in texts:
    for m in re.finditer(r"\bclass\s*\{\s*['\"](?:::)?([a-z][\w:]*)['\"]\s*:", t):
        if m.group(1) in params:
            depth, i = 1, m.end()
            while i < len(t) and depth:
                depth += {"{": 1, "}": -1}.get(t[i], 0)
                i += 1
            params[m.group(1)] |= set(re.findall(r"^\s*(\w+)\s*=>", t[m.end():i], re.M)) - RESERVED_PARAMS
hashman = set()
for t in texts + company:
    hashman |= {v for v in re.findall(r"\$(?:::)?([a-z_][a-z0-9_]*)", t) if HASHMAN.search(v)}
lines = ["# P8 fleet compile stand-ins (fleet_compile.sh): the passwd/ layer's classes and Hashman's user variables"]
lines += [f"class {n} ({', '.join(f'${p} = undef' for p in sorted(params[n]))}) {{}}" for n in passwd]
lines += [f"${v} = 'p8-placeholder'" for v in sorted(hashman)]
(env / "manifests" / "zz_p8fleet_standins.pp").write_text("\n".join(lines) + "\n")

# Files meaningful_puppet's code reads that its repository does not hold (generated on the production master, e.g.
# by a script of its own): an empty stand-in each, so the compile goes past them.
mp = env / "modules" / "meaningful_puppet"
wanted = set()
for p in list(mp.rglob("*.pp")) + list(mp.rglob("*.epp")) + list(mp.rglob("*.erb")):
    txt = p.read_text(errors="replace")
    wanted |= set(re.findall(r"file\(\s*['\"]meaningful_puppet/([\w./-]+)['\"]", txt))
    wanted |= set(re.findall(r"puppet:///modules/meaningful_puppet/([\w./-]+)", txt))
generated = 0
for rel in sorted(wanted):
    f = mp / "files" / rel
    if ".." not in rel and not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("")
        generated += 1

public = set()
for t in module + company:
    public |= {v for v in re.findall(r"\$(?:::)?([a-z_][a-z0-9_]*)", t) if not HASHMAN.search(v)}
for p in list((env / "modules" / "infra_populi" / "templates").rglob("*")) + list((env / "modules" / "meaningful_puppet").rglob("*.erb")):
    if p.is_file():
        public |= set(re.findall(r"@([a-z_][a-z0-9_]*)", p.read_text(errors="replace")))
(env.parent / "vars.txt").write_text("\n".join(sorted(public)) + "\n")
print(f"node files: {len(nodes)}; common.pp: {scrubbed} secret-looking value(s) replaced; "
      f"stand-ins: {len(passwd)} passwd-layer class(es) ({sum(1 for n in passwd if not n.startswith('passwd'))} not named passwd*), {len(hashman)} Hashman variable(s), "
      f"{generated} meaningful_puppet file(s) its repository lacks (empty); "
      f"{renamed} class(es) named like a node statement renamed with _config (cutover row 26); "
      f"{len(clashing)} class(es) named like a node statement left without a stand-in")
PY

conv=(env P8_MODULE_NAME=infra_populi python3 "${TOOLS}/convert_consumers.py")
for d in "$env/manifests" "$env/modules/meaningful_puppet"; do
  "${conv[@]}" convert "$d" --to infra_populi --quiet | sed "s#${work}/env/##"
  if ! "${conv[@]}" check "$d" --quiet | sed "s#${work}/env/##"; then
    echo "REFUSED: the conversion left old names (counts above); nothing sent" >&2
    exit 1
  fi
done
# HQ 2026-12-17 ruling 5: the site's own Forge modules (.codex_state/lab/site_Puppetfile.draft), installed by r10k into
# this environment only (site-modules), never into the lab's production environment
cp "${REPO}/.codex_state/lab/site_Puppetfile.draft" "$env/site_Puppetfile"
cat > "$env/environment.conf" <<'EOF'
modulepath = modules:site-modules:/etc/puppetlabs/code/environments/production/modules:$basemodulepath
EOF

remote="$work/remote.sh"
{
  echo 'set -euo pipefail'
  echo 'umask 077'
  echo 'F=/root/p8-fleet; E=/etc/puppetlabs/code/environments/fleetcompile; W=/root/p8-fleet/work; M=/root/.p8-fleet-start'
  echo "echo 'sources: infra_populi ${commit}; meaningful_puppet ${company_commit}; puppet-nodes ${fleet_commit}'"
  cat <<'EOF'
[ -f "$F/bundle/labels.tsv" ] || { echo "REFUSED: no bundle on the master (fleet_compile_bundle.sh first)"; exit 1; }
cleanup() {
  rc=$?
  certs="$(cut -f1 "$F/bundle/labels.tsv" 2>/dev/null || true)"
  left=0
  for d in /opt/puppetlabs/puppet/cache /opt/puppetlabs/server/data/puppetserver; do
    [ -d "$d" ] || continue
    while IFS= read -r f; do
      b="$(basename "$f")"; b="${b%.*}"
      if grep -qxF -- "$b" <<<"$certs"; then rm -f -- "$f"; left=$((left + 1)); fi
    done < <(find "$d" -type f -newer "$M" 2>/dev/null)
  done
  rm -rf "$E" "$F"
  rm -f "$M"
  if [ -e "$E" ] || [ -e "$F" ]; then echo "REMOVAL FAILED: the environment or /root/p8-fleet is still on the master"; exit 1; fi
  echo "REMOVED: the fleetcompile environment and /root/p8-fleet (bundle, labels, facts, Hiera, work files): verified absent; ${left} cache file(s) written under a machine's name removed"
  exit "$rc"
}
touch "$M"
trap cleanup EXIT
rm -rf "$E" "$W"; mkdir -p "$E" "$W/sets"
EOF
  echo "base64 -d <<'P8_ENV_B64' | tar -C \"\$E\" -xzf - --no-same-owner"
  tar -C "$env" -czf - . | base64 -w 76
  echo 'P8_ENV_B64'
  echo "cat > \"\$W/vars.txt\" <<'P8_VARS_EOF'"
  cat "$work/vars.txt"
  echo 'P8_VARS_EOF'
  echo "cat > \"\$W/filter.py\" <<'P8_FILTER_EOF'"
  cat "${TOOLS}/fleet_compile_filter.py"
  echo 'P8_FILTER_EOF'
  cat <<'EOF'
cp -a "$F/bundle/hiera/." "$E/"
r10k puppetfile install --puppetfile "$E/site_Puppetfile" --moduledir "$E/site-modules" > "$W/r10k.log" 2>&1 ||
  { echo "REFUSED: r10k could not install the site Puppetfile:"; tail -5 "$W/r10k.log"; exit 1; }
echo "site modules (r10k, this environment only): $(ls "$E/site-modules" | wc -l) installed: $(ls "$E/site-modules" | paste -sd' ')"
# HQ 2026-12-17 ruling 5: the users node files require (`User['<name>']`), declared in the passwd_common stand-in;
# generated here, never printed (counts only)
python3 - "$E/manifests" <<'P8_USERS_EOF'
import re, sys
from pathlib import Path
root = Path(sys.argv[1])
names = set()
common = (root / "common.pp").read_text(errors="replace") if (root / "common.pp").is_file() else ""
for p in root.rglob("*.pp"):
    if p.name == "zz_p8fleet_standins.pp":
        continue
    text = p.read_text(errors="replace")
    names |= set(re.findall(r"\bUser\[\s*['\"]([a-z_][a-z0-9_.-]*)['\"]\s*\]", text))
    # a title held in a variable assigned a literal in the same file or in common.pp (pass 7, 2026-12-17)
    for var in re.findall(r"\bUser\[\s*\$(?:::)?(\w+)\s*\]", text):
        m = (re.search(rf"^\s*\${var}\s*=\s*['\"]([a-z_][a-z0-9_.-]*)['\"]", text, re.M)
             or re.search(rf"^\s*\${var}\s*=\s*['\"]([a-z_][a-z0-9_.-]*)['\"]", common, re.M))
        if m:
            names.add(m.group(1))
declared = set()
for p in root.rglob("*.pp"):
    declared |= set(re.findall(r"\buser\s*\{\s*['\"]([a-z_][a-z0-9_.-]*)['\"]\s*:", p.read_text(errors="replace")))
need = sorted(names - declared)
s = root / "zz_p8fleet_standins.pp"
text = s.read_text()
body = "\n".join(f"  user {{ '{n}': ensure => present }}" for n in need)
new, k = re.subn(r"^class passwd_common \(([^)]*)\) \{\}$", lambda m: f"class passwd_common ({m.group(1)}) {{\n{body}\n}}", text, flags=re.M)
if need and not k:
    text += f"class passwd_common () {{\n{body}\n}}\n"
else:
    text = new
s.write_text(text)
print(f"passwd stand-in: {len(need)} user(s) the node files require, declared (names not printed)")
P8_USERS_EOF
/opt/puppetlabs/puppet/bin/ruby -ryaml -e '
  h = YAML.safe_load(File.read(ARGV[0])) || {}
  abort "REFUSED: the bundle hiera.yaml is not version 5" unless h["version"].to_i == 5
  n = 0
  fix = lambda do |lv|
    next unless lv.is_a?(Hash) && lv["lookup_key"].to_s.include?("eyaml")
    lv.delete("lookup_key"); lv.delete("options"); lv["data_hash"] = "yaml_data"; n += 1
  end
  fix.call(h["defaults"]); Array(h["hierarchy"]).each { |lv| fix.call(lv) }
  # HQ 2026-12-19 (5) item 1: the site Splunk keys, placeholders of their shape, as the last (lowest) level
  h["hierarchy"] = Array(h["hierarchy"]) + [{ "name" => "p8fleet placeholders (site Splunk keys)",
    "datadir" => ".", "path" => "p8fleet_placeholders.yaml", "data_hash" => "yaml_data" }]
  File.write(ARGV[0], h.to_yaml)
  puts "hiera: version 5; #{n} eyaml level(s) read as plain YAML (encrypted values are stand-in strings)"
' "$E/hiera.yaml"
chown -R puppet:puppet "$E"
echo "lab master: $(/opt/puppetlabs/bin/puppet --version) (strict_variables $(/opt/puppetlabs/bin/puppet config print strict_variables))"
/opt/puppetlabs/bin/puppet facts show --render-as json > "$W/plain.json" 2>/dev/null
/opt/puppetlabs/bin/puppet facts show --show-legacy --render-as json > "$W/full.json" 2>/dev/null
cp "$W/plain.json" "$W/lab.json"
find /opt/puppetlabs/puppet/lib/ruby/vendor_ruby/puppet -name '*.rb' -print0 | xargs -0 grep -ohE '[A-Za-z]{2,}' | sort -u > "$W/vocab.txt"
python3 "$W/filter.py" prep "$F/bundle/modules.txt" "$W/vars.txt" "$W/vocab.txt" "$W/public.json" "$W/missing.txt" \
  /etc/puppetlabs/code/environments/production/modules "$E/modules"
# common.pp's variable names, for classifying an undefined variable without naming it (pass 11)
python3 -c 'import json, re, sys; p = json.load(open(sys.argv[1])); p["common_vars"] = re.findall(r"^\s*\$(\w+)\s*=", open(sys.argv[2]).read(), re.M); json.dump(p, open(sys.argv[1], "w"))' "$W/public.json" "$E/manifests/common.pp"
total="$(wc -l < "$F/bundle/labels.tsv")"; n=0; nofacts=0
start=$(date +%s)
: > "$W/results.jsonl"; : > "$W/families"
while IFS=$'\t' read -r cert label; do
  n=$((n + 1))
  f="$F/bundle/facts/$cert.yaml"
  if [ ! -f "$f" ]; then nofacts=$((nofacts + 1)); continue; fi
  /opt/puppetlabs/puppet/bin/ruby -ryaml -rjson -e '
    s = File.read(ARGV[0]).sub(/\A---\s*!ruby\/object:Puppet::Node::Facts/, "---")
    d = YAML.respond_to?(:unsafe_load) ? YAML.unsafe_load(s) : YAML.load(s)
    File.write(ARGV[1], JSON.generate({ "name" => d["name"], "values" => d["values"] }))
  ' "$f" "$W/in.json"
  python3 "$W/filter.py" facts "$W/plain.json" "$W/full.json" "$W/lab.json" "$W/in.json" "$W/sets" "$cert" >> "$W/families"
  python3 "$W/filter.py" placeholders "$E/p8fleet_splunk_forms.json" "$W/in.json" "$cert" "$E/p8fleet_placeholders.yaml"
  chown puppet:puppet "$E/p8fleet_placeholders.yaml"
  for s in exported openvox8 ubuntu2604; do
    [ -f "$W/sets/$s/facts/$cert.yaml" ] || continue
    rc=0
    /opt/puppetlabs/bin/puppet catalog compile "$cert" --environment fleetcompile --facts_terminus yaml \
      --yamldir "$W/sets/$s" --render-as json > "$W/out" 2> "$W/err" || rc=$?
    python3 "$W/filter.py" one "$label" "$s" "$rc" "$W/out" "$W/err" "$W/public.json" "$W/sets/names.json" >> "$W/results.jsonl"
  done
  rm -f "$W/out" "$W/err" "$W/in.json"
  [ $((n % 10)) -ne 0 ] || echo "compiled ${n} of ${total} machine(s)" >&2
done < "$F/bundle/labels.tsv"
echo "machines: ${total}; without a facts file: ${nofacts}; os families: $(sort "$W/families" | uniq -c | awk '{printf "%s %s; ", $2, $1}')"
echo "compile wall time: $(( $(date +%s) - start )) s"
echo "Splunk key placeholders: $(python3 -c 'import json, sys; print(len(json.load(open(sys.argv[1]))))' "$E/p8fleet_placeholders.yaml" 2>/dev/null || echo 0) key(s) (names not printed)"
python3 "$W/filter.py" report "$W/results.jsonl" "$W/missing.txt"
EOF
} > "$remote"

if [[ -n "$print_remote" ]]; then
  cp "$remote" "$print_remote"
  echo "remote script written; nothing sent"
  exit 0
fi
"${TOOLS}/lab_exec.sh" puppet8master 'sudo -n bash -s' < "$remote"
