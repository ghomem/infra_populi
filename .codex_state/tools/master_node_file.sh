#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Node files on the lab master (HQ 2026-12-03 ruling 2): written only through this tool, which validates before it
# installs.
#
#   master_node_file.sh install <certname> <local file>    install manifests/nodes/<certname>.pp on the master
#
# Found 2026-12-03: p8lab-gnome2604.pp, written by hand through a quoted heredoc, carried a literal `\x27`, and the
# master's production environment did not parse for about one minute. Before anything reaches the master the file must:
#   - hold exactly one node statement, naming <certname>, and the CODEX MANAGED markers the harness writes between;
#   - name no node that another file of the directory already defines.
# On the master (through lab_exec.sh, so under the lab lock) it is written to a temporary file, `puppet parser
# validate`d there, and only then installed in one rename, keeping an existing file's owner and mode (a new one takes
# those of the directory's other node files). The harness's own CODEX-block rewrite (test_class.sh) validates the same
# way before its rename. A PreToolUse hook (hooks/lab_ssh_guard.py) refuses a hand command that writes into the nodes
# directory. Exit: 0 installed; 1 refused (nothing changed); 2 usage.
# ---------------------------------------------------------------------------
set -euo pipefail

TOOLS="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
NODES_DIR="/etc/puppetlabs/code/environments/production/manifests/nodes"

usage() { sed -n '5,6p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2; }
refuse() { echo "NODE FILE REFUSED: $*" >&2; exit 1; }

[[ $# -eq 3 && "$1" == install ]] || usage
cert="$2" file="$3"
[[ "$cert" =~ ^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$ ]] || refuse "'${cert}' is not a certname"
[[ -f "$file" && -r "$file" ]] || refuse "no readable file '${file}'"

# one node statement, naming the certname (quoted or bare)
mapfile -t names < <(sed -nE "s/^[[:space:]]*node[[:space:]]+['\"]?([^'\"[:space:]{]+)['\"]?[[:space:]]*\{.*/\1/p" "$file")
[[ ${#names[@]} -eq 1 ]] || refuse "${file} holds ${#names[@]} node statements; a node file holds exactly one"
[[ "${names[0]}" == "$cert" ]] || refuse "${file}'s node statement names '${names[0]}', not '${cert}'"
if ! grep -q '^[[:space:]]*# BEGIN CODEX MANAGED' "$file" || ! grep -q '^[[:space:]]*# END CODEX MANAGED' "$file"; then
  refuse "${file} lacks the CODEX MANAGED markers the harness writes between"
fi
LC_ALL=C grep -q $'\r' "$file" && refuse "${file} has carriage returns"

payload="$(base64 -w0 "$file")"
"${TOOLS}/lab_exec.sh" puppet8master 'sudo -n bash -s' <<REMOTE
set -euo pipefail
dir='${NODES_DIR}'
dest="\${dir}/${cert}.pp"
other="\$(grep -lE "^[[:space:]]*node[[:space:]]+['\"]?${cert//./\\.}['\"]?[[:space:]]*\{" "\${dir}"/*.pp 2>/dev/null | grep -vxF "\$dest" || true)"
[[ -z "\$other" ]] || { echo "NODE FILE REFUSED: ${cert} is already defined in \${other}" >&2; exit 1; }
tmp="\$(mktemp /tmp/p8-node-file.XXXXXX.pp)"
trap 'rm -f "\$tmp"' EXIT
printf '%s' '${payload}' | base64 -d >"\$tmp"
if ! /opt/puppetlabs/bin/puppet parser validate "\$tmp" >&2; then
  echo "NODE FILE REFUSED: puppet parser validate failed (above); \${dest} unchanged" >&2
  exit 1
fi
if [[ -e "\$dest" ]]; then ref="\$dest"; else ref="\$(ls -1 "\${dir}"/*.pp 2>/dev/null | head -n1)"; ref="\${ref:-\$dir}"; fi
owner="\$(stat -c %U "\$ref")" group="\$(stat -c %G "\$ref")" mode="\$(stat -c %a "\$ref")"
[[ "\$ref" != "\$dir" ]] || mode=644
install -o "\$owner" -g "\$group" -m "\$mode" "\$tmp" "\${dest}.p8new"
mv -f "\${dest}.p8new" "\$dest"
echo "NODE FILE INSTALLED: \${dest} (\$owner:\$group \$mode; validated before install)"
REMOTE
