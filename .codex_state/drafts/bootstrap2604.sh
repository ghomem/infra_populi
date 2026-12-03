#!/bin/bash
# Bring-up of a 26.04 lab node built fresh from the cloud image (HQ 2026-12-01 ruling 3), as root on the node, run
# over lab_exec.sh. The 24.04 node's setup, reproduced: the master in /etc/hosts, OpenVox's apt repository, openvox-agent
# 8.34.0 (HQ 2026-12-01 ruling 1), puppet.conf as on puppet8node, the agent service and apt's daily timers disabled.
# Usage: bootstrap2604.sh <certname>
set -euo pipefail
certname="$1"
[[ "$certname" =~ ^p8lab-[a-z0-9-]+$ ]] || { echo "bad certname $certname" >&2; exit 2; }
[[ "$(hostname -s)" == "$certname" ]] || { echo "hostname $(hostname -s) is not $certname" >&2; exit 2; }
cloud-init status --wait >/dev/null || true
cloud-init status --long | sed -n '1,3p'
grep -q '^192\.168\.56\.10 puppet8master' /etc/hosts ||
  printf '192.168.56.10 puppet8master.example.com puppet8master\n' >> /etc/hosts
# apt's daily timers and unattended upgrades off first, as on the nodes; then wait for a first-boot apt run to finish
systemctl disable --now apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service >/dev/null 2>&1
w=0
while fuser /var/lib/apt/lists/lock /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock >/dev/null 2>&1; do
  (( w < 600 )) || { echo "apt still busy after 600 s" >&2; exit 1; }
  sleep 3; w=$((w + 3))
done
echo "apt idle after ${w} s"
t0=$(date +%s)
curl -fsSL -o /tmp/openvox8-release.deb https://apt.voxpupuli.org/openvox8-release-ubuntu26.04.deb
dpkg -i /tmp/openvox8-release.deb >/dev/null
rm -f /tmp/openvox8-release.deb
apt-get update -q >/dev/null
DEBIAN_FRONTEND=noninteractive apt-get install -y -q openvox-agent=8.34.0-1+ubuntu26.04 >/dev/null
apt-mark hold openvox-agent >/dev/null
echo "agent installed in $(( $(date +%s) - t0 )) s: $(dpkg-query -W -f='${Version}' openvox-agent)"
cat > /etc/puppetlabs/puppet/puppet.conf <<CONF
[main]
server = puppet8master.example.com
certname = ${certname}
node_name = cert
[agent]
certname = ${certname}
CONF
systemctl disable --now puppet >/dev/null 2>&1 || true
{ systemctl is-enabled puppet apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service 2>&1 || true; } | tr '\n' ' '; echo
cat /etc/os-release | grep -E '^(PRETTY_NAME|VERSION_CODENAME)='
uname -r
/opt/puppetlabs/bin/facter os.family os.name os.release.major os.distro.codename networking.ip 2>/dev/null
