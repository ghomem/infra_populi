#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# TRACKED TOOLING. Idempotent builder of lab-master fixture state on puppet8master
# (ruling 6 and the 2026-10-26 ruling-4 amendment). Every section checks before it
# changes anything and reports CHANGED or OK, so a second run reports OK only.
#
# Sections:
#   lint   puppet-lint at a pinned version in the agent ruby (/opt/puppetlabs/puppet),
#          used by pregate over ssh. Never in puppetserver's JRuby, never on the laptop
#          (a production Puppet 5 node).
#   extra_files  fileserver mount [extra_files] -> /etc/puppetlabs/code/p8test_extra_files (puppet:///extra_files/...
#          used by ssl_*, mysql_server, openvpn_server); restarts puppetserver only when the mount changed.
#   pki    throwaway p8test PKI inside that mount: a self-signed "p8test throwaway CA" and one server cert
#          (CN p8test.invalid; SANs *.p8test.invalid, star.example.com, and since v2 (HQ 2026-11-10) the harness
#          fixture domain p8test.example.com + *.p8test.example.com, so TLS names verify) laid out under every name the
#          manifests source (ssl/<prefix>.*, ssl/db/*, openvpn/keys/*) for prefixes p8test and
#          star.example.com (the lab Hiera's example hashman::sslprefix). The CA key is discarded.
#   hiera  lab fixture keys the manifests look up and the lab Hiera lacks, in data/p8test_fixtures.yaml, as
#          a hierarchy level AFTER Common (it can never override an existing key).
#   clock  (HQ 2026-11-17 batch-8 ruling 4) systemd-timesyncd polls every 32-64 s instead of backing off to 34 min.
#          The master has no VirtualBox guest time service, and a laptop suspend pauses the VM with its clock: after
#          the resume, the next poll was up to 34 min of guest time away, and the master ran 2 h 26 min behind until
#          a manual timesyncd restart. With a 64 s ceiling it steps itself within about a minute of a resume.
# Every value is obviously fake (p8test, .invalid, example.com) or a stock OpenVox path (the default ssldir);
# nothing is production-derived.
#
# Never restores, powers off or resets the master; never touches passwd_common.
# After a section reports CHANGED for the first time, HQ takes a new master snapshot.
# ---------------------------------------------------------------------------

set -euo pipefail

readonly MASTER_HOST="puppet8master"
readonly PUPPET_LINT_VERSION="4.3.0"
readonly AGENT_GEM="/opt/puppetlabs/puppet/bin/gem"

readonly EXTRA_DIR="/etc/puppetlabs/code/p8test_extra_files"
readonly ENV_DIR="/etc/puppetlabs/code/environments/production"
# the module's name (metadata.json): the Hiera keys of its automatic parameter lookup follow it
MODULE="$(python3 "$(dirname "$(readlink -f "$0")")/module_name.py")"
readonly MODULE

usage() { echo "Usage: $0 [lint|extra_files|pki|hiera|clock|all]" >&2; exit 2; }

section_lint() {
  ssh -T "$MASTER_HOST" "sudo -n bash -s -- '$AGENT_GEM' '$PUPPET_LINT_VERSION'" <<'REMOTE'
set -euo pipefail
gem="$1" version="$2"
installed="$("$gem" list --exact puppet-lint --local 2>/dev/null | sed -n 's/^puppet-lint (\(.*\))$/\1/p')"
if [[ ",${installed// /}," == *",${version},"* ]]; then
  echo "OK lint: puppet-lint ${version} already installed (installed: ${installed})"
else
  "$gem" install puppet-lint --version "$version" --no-document >/dev/null
  echo "CHANGED lint: installed puppet-lint ${version} (previously: ${installed:-none})"
fi
"$(dirname "$gem")/puppet-lint" --version
REMOTE
}

