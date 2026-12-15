#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# HQ 2026-12-15 (3), the compile run: for Salatiel to READ and then run on the PRODUCTION master (never run by the
# advisor there). Read-only on the master: it reads the Puppet server's facts cache, the production environment's Hiera
# data and the module list, and writes one bundle in the directory given. It prints counts only: no hostname, certname,
# file name or value is ever printed.
#
#   sudo bash prod_compile_export.sh <output dir> [--days N] [--facts-dir DIR] [--env-dir DIR] [--scrub-key REGEX]...
#   sudo bash prod_compile_export.sh --list-keys [--env-dir DIR] [--scrub-key REGEX]...
#       print every Hiera key name (key paths, at any depth) with "scrubbed" or "kept", never a value, and write nothing:
#       check the list before bundling, and add --scrub-key for a secret name the default misses.
#
# Secrets do not leave the production master (HQ 2026-12-15 (4)): in the copy of the Hiera data, the value of every key
# whose own name (after its last `::`) matches password|pwd|pass|secret|token|credential|private|key|hash, or a
# --scrub-key REGEX (case-insensitive; repeatable), is replaced by a placeholder of the same type ("p8-scrubbed", 0,
# false; an array or hash keeps its shape). Encrypted values (ENC[...]) are left as they are. The scrubbing runs in the
# Ruby that ships with the agent (/opt/puppetlabs/puppet/bin/ruby): nothing is installed. A data file that does not
# parse is left out of the bundle, never copied unscrubbed; so is any file that is not YAML/eyaml/JSON data.
#
# The output directory (when this run creates it, with any parent it creates) is the caller's sudo user's, mode 0700.
# The bundle, <output dir>/infra_populi-compile-bundle.tar.gz (mode 0600, owned by the caller's sudo user), holds:
#   facts/<certname>.yaml   the facts of every node that checked in within N days (default 30), without the SSH host
#                           keys (the structured `ssh` fact, the ssh*key facts, sshfp_*) and without serialnumber, uuid,
#                           dmi, trusted, macaddress*, boardserialnumber, boardassettag, chassisassettag. Other ssh*
#                           facts stay: the module reads ssh_server_version_release (ssh_secure.pp:60).
#   labels.tsv              certname<TAB>label (m001, m002, ... in random order). It travels in the bundle and sits on
#                           the lab master (root-only) for the run, which prints labels only and removes it at its end.
#                           The copy written beside the bundle is the one that stays with you.
#   hiera/hiera.yaml, hiera/<datadir>/...  the production environment's hiera.yaml and its data files, scrubbed as above.
#                           The install step on the lab master converts the keys for the rename and prints counts only
#                           (Hiera file names can be machine names). Encryption keys (hiera-eyaml) are not copied.
#   modules.txt             `puppet module list` for the production environment (module names, versions, paths).
#   summary.txt             the counts this script printed.
# Without --facts-dir it takes the first of these that holds *.yaml files: the puppetserver cache
# (/opt/puppetlabs/server/data/puppetserver/yaml/facts), the agent-side vardir (/opt/puppetlabs/puppet/cache/yaml/facts)
# and the pre-AIO path (/var/lib/puppet/yaml/facts). --env-dir defaults to
# /etc/puppetlabs/code/environments/production. P8_NOW (epoch seconds), P8_PUPPET (the puppet binary) and P8_RUBY (the
# agent's ruby) are for tests.
# ---------------------------------------------------------------------------
set -euo pipefail
umask 077

out="" days=30 facts_dir="" env_dir="/etc/puppetlabs/code/environments/production" list_keys="" extra_re=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --days) days="$2"; shift 2 ;;
    --facts-dir) facts_dir="$2"; shift 2 ;;
    --env-dir) env_dir="$2"; shift 2 ;;
    --list-keys) list_keys=1; shift ;;
    --scrub-key) [[ -n "${2:-}" ]] || { echo "--scrub-key takes a regular expression" >&2; exit 2; }
                 extra_re="${extra_re:+${extra_re}|}(${2})"; shift 2 ;;
    -h|--help) sed -n '2,48p' "$0"; exit 0 ;;
    *) [[ -z "$out" ]] || { echo "one output directory only" >&2; exit 2; }; out="$1"; shift ;;
  esac
