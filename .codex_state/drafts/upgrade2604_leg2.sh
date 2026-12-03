#!/bin/bash
# Leg 2 on a 24.04 lab clone whose updates are installed and which has rebooted: the release upgrade to 26.04, detached,
# measuring NIC1's received bytes and the wall time; results in /root/p8-upgrade/ (rx0, rx1, t0, t1, rc, upgrade.log).
set -euo pipefail
d=/root/p8-upgrade
mkdir -p "$d"
systemd-run --unit=p8-release-upgrade --collect --property=Type=exec /bin/bash -c "
  cat /sys/class/net/enp0s3/statistics/rx_bytes > $d/rx0; date +%s > $d/t0
  DEBIAN_FRONTEND=noninteractive do-release-upgrade -f DistUpgradeViewNonInteractive > $d/upgrade.log 2>&1; echo \$? > $d/rc
  date +%s > $d/t1; cat /sys/class/net/enp0s3/statistics/rx_bytes > $d/rx1"
sleep 2
systemctl is-active p8-release-upgrade
