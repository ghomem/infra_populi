#!/bin/bash
# After a desktop clone's release upgrade to 26.04 (run as root): OpenVox's 26.04 repository and agent 8.34.0 held, the
# puppet service and apt's daily jobs off as on the 24.04 baselines; prints the state. Usage: finish_desktop2604.sh <certname>
set -euo pipefail
certname="$1"
[[ "$(hostname -s)" == "$certname" ]] || { echo "this is $(hostname -s), not $certname" >&2; exit 2; }
echo "before: $( { systemctl is-enabled puppet apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service 2>&1 || true; } | tr '\n' ' ')"
systemctl disable --now apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service >/dev/null 2>&1 || true
w=0
while fuser /var/lib/apt/lists/lock /var/lib/dpkg/lock-frontend /var/lib/dpkg/lock >/dev/null 2>&1; do
  (( w < 600 )) || { echo "apt still busy after 600 s" >&2; exit 1; }
  sleep 3; w=$((w + 3))
done
python3 -c "import urllib.request as u; u.urlretrieve('https://apt.voxpupuli.org/openvox8-release-ubuntu26.04.deb', '/tmp/openvox8-release.deb')"
DEBIAN_FRONTEND=noninteractive dpkg -i --force-confnew /tmp/openvox8-release.deb >/dev/null
rm -f /tmp/openvox8-release.deb /etc/apt/sources.list.d/openvox8-release.list.distUpgrade /etc/apt/sources.list.d/openvox8-release.list.migrate
apt-mark unhold openvox-agent >/dev/null 2>&1 || true
apt-get update -q >/dev/null
DEBIAN_FRONTEND=noninteractive apt-get install -y -q --allow-downgrades openvox-agent=8.34.0-1+ubuntu26.04 >/dev/null
apt-mark hold openvox-agent >/dev/null
systemctl disable --now puppet >/dev/null 2>&1 || true
grep -E 'certname|server' /etc/puppetlabs/puppet/puppet.conf | tr '\n' ' '; echo
echo "after: $( { systemctl is-enabled puppet apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service 2>&1 || true; } | tr '\n' ' ')"
echo "agent $(dpkg-query -W -f='${Version}' openvox-agent); held: $(apt-mark showhold | tr '\n' ' ')"
cat /etc/apt/sources.list.d/openvox8-release.list 2>/dev/null || grep -h URIs /etc/apt/sources.list.d/openvox* 2>/dev/null
