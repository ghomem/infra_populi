#!/usr/bin/env bash
# The remote script's lines are written for the master's shell to expand, so they are single-quoted on purpose.
# shellcheck disable=SC2016
# ---------------------------------------------------------------------------
# HQ 2026-12-15 (3) item 5: every node example compiles. Compiles each node of node-examples/ (but passwd/, never read)
# against the repository's current module on the lab master, in a throwaway environment `p8examples` beside the
# harness's `production` (never touched), and removes it at the end. Nothing is applied; no node is started.
#
#   .codex_state/tools/examples_compile.sh [--keep] [--execs]
#     --keep   leaves the environment for a look; the next run replaces it
#     --execs  after each OK line, one `  EXEC <title><TAB><command>` line per Exec of the compiled catalog (HQ 2026-12-26
#              (2) item 2: the certbot command letsencrypt_certificate compiles)
#
# The environment: modules/infra_populi = the working tree's manifests, templates, files, lib and metadata.json; the
# third-party modules from production's modulepath (the lab Puppetfile's pins); manifests/ = the examples plus a stand-in
# `class passwd_common {}` and `class passwd_backups_srv {}` (site classes the examples include, which the module does
# not ship); Hiera = the lab's
# production data, then data/p8examples.yaml with p8test values for the keys the examples look up themselves. Facts:
# the master's own (Ubuntu 24.04), with the example node's name as certname, hostname and fqdn's host part.
# Prints one line per example: `OK <file> <node> <n> resources` or `FAIL <file> <node>` and the compiler's error lines.
# Exit 0 when every example compiled, 1 otherwise, 2 on a usage or lab error.
# ---------------------------------------------------------------------------
set -euo pipefail
TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "${TOOLS}/../.." && pwd)"
keep=""
execs=0
for a in "$@"; do
  case "$a" in
    --keep) keep=1 ;;
    --execs) execs=1 ;;
    *) echo "usage: $0 [--keep] [--execs]" >&2; exit 2 ;;
  esac
done

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/env/modules/infra_populi" "$work/env/manifests" "$work/env/data"
( cd "$REPO" && tar -cf - manifests templates files lib metadata.json ) | tar -C "$work/env/modules/infra_populi" -xf -
# the examples, flattened (their names are unique), never the passwd/ layer
while IFS= read -r -d '' f; do
  rel="${f#"$REPO/node-examples/"}"
  cp "$f" "$work/env/manifests/$(tr '/' '_' <<<"$rel")"
done < <(find "$REPO/node-examples" -path "$REPO/node-examples/passwd" -prune -o -type f -name '*.pp' -print0)
# the site classes the examples include from their passwd/ layer, which is never read: empty stand-ins by name
printf 'class passwd_common {}\nclass passwd_backups_srv {}\n' > "$work/env/manifests/zz_p8examples_passwd_standins.pp"
cat > "$work/env/environment.conf" <<'EOF'
modulepath = modules:/etc/puppetlabs/code/environments/production/modules:$basemodulepath
EOF
cat > "$work/env/hiera.yaml" <<'EOF'
---
version: 5
defaults:
  data_hash: yaml_data
hierarchy:
- name: production's Common (the lab's)
  path: /etc/puppetlabs/code/environments/production/data/common.yaml
- name: production's P8 lab fixtures
  path: /etc/puppetlabs/code/environments/production/data/p8test_fixtures.yaml
- name: the examples' own keys (p8test values)
  path: p8examples.yaml
EOF
cat > "$work/env/data/p8examples.yaml" <<'EOF'
---
db::mysql::root_pw: 'p8test-root-password'
db::mysql::example_rw_pass: 'p8test-rw-password'
db::mysql::example_ro_pass: 'p8test-ro-password'
db::mariadb::root_pw: 'p8test-root-password'
EOF
# node names, one per example file
: > "$work/nodes.tsv"
for f in "$work"/env/manifests/*.pp; do
  n="$(sed -n -E "s/^node +['\"]([^'\"]+)['\"].*/\1/p" "$f" | head -1)"
  [[ -n "$n" ]] && printf '%s\t%s\n' "$(basename "$f")" "$n" >> "$work/nodes.tsv"
done

remote="$work/remote.sh"
{
  echo 'set -euo pipefail'
  echo "EXECS=$execs"
  echo 'E=/etc/puppetlabs/code/environments/p8examples; W=$(mktemp -d)'
  echo 'rm -rf "$E"; mkdir -p "$E"'
  echo "base64 -d <<'P8_ENV_B64' | tar -C \"\$E\" -xzf -"
  tar -C "$work/env" -czf - . | base64 -w 76
  echo 'P8_ENV_B64'
  echo 'chown -R puppet:puppet "$E"'
  echo 'mkdir -p "$W/facts"; /opt/puppetlabs/bin/puppet facts show --render-as json > "$W/master.json" 2>/dev/null'
  echo "cat > \"\$W/nodes.tsv\" <<'P8_NODES'"
  cat "$work/nodes.tsv"
  echo 'P8_NODES'
  cat <<'EOF'
fail=0
while IFS=$'\t' read -r file node; do
  /opt/puppetlabs/puppet/bin/ruby -rjson -ryaml -e '
    n = ARGV[0]; v = JSON.parse(File.read(ARGV[1])); v = v["values"] || v
    v["clientcert"] = n; v["hostname"] = n; v["fqdn"] = "#{n}.p8examples.invalid"
    v["networking"]["hostname"] = n; v["networking"]["fqdn"] = "#{n}.p8examples.invalid"
    File.write(ARGV[2], { "name" => n, "values" => v }.to_yaml.sub("---", "--- !ruby/object:Puppet::Node::Facts"))
  ' "$node" "$W/master.json" "$W/facts/$node.yaml"
  if /opt/puppetlabs/bin/puppet catalog compile "$node" --environment p8examples --facts_terminus yaml \
       --yamldir "$W" --render-as json > "$W/out" 2> "$W/err"; then
    n=$(/opt/puppetlabs/puppet/bin/ruby -rjson -e 's = File.read(ARGV[0]); i = s.index("{\"tags\""); puts(i ? JSON.parse(s[i..])["resources"].size : "?")' "$W/out")
    echo "OK $file $node $n resources"
    if [[ "$EXECS" == 1 ]]; then
      /opt/puppetlabs/puppet/bin/ruby -rjson -e 's = File.read(ARGV[0]); i = s.index("{\"tags\""); JSON.parse(s[i..])["resources"].each { |r| puts "  EXEC #{r["title"]}\t#{r.dig("parameters", "command")}" if r["type"] == "Exec" }' "$W/out"
    fi
  else
    fail=1
    echo "FAIL $file $node"
    sed 's/\x1b\[[0-9;]*m//g' "$W/err" | grep -E '^(Error|Warning):' | cut -c1-400 | head -6 | sed 's/^/    /'
  fi
done < "$W/nodes.tsv"
rm -rf "$W"
EOF
  if [[ -z "$keep" ]]; then echo 'rm -rf "$E"'; fi
  echo 'exit $fail'
} > "$remote"
"${TOOLS}/lab_exec.sh" puppet8master 'sudo -n bash -s' < "$remote"
