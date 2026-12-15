#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# HQ 2026-12-15 (3), the compile run: for Salatiel to READ and then run on the PRODUCTION master (never run by the
# advisor there). Read-only on the master: it reads the Puppet server's facts cache, the production environment's Hiera
# data and the module list, and writes one bundle in the directory given. It prints counts only: no hostname, certname,
# file name or value is ever printed.
#
#   sudo bash prod_compile_export.sh <output dir> [--days N] [--facts-dir DIR] [--env-dir DIR]
#
# The bundle, <output dir>/infra_populi-compile-bundle.tar.gz (mode 0600, owned by the caller's sudo user), holds:
#   facts/<certname>.yaml   the facts of every node that checked in within N days (default 30), with these facts removed
#                           (each a top-level fact and its whole value): ssh*, sshfp_*, serialnumber, uuid, dmi, trusted,
#                           macaddress*, boardserialnumber, productname's serial siblings (boardassettag, chassisassettag)
#   labels.tsv              certname<TAB>label (m001, m002, ... in random order). The compile run prints labels only.
#                           Keep a copy: the map stays with you.
#   hiera/hiera.yaml, hiera/data/...  the production environment's hiera.yaml and its data directory, as they are. Only
#                           the keys are converted for the rename, on the lab master, by the install step (it prints
#                           counts and file names, never a line). Encryption keys (hiera-eyaml) are not copied.
#   modules.txt             `puppet module list` for the production environment (module names, versions, paths).
#   summary.txt             the counts this script printed.
# Without --facts-dir it takes the first of these that holds *.yaml files: the puppetserver cache
# (/opt/puppetlabs/server/data/puppetserver/yaml/facts), the agent-side vardir (/opt/puppetlabs/puppet/cache/yaml/facts)
# and the pre-AIO path (/var/lib/puppet/yaml/facts). --env-dir defaults to
# /etc/puppetlabs/code/environments/production. P8_NOW (epoch seconds) and P8_PUPPET (the puppet binary) are for tests.
# ---------------------------------------------------------------------------
set -euo pipefail
umask 077

out="" days=30 facts_dir="" env_dir="/etc/puppetlabs/code/environments/production"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --days) days="$2"; shift 2 ;;
    --facts-dir) facts_dir="$2"; shift 2 ;;
    --env-dir) env_dir="$2"; shift 2 ;;
    -h|--help) sed -n '2,27p' "$0"; exit 0 ;;
    *) [[ -z "$out" ]] || { echo "one output directory only" >&2; exit 2; }; out="$1"; shift ;;
  esac
done
[[ -n "$out" ]] || { echo "usage: sudo bash prod_compile_export.sh <output dir> [--days N] [--facts-dir DIR] [--env-dir DIR]" >&2; exit 2; }
[[ "$days" =~ ^[0-9]+$ ]] || { echo "--days takes a whole number" >&2; exit 2; }
if [[ -z "$facts_dir" ]]; then
  for d in /opt/puppetlabs/server/data/puppetserver/yaml/facts /opt/puppetlabs/puppet/cache/yaml/facts \
           /var/lib/puppet/yaml/facts; do
    if compgen -G "$d/*.yaml" >/dev/null; then facts_dir="$d"; break; fi
  done
fi
[[ -n "$facts_dir" && -d "$facts_dir" ]] || { echo "no facts cache found (give it with --facts-dir)" >&2; exit 1; }
[[ -f "$env_dir/hiera.yaml" ]] || { echo "no hiera.yaml in $env_dir (give the environment with --env-dir)" >&2; exit 1; }
puppet="${P8_PUPPET:-/opt/puppetlabs/bin/puppet}"
now="${P8_NOW:-$(date +%s)}"

mkdir -p "$out"
work="$(mktemp -d "$out/.bundle.XXXXXX")"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/facts" "$work/hiera"

# Facts: a top-level fact sits at the indentation of the first key under `values:`; a dropped fact goes with every
# deeper-indented line after it (its nested value).
strip_facts() {
  awk '
    BEGIN { drop_re = "^(ssh[a-z0-9_]*|sshfp_[a-z0-9_]*|serialnumber|uuid|dmi|trusted|macaddress[a-z0-9_]*|boardserialnumber|boardassettag|chassisassettag)$" }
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

# Hiera: hiera.yaml and its data directory (datadir of the file's defaults, else data/).
cp -p "$env_dir/hiera.yaml" "$work/hiera/hiera.yaml"
datadir="$(sed -n -E 's/^ +datadir: *"?([^"#]*[^"# ])"? *$/\1/p' "$env_dir/hiera.yaml" | head -1)"
datadir="${datadir:-data}"
hiera_files=0 eyaml_files=0
if [[ -d "$env_dir/$datadir" ]]; then
  mkdir -p "$work/hiera/$datadir"
  cp -a "$env_dir/$datadir/." "$work/hiera/$datadir/"
  hiera_files="$(find "$work/hiera/$datadir" -type f | wc -l)"
  eyaml_files="$(grep -rl 'ENC\[' "$work/hiera/$datadir" 2>/dev/null | wc -l || true)"
fi

# Modules: names, versions and paths, as puppet prints them.
"$puppet" module list --environment "$(basename "$env_dir")" --color=false > "$work/modules.txt" 2>/dev/null || true
modules="$(grep -c -E '^[├└]' "$work/modules.txt" || true)"

{
  echo "facts: ${kept} node(s) checked in within ${days} days (${older} older left out); ${dropped_total} key/serial fact(s) removed"
  echo "labels: ${kept} (keep labels.tsv: the map stays with you)"
  echo "hiera: hiera.yaml and ${hiera_files} data file(s); ${eyaml_files} with encrypted values (keys not copied)"
  echo "modules: ${modules} listed"
} | tee "$work/summary.txt"

bundle="$out/infra_populi-compile-bundle.tar.gz"
tar -C "$work" -czf "$bundle" facts labels.tsv hiera modules.txt summary.txt
cp -p "$work/labels.tsv" "$out/labels.tsv"
owner="${SUDO_USER:-$(id -un)}"
chown "$owner" "$bundle" "$out/labels.tsv" 2>/dev/null || true
chmod 0600 "$bundle" "$out/labels.tsv"
echo "bundle written (mode 0600); your copy of the label map is beside it"