section_extra_files() {
  ssh -T "$MASTER_HOST" "sudo -n bash -s -- '$EXTRA_DIR'" <<'REMOTE'
set -euo pipefail
dir="$1" conf=/etc/puppetlabs/puppet/fileserver.conf changed=0
if [[ ! -d "$dir" ]]; then
  install -d -o root -g puppet -m 0750 "$dir"; changed=1
fi
stanza="[extra_files]
  path ${dir}"
if ! grep -qx '\[extra_files\]' "$conf" 2>/dev/null; then
  [[ -f "$conf" ]] && cp -p "$conf" "${conf}.bak.$(date +%Y%m%dT%H%M%S)"
  printf '# Managed by infra_populi master_fixtures.sh (section extra_files): lab fixture mount\n%s\n' "$stanza" >>"$conf"
  changed=1
elif ! grep -A1 -x '\[extra_files\]' "$conf" | grep -qx "  path ${dir}"; then
  echo "ERROR extra_files: ${conf} has an [extra_files] mount with another path; not touching it" >&2; exit 1
fi
if [[ $changed -eq 1 ]]; then
  systemctl restart puppetserver
  for _ in $(seq 1 90); do
    [[ "$(curl -sk https://localhost:8140/status/v1/simple 2>/dev/null)" == running ]] && break; sleep 2
  done
  echo "CHANGED extra_files: mount [extra_files] -> ${dir}; puppetserver $(curl -sk https://localhost:8140/status/v1/simple)"
else
  echo "OK extra_files: mount [extra_files] -> ${dir} present"
fi
REMOTE
}

section_pki() {
  ssh -T "$MASTER_HOST" "sudo -n bash -s -- '$EXTRA_DIR'" <<'REMOTE'
set -euo pipefail
dir="$1" marker="$1/.p8test_pki_v2"
[[ -d "$dir" ]] || { echo "ERROR pki: ${dir} missing — run the extra_files section first" >&2; exit 1; }
if [[ -f "$marker" ]]; then
  echo "OK pki: throwaway p8test PKI present ($(cat "$marker"))"; exit 0
fi
# an older layout (v1: no fixture-domain SAN) is replaced as a whole: new CA, new server cert, same file names
previous="$(cat "$dir"/.p8test_pki_v* 2>/dev/null || true)"
w="$(mktemp -d /tmp/p8test_pki.XXXXXX)"; trap 'rm -rf "$w"' EXIT
cd "$w"
subj_o="/O=p8test lab fixture (THROWAWAY, not a real CA)"
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.crt -days 3650 -subj "${subj_o}/CN=p8test throwaway CA" 2>/dev/null
openssl req -newkey rsa:2048 -nodes -keyout server.key -out server.csr -subj "${subj_o}/CN=p8test.invalid" 2>/dev/null
printf 'subjectAltName=DNS:p8test.invalid,DNS:*.p8test.invalid,DNS:star.example.com,DNS:p8test.example.com,DNS:*.p8test.example.com\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n' >ext.cnf
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out server.crt -days 3650 -extfile ext.cnf 2>/dev/null
openssl dhparam -out dh2048.pem 2048 2>/dev/null
put() { install -D -o root -g puppet -m "$3" "$1" "${dir}/$2"; }
for p in p8test star.example.com; do
  put server.crt "ssl/${p}.crt" 0644; put server.crt "ssl/${p}.pem" 0644
  put server.key "ssl/${p}.key" 0640; put server.key "ssl/${p}-key.pem" 0640
  put ca.crt "ssl/${p}.intermediate.crt" 0644; put ca.crt "ssl/${p}-chain.pem" 0644
done
put ca.crt ssl/db/ca.pem 0644; put server.crt ssl/db/server-cert.pem 0644; put server.key ssl/db/server-key.pem 0640
put ca.crt openvpn/keys/ca.crt 0644; put dh2048.pem openvpn/keys/dh2048.pem 0644
put server.crt openvpn/keys/server.crt 0644; put server.key openvpn/keys/server.key 0640
find "$dir" -type d -exec chown root:puppet {} + -exec chmod 0750 {} +
openssl verify -CAfile ca.crt server.crt >/dev/null
fp="$(openssl x509 -noout -fingerprint -sha256 -in server.crt | cut -d= -f2)"
echo "created $(date -u +%Y-%m-%dT%H:%M:%SZ); server cert sha256 ${fp}; CA key discarded" >"$marker"
chmod 0644 "$marker"
rm -f "$dir/.p8test_pki_v1"
echo "CHANGED pki: $(find "$dir" -type f ! -name '.*' | wc -l) files; $(openssl x509 -noout -subject -enddate -in server.crt | tr '\n' ' ')${previous:+; replaced: ${previous}}"
openssl x509 -noout -ext subjectAltName -in server.crt | tail -1
REMOTE
}

