#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# HQ 2026-12-09 (2) ruling 3: for Salatiel to run on the PRODUCTION master (never run by the advisor there). Read-only:
# it reads the Puppet server's facts cache (one YAML file per node, rewritten at each agent check-in) and prints counts
# of nodes by OS and release, split by how long ago each node last checked in. No hostname, certname or file name is
# ever printed; nothing is written.
#
#   sudo bash prod_os_counts.sh [<facts dir>]
#
# Without an argument it takes the first of these that holds *.yaml files: the puppetserver cache
# (/opt/puppetlabs/server/data/puppetserver/yaml/facts), the agent-side vardir (/opt/puppetlabs/puppet/cache/yaml/facts)
# and the pre-AIO path (/var/lib/puppet/yaml/facts). The OS is the legacy facts operatingsystem and
# operatingsystemrelease (Facter 3, Puppet 5), else the structured os.name and os.release.full.
# Buckets by the file's age: checked in within 7 days, 8-30 days, over 30 days (nodes not seen recently).
# P8_NOW (epoch seconds) is for tests only.
# ---------------------------------------------------------------------------
set -euo pipefail

dir="${1:-}"
if [[ -z "$dir" ]]; then
  for d in /opt/puppetlabs/server/data/puppetserver/yaml/facts /opt/puppetlabs/puppet/cache/yaml/facts \
           /var/lib/puppet/yaml/facts; do
    if compgen -G "$d/*.yaml" >/dev/null; then dir="$d"; break; fi
  done
fi
[[ -n "$dir" && -d "$dir" ]] || { echo "no facts cache found (give its directory as the argument)" >&2; exit 1; }
now="${P8_NOW:-$(date +%s)}"

total=0
declare -A count=()
while IFS= read -r -d '' f; do
  total=$((total + 1))
  age_days=$(( (now - $(stat -c %Y "$f")) / 86400 ))
  if (( age_days <= 7 )); then bucket="checked in within 7 days"
  elif (( age_days <= 30 )); then bucket="last check-in 8-30 days ago"
  else bucket="last check-in over 30 days ago"; fi
  # the first match of each, unquoted; the values are an OS name and a release, never a node's name
  os=$(sed -n -E 's/^ +operatingsystem: *"?([^"]*)"? *$/\1/p' "$f" | head -1)
  rel=$(sed -n -E 's/^ +operatingsystemrelease: *"?([^"]*)"? *$/\1/p' "$f" | head -1)
  if [[ -z "$os" ]]; then
    os=$(awk '/^ +os:$/{o=1;next} o&&/^ +name:/{gsub(/[" ]/,"",$2);print $2;exit}' "$f")
    rel=$(awk '/^ +release:$/{r=1;next} r&&/^ +full:/{gsub(/[" ]/,"",$2);print $2;exit}' "$f")
  fi
  key="${os:-unknown OS}|${rel:-unknown release}|${bucket}"
  count["$key"]=$(( ${count["$key"]:-0} + 1 ))
done < <(find "$dir" -maxdepth 1 -type f -name '*.yaml' -print0)

echo "facts cache: ${dir} (${total} node files; buckets by the file's last write, the node's last check-in)"
printf '%6s  %-12s  %-12s  %s\n' nodes os release "last check-in"
for key in "${!count[@]}"; do
  IFS='|' read -r os rel bucket <<<"$key"
  printf '%6d  %-12s  %-12s  %s\n' "${count[$key]}" "$os" "$rel" "$bucket"
done | sort -k2,2 -k3,3V -k4