done
secret_re="password|pwd|pass|secret|token|credential|private|key|hash${extra_re:+|${extra_re}}"
ruby="${P8_RUBY:-/opt/puppetlabs/puppet/bin/ruby}"
[[ -x "$ruby" ]] || { echo "the agent's ruby is not at ${ruby}: nothing exported (Hiera is never bundled unscrubbed)" >&2; exit 1; }
[[ -f "$env_dir/hiera.yaml" ]] || { echo "no hiera.yaml in $env_dir (give the environment with --env-dir)" >&2; exit 1; }
datadir="$(sed -n -E 's/^ +datadir: *"?([^"#]*[^"# ])"? *$/\1/p' "$env_dir/hiera.yaml" | head -1)"
datadir="${datadir:-data}"

scrubber="$(mktemp)"
trap 'rm -f "$scrubber"' EXIT
cat > "$scrubber" <<'P8_RUBY_SCRUB'
# HQ 2026-12-15 (4): scrub Hiera values whose key name looks secret, with the Ruby that ships with the agent.
#   ruby hiera_scrub.rb scrub <regex> <file>...   rewrite each file in place; print "scrubbed N kept M left-out L"
#   ruby hiera_scrub.rb list  <regex> <file>...   print "scrubbed|kept<TAB>key path" per distinct key path, no value
# A key, at any depth, whose own name (the part after its last `::`, so a namespace such as hashman:: never counts)
# matches <regex> (case-insensitive) gets a placeholder of its value's type: a string
# "p8-scrubbed", a number 0, a boolean false, nil stays nil, an array or hash keeps its shape with every leaf replaced.
# A value that is encrypted (a string starting ENC[) is left as it is. A file that does not parse is left out (deleted
# from the copy, counted), never kept unscrubbed. YAML (.yaml .yml .eyaml) and JSON (.json).
require 'yaml'
require 'json'
require 'date'

mode, pattern, *files = ARGV
abort('usage: hiera_scrub.rb scrub|list <regex> <file>...') unless %w[scrub list].include?(mode) && pattern
SECRET = Regexp.new(pattern, Regexp::IGNORECASE)
PLACEHOLDER = 'p8-scrubbed'.freeze

def load_yaml(text)
  # Psych before 3.1 (puppet-agent 5's Ruby 2.4 has Psych 2.2) takes positional arguments only, and would read the
  # keywords as a positional hash without an error; Psych 4 takes keywords only.
  if Gem::Version.new(Psych::VERSION) >= Gem::Version.new('3.1')
    YAML.safe_load(text, permitted_classes: [Date, Time, Symbol], aliases: true)
  else
    YAML.safe_load(text, [Date, Time, Symbol], [], true)
  end
end

def encrypted?(value)
  value.is_a?(String) && value.lstrip.start_with?('ENC[')
end

def placeholder(value)
  return value if encrypted?(value)
  case value
  when Hash then value.each_with_object({}) { |(k, v), h| h[k] = placeholder(v) }
  when Array then value.map { |v| placeholder(v) }
  when String then PLACEHOLDER
  when Integer then 0
  when Float then 0.0
  when true, false then false
  when nil then nil
  else PLACEHOLDER
  end
end

# Walk a value; a matching key's whole value is replaced. Yields (path, scrubbed?) for every key.
def walk(value, path, &blk)
  case value
  when Hash
    value.each_with_object({}) do |(k, v), out|
      p = path.empty? ? k.to_s : "#{path}.#{k}"
      if SECRET.match?(k.to_s.split('::').last.to_s)
        blk.call(p, true)
        out[k] = placeholder(v)
      else
        blk.call(p, false)
        out[k] = walk(v, p, &blk)
      end
    end
  when Array
    value.map { |v| walk(v, path, &blk) }
  else
    value
  end
end

scrubbed = 0
kept = 0
left_out = 0
seen = {}
files.each do |f|
  text = File.read(f)
  json = File.extname(f) == '.json'
  begin
    data = json ? JSON.parse(text) : load_yaml(text)
  rescue StandardError
    left_out += 1
    File.delete(f) if mode == 'scrub'
    next
  end
  next if data.nil? || data == false # an empty file stays as it is
  out = walk(data, '') do |p, s|
    s ? scrubbed += 1 : kept += 1
    seen[p] = s || seen[p] || false
  end
  next unless mode == 'scrub'
  File.write(f, json ? JSON.pretty_generate(out) + "\n" : YAML.dump(out))
end

if mode == 'list'
  seen.keys.sort.each { |p| puts "#{seen[p] ? 'scrubbed' : 'kept'}\t#{p}" }
  # the paths under a scrubbed key are not walked, so not listed
else
  puts "scrubbed #{scrubbed} kept #{kept} left-out #{left_out}"
end
P8_RUBY_SCRUB

data_files() {  # NUL-separated data files under a directory
  find "$1" -type f \( -name '*.yaml' -o -name '*.yml' -o -name '*.eyaml' -o -name '*.json' \) -print0
}

if [[ -n "$list_keys" ]]; then
  [[ -d "$env_dir/$datadir" ]] || { echo "no data directory $env_dir/$datadir" >&2; exit 1; }
  # xargs may run the scrubber more than once on a large tree: merge the lists (a name scrubs or not the same everywhere)
  data_files "$env_dir/$datadir" | xargs -0 -r "$ruby" "$scrubber" list "$secret_re" | sort -t "$(printf '\t')" -k2,2 -u
  exit 0
fi

[[ -n "$out" ]] || { echo "usage: sudo bash prod_compile_export.sh <output dir> [--days N] [--facts-dir DIR] [--env-dir DIR] [--scrub-key REGEX]... | --list-keys" >&2; exit 2; }
[[ "$days" =~ ^[0-9]+$ ]] || { echo "--days takes a whole number" >&2; exit 2; }
if [[ -z "$facts_dir" ]]; then
  for d in /opt/puppetlabs/server/data/puppetserver/yaml/facts /opt/puppetlabs/puppet/cache/yaml/facts \
           /var/lib/puppet/yaml/facts; do
    if compgen -G "$d/*.yaml" >/dev/null; then facts_dir="$d"; break; fi
  done
fi
[[ -n "$facts_dir" && -d "$facts_dir" ]] || { echo "no facts cache found (give it with --facts-dir)" >&2; exit 1; }
puppet="${P8_PUPPET:-/opt/puppetlabs/bin/puppet}"
now="${P8_NOW:-$(date +%s)}"

# The output directory, and each parent this run creates, belong to the caller (HQ 2026-12-15 (5) item 3): made by root
# under umask 077, the caller could neither read nor remove them. A directory that existed before is left as it is.
owner="${SUDO_USER:-$(id -un)}"
created=()
d="$out"
while [[ ! -e "$d" ]]; do created+=("$d"); d="$(dirname "$d")"; done
mkdir -p "$out"
if [[ ${#created[@]} -gt 0 ]]; then
  chown "${owner}:" "${created[@]}" 2>/dev/null || chown "$owner" "${created[@]}" 2>/dev/null || true
fi
work="$(mktemp -d "$out/.bundle.XXXXXX")"
trap 'rm -rf "$work"; rm -f "$scrubber"' EXIT
mkdir -p "$work/facts" "$work/hiera"

# Facts: a top-level fact sits at the indentation of the first key under `values:`; a dropped fact goes with every
# deeper-indented line after it (its nested value).
strip_facts() {
  awk '
    BEGIN { drop_re = "^(ssh|ssh[a-z0-9]*key|sshfp_[a-z0-9_]*|serialnumber|uuid|dmi|trusted|macaddress[a-z0-9_]*|boardserialnumber|boardassettag|chassisassettag)$" }
    /^values:/ { invalues = 1; print; next }
    invalues && ind == "" && match($0, /^ +/) { ind = RLENGTH }
    invalues && ind != "" {
      match($0, /^ */); cur = RLENGTH
      if (cur == ind && $0 ~ /^ +[^ #-]/) {
        key = $0; sub(/^ +/, "", key); sub(/:.*/, "", key); gsub(/"/, "", key)
        dropping = (key ~ drop_re); if (dropping) { dropped++ }
        if (!dropping) print
        next
      }
      if (cur < ind && $0 !~ /^ *$/) { invalues = 0; dropping = 0; print; next }
      if (!dropping) print
      next
    }
    { print }
    END { print dropped + 0 > "/dev/stderr" }
  ' "$1"
}

kept=0 older=0 dropped_total=0
: > "$work/certnames"
while IFS= read -r -d '' f; do
  age_days=$(( (now - $(stat -c %Y "$f")) / 86400 ))
  if (( age_days > days )); then older=$((older + 1)); continue; fi
  name="$(basename "$f" .yaml)"
  n="$(strip_facts "$f" 2>&1 >"$work/facts/$name.yaml")"
  dropped_total=$((dropped_total + n))
  printf '%s\n' "$name" >> "$work/certnames"
  kept=$((kept + 1))
done < <(find "$facts_dir" -maxdepth 1 -type f -name '*.yaml' -print0)
(( kept > 0 )) || { echo "no node checked in within $days days: nothing exported" >&2; exit 1; }

# Labels in random order, so a label says nothing about a name.
shuf "$work/certnames" | awk '{ printf "%s\tm%03d\n", $0, NR }' > "$work/labels.tsv"
rm -f "$work/certnames"

# Hiera: hiera.yaml and its data files only, scrubbed in the copy.
cp -p "$env_dir/hiera.yaml" "$work/hiera/hiera.yaml"
hiera_files=0 not_data=0 eyaml_files=0 scrub_counts="scrubbed 0 kept 0 left-out 0"
if [[ -d "$env_dir/$datadir" ]]; then
  mkdir -p "$work/hiera/$datadir"
  while IFS= read -r -d '' f; do
    rel="${f#"$env_dir/$datadir/"}"
    mkdir -p "$work/hiera/$datadir/$(dirname "$rel")"
    cp -p "$f" "$work/hiera/$datadir/$rel"
  done < <(data_files "$env_dir/$datadir")
  not_data="$(find "$env_dir/$datadir" -type f ! \( -name '*.yaml' -o -name '*.yml' -o -name '*.eyaml' -o -name '*.json' \) | wc -l)"
  eyaml_files="$(grep -rl 'ENC\[' "$work/hiera/$datadir" 2>/dev/null | wc -l || true)"
  scrub_counts="$(data_files "$work/hiera/$datadir" | xargs -0 -r "$ruby" "$scrubber" scrub "$secret_re" \
    | awk '{ s += $2; k += $4; l += $6 } END { printf "scrubbed %d kept %d left-out %d\n", s, k, l }')"
  hiera_files="$(find "$work/hiera/$datadir" -type f | wc -l)"
fi
read -r _ scrubbed _ kept_keys _ unparsed <<<"$scrub_counts"

# Modules: names, versions and paths, as puppet prints them.
"$puppet" module list --environment "$(basename "$env_dir")" --color=false > "$work/modules.txt" 2>/dev/null || true
modules="$(grep -c -E '^[├└]' "$work/modules.txt" || true)"

{
  echo "facts: ${kept} node(s) checked in within ${days} days (${older} older left out); ${dropped_total} key/serial fact(s) removed"
  echo "labels: ${kept} (labels.tsv travels in the bundle for the run; the copy beside the bundle is yours)"
  echo "hiera: hiera.yaml and ${hiera_files} data file(s); ${eyaml_files} with encrypted values (left as they are; keys not copied)"
  echo "hiera scrubbing: ${scrubbed} value(s) scrubbed, ${kept_keys} key(s) kept; left out: ${unparsed} unparseable, ${not_data} not data"
  echo "modules: ${modules} listed"
} | tee "$work/summary.txt"

bundle="$out/infra_populi-compile-bundle.tar.gz"
tar -C "$work" -czf "$bundle" facts labels.tsv hiera modules.txt summary.txt
cp -p "$work/labels.tsv" "$out/labels.tsv"
chown "$owner" "$bundle" "$out/labels.tsv" 2>/dev/null || true
chmod 0600 "$bundle" "$out/labels.tsv"
echo "bundle written (mode 0600); your copy of the label map (labels.tsv) is beside it"