section_hiera() {
  ssh -T "$MASTER_HOST" "sudo -n bash -s -- '$ENV_DIR' '$MODULE'" <<'REMOTE'
set -euo pipefail
env="$1" data="$1/data/p8test_fixtures.yaml" hiera="$1/hiera.yaml" changed=""
want="$(cat <<'YAML'
# Managed by infra_populi .codex_state/tools/master_fixtures.sh (section hiera). LAB FIXTURE keys only:
# obviously fake values, nothing production-derived; a hierarchy level AFTER Common.
sysmon::basedir: '/var/tmp/p8test-sysmon/'
sysmon::address: 'sysmon.p8test.invalid'
sysmon::backdir: "%{lookup('filesystem::backdir')}/sysmon"
sysmon::backdays: '10'
puppet8node::postfix_smtp_node::relayuser: 'p8test-relay'
puppet8node::postfix_smtp_node::relaypass: 'p8test-not-a-secret'
# postfix_smtp_node looks its relay account up under the node's host name; the rhel9 pass runs it on p8lab-rhel9.
p8lab-rhel9::postfix_smtp_node::relayuser: 'p8test-relay'
p8lab-rhel9::postfix_smtp_node::relaypass: 'p8test-not-a-secret'
# Non-default per-node values for p8lab-rhel9, so postfix_smtp_node's rhel variant tests the per-node keys (review
# 20261125T074313Z); no other class reads them.
p8lab-rhel9::postfix_smtp_node::root_email_alias: 'p8test-admin@p8test.invalid'
p8lab-rhel9::postfix_smtp_node::mynetworks: '127.0.0.0/8 192.0.2.0/24'
p8lab-rhel9::postfix_smtp_node::mydestination: 'p8test-dest.invalid, localhost'
p8lab-rhel9::postfix_smtp_node::message_size_limit: '20480000'
# The master-role node p8lab-puppetserver has a local MTA for hashman's mail (HQ 2026-11-18 ruling C2).
p8lab-puppetserver::postfix_smtp_node::relayuser: 'p8test-relay'
p8lab-puppetserver::postfix_smtp_node::relaypass: 'p8test-not-a-secret'
# The 26.04 kinds (HQ 2026-12-03 ruling 8) take the keys of the 24.04 kinds they stand for on the ubuntu2604 platform:
# ubuntu2604 those of puppet8node, puppetserver2604 those of p8lab-puppetserver (the desktops' have none). Without them
# the 26.04 compile failed for hashman_base, hashman_web, postfix_smtp_node, ssl_postfix and user_lock.
p8lab-ubuntu2604::postfix_smtp_node::relayuser: 'p8test-relay'
p8lab-ubuntu2604::postfix_smtp_node::relaypass: 'p8test-not-a-secret'
p8lab-ubuntu2604::ssh::othergroups: 'p8testgroup'
p8lab-puppetserver2604::postfix_smtp_node::relayuser: 'p8test-relay'
p8lab-puppetserver2604::postfix_smtp_node::relaypass: 'p8test-not-a-secret'
# (2026-11-24, HQ ruling 2 of the resume: rsyslog_base's ssldir_override binding removed; local change #23 makes the
# default the AIO agent's own ssldir, so every lab run now takes the default.)
# network_vpn declares openvpn_server without local/local_interface, so they come from here in the lab: the stand-in
# DHCP primary interface of node fixture p8test_dhcp_primary (production: the primary interface and its address).
# (The batch-7 db:: keys were removed 2026-11-17: common.yaml, first in the hierarchy, defines them; never effective.)
__MODULE__::openvpn_server::local_interface: 'p8test0'
__MODULE__::openvpn_server::local: '203.0.113.50'
# ssh_secure appends <certname>::ssh::othergroups to AllowGroups (issue 20); the lab node gets one fixture group so the
# concatenation is exercised (HQ batch-12 backfill, review 20261119T020808Z).
puppet8node::ssh::othergroups: 'p8testgroup'
# docker_container's registry variant (HQ 2026-11-27 item 2) logs in to a private registry the peer (ubuntu2,
# p8lab-node2) serves over plain HTTP on 5000; the daemon accepts it only as an insecure registry. Only
# docker_container declares the docker class in the lab.
docker::extra_parameters: ['--insecure-registry=192.168.56.24:5000']
# letsencrypt_certificate's staging test (HQ 2026-11-27 item 10): the letsencrypt module takes its ACME directory from
# this hash, so every lab run that declares the letsencrypt class (letsencrypt_base) asks Let's Encrypt's staging CA,
# never the production one. The environment's own data has no letsencrypt:: key.
letsencrypt::config: {server: 'https://acme-staging-v02.api.letsencrypt.org/directory'}
YAML
)"
want="${want//__MODULE__/$2}"  # the module's name (automatic parameter lookup keys follow it)
if [[ "$(cat "$data" 2>/dev/null)" != "$want" ]]; then
  printf '%s\n' "$want" | install -o root -g puppet -m 0640 /dev/stdin "$data"; changed="data"
