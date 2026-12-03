#!/bin/bash
# Run on a 24.04 lab clone as root: launch the release upgrade to 26.04 detached (systemd-run), measuring NIC1's received
# bytes and the wall time around it, after the 24.04 updates do-release-upgrade requires (apt-get full-upgrade, measured
# apart); results in /root/p8-upgrade/ (rx0, rx-mid, rx1, t0, t-mid, t1, rc-full, rc, full-upgrade.log, upgrade.log).
set -euo pipefail
d=/root/p8-upgrade
mkdir -p "$d"
systemd-run --unit=p8-release-upgrade --collect --property=Type=exec /bin/bash -c "
  cat /sys/class/net/enp0s3/statistics/rx_bytes > $d/rx0; date +%s > $d/t0
  export DEBIAN_FRONTEND=noninteractive
  { apt-get update -q && apt-get -y -q -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold full-upgrade; } > $d/full-upgrade.log 2>&1; echo \$? > $d/rc-full
  cat /sys/class/net/enp0s3/statistics/rx_bytes > $d/rx-mid; date +%s > $d/t-mid
  do-release-upgrade -f DistUpgradeViewNonInteractive > $d/upgrade.log 2>&1; echo \$? > $d/rc
  date +%s > $d/t1; cat /sys/class/net/enp0s3/statistics/rx_bytes > $d/rx1"
sleep 2
systemctl is-active p8-release-upgrade
