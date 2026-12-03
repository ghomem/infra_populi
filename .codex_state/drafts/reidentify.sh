#!/bin/bash
# Re-identify a clone of a lab node (run as root over the verified session at the source's address):
# reidentify.sh <old name> <new name> <old host-only ip> <new host-only ip>
set -euo pipefail
old="$1" new="$2" oldip="$3" newip="$4"
[[ "$(hostname)" == "$old" ]] || { echo "this is $(hostname), not $old" >&2; exit 2; }
rm -f /etc/ssh/ssh_host_*
ssh-keygen -A >/dev/null
echo "NEW HOST KEYS:"; for k in /etc/ssh/ssh_host_*_key.pub; do cat "$k"; done
hostnamectl set-hostname "$new"
sed -i "s/^127\.0\.1\.1[[:space:]].*/127.0.1.1 ${new}/" /etc/hosts
rm -f /etc/machine-id /var/lib/dbus/machine-id
systemd-machine-id-setup >/dev/null
ln -sf /etc/machine-id /var/lib/dbus/machine-id
sed -i "s/^certname = ${old}\$/certname = ${new}/" /etc/puppetlabs/puppet/puppet.conf
rm -rf /etc/puppetlabs/puppet/ssl
grep -rl "${oldip}/24" /etc/netplan/ | xargs -r sed -i "s#${oldip}/24#${newip}/24#"
echo "hostname $(hostname); machine-id $(cut -c1-8 /etc/machine-id); $(grep -c "certname = ${new}" /etc/puppetlabs/puppet/puppet.conf) certname lines; netplan: $(grep -rh "192.168.56" /etc/netplan/ | tr -d ' ')"