fi
if ! grep -q 'p8test_fixtures.yaml' "$hiera"; then
  cp -p "$hiera" "${hiera}.bak.$(date +%Y%m%dT%H%M%S)"
  /opt/puppetlabs/puppet/bin/ruby -ryaml -e '
    h = YAML.load_file(ARGV[0])
    h["hierarchy"] << { "name" => "P8 lab fixtures (master_fixtures.sh; after Common)", "path" => "p8test_fixtures.yaml" }
    File.write(ARGV[0], h.to_yaml)' "$hiera"
  changed="${changed:+$changed+}hierarchy"
fi
/opt/puppetlabs/puppet/bin/ruby -ryaml -e 'YAML.load_file(ARGV[0]); YAML.load_file(ARGV[1])' "$hiera" "$data"
if [[ -n "$changed" ]]; then echo "CHANGED hiera: ${changed} ($(grep -c '::' "$data") keys)"; else echo "OK hiera: fixture keys and hierarchy level present"; fi
REMOTE
}

section_clock() {
  ssh -T "$MASTER_HOST" "sudo -n bash -s" <<'REMOTE'
set -euo pipefail
conf=/etc/systemd/timesyncd.conf.d/p8-lab.conf
want="# Managed by infra_populi .codex_state/tools/master_fixtures.sh (section clock): poll often enough that a VM paused
# by a laptop suspend steps its clock within about a minute of the resume (HQ 2026-11-17 batch-8 ruling 4).
[Time]
PollIntervalMinSec=32
PollIntervalMaxSec=64"
if [[ "$(cat "$conf" 2>/dev/null)" != "$want" ]]; then
  install -d -m 0755 "$(dirname "$conf")"
  printf '%s\n' "$want" | install -m 0644 /dev/stdin "$conf"
  systemctl restart systemd-timesyncd
  echo "CHANGED clock: ${conf} written, systemd-timesyncd restarted"
else
  echo "OK clock: ${conf} present"
fi
timedatectl show-timesync -p PollIntervalMaxUSec -p ServerName
timedatectl show -p NTPSynchronized
REMOTE
}

case "${1:-all}" in
  lint) section_lint ;;
  extra_files) section_extra_files ;;
  pki) section_pki ;;
  hiera) section_hiera ;;
  clock) section_clock ;;
  all) section_lint; section_extra_files; section_pki; section_hiera; section_clock ;;
  *) usage ;;
esac
