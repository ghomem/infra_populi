# node_base: authoring notes (the comments of .codex_state/checks/node_base.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::node_base (class; node ubuntu; fixture params: ssh_acl [the laptop's
# host-only address], everything else at its default; lab Hiera: ntp::servers [pt.pool.ntp.org],
# filesystem::restricted_group_ubuntu sudo). node_base composes the base classes; each component's own behaviour is
# checked in its own set (packages_base, sysmon_base, ssh_secure, firewall_secure, firewall_ipv6_drop, filesystem_base,
# filesystem_lib64, filesystem_apt, filesystem_sec, dns_client). These checks cover what node_base itself decides:
# which components it applies on this OS, the parameters it passes them, and the NTP service it adds. Values were read
# on the node after one harness apply (2026-11-18, before writing them).
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1): the RedHat branch and the parameters production sets are checks in
# the variant runs `rhel` and `prod`; custom NTP, nameservers and the extra firewall are an accepted gap.
# 2026-11-23, ntp-keeps-the-time in the sweep: it failed in runs 20261123T132939Z (a source selected, the clock not
# synchronised) and 20261123T142843Z (with a 105 s wait tried as an authoring correction: no source). Measured by hand the
# same day (node_base applied on a reverted node, ntpq every 10 s for 600 s): ntpsec reached its server at once, stepped
# the clock by -0.808363 s, selected the server from 10 s to at least 81 s, and selected nothing from 143 s on; ntpq gave
# offset -13125.3 ms then -14723.6 ms with jitter 6880.704 ms then 6949.192 ms, and the node's wall clock read about
# 5.5 s ahead of the laptop's synchronised clock. The node's own clock was unstable that day, not the class's NTP
# configuration (it passed on 2026-11-18, runs 20261118T193806Z and 20261118T194317Z). The wait was a wrong diagnosis
# and is withdrawn; the check is unchanged from its review.
# Correction round 1 of the swept set (2026-11-25, review 20261125T113935Z, purpose): the prod check read the same
# whether node_base forwards firewall_strict_purge false and the ignore patterns or not; the prod variant now plants two
# unmanaged rules, one matching p8test-keep, and the next agent run keeps that one and purges the other (as
# firewall_secure's keep variant). Every forwarded parameter production does not set is in the accepted-gap row.
# 2026-11-25 (review 20261125T125545Z of ssh_secure): the accepted-gap row no longer says each component's own set
# covers these parameters; ssh_secure's set, for one, leaves the SSH ones in its own accepted gap.
# Correction round 1 (2026-12-02, review 20261202T000840Z, purpose; HQ 2026-12-02 rulings on the canary stop, ruling 2):
# no outcome row covered node_base.pp:125-126, the RedHat restricted group (filesystem::restricted_group_rhel, wheel in
# the lab Hiera). The Ubuntu tools row now cites 123-124 and 127-133 only. A RedHat row and the rhel variant's check
# on-redhat-the-tools-are-restricted-to-the-rhel-group probe the effect, not only the mode: as nobody with no
# supplementary group, curl is refused (rc 126); the same process with wheel added runs it (rc 0); the mismatch gives
# it nobody's own group instead. Read on p8lab-rhel9 (P8LAB_RHEL9_BASELINE_v4, 2026-12-02) before writing: wheel holds
# one account, setpriv is /bin/setpriv, the clean node has curl and ssh root:root 755 and no wget (packages_base
# installs it on RedHat). Recorded as a false PASS of the coverage judgement (HQ 2026-11-19 definition): the set was
# approved as covering the purpose with this branch untested.
# 2026-12-02, an authoring error in round 1 (run 20261202T142114Z-author, rhel: "outside wheel: rc 0" with the tools
# root:wheel 750): setpriv keeps the caller's capabilities until its exec, so the kernel's execute check passed as
# nobody (CAP_DAC_OVERRIDE) and /proc/self/status read no capabilities only afterwards. Measured by hand on the clean
# Ubuntu node with a root:sudo 750 copy of id: setpriv --reuid=nobody ran it (rc 0), runuser -u nobody was refused
# (rc 1), runuser -u nobody -G sudo ran it (rc 0), runuser -u nobody -G nogroup was refused (rc 1). The check now uses
# runuser; refused is rc 1 (runuser's own exit when the exec is denied). The failed run's results stay.
```

# 2026-12-04, HQ 2026-12-03 ruling 4 (static coverage review 20261204T023223Z): three production-set parameters were shown
# only as state (ssh_acl 37 statements, ssh_strict 37, run_puppet_on_boot 2). Now in effect:
# - base: 192.0.2.3 joins ssh_acl (suite and local fixtures); a-listed-source-bypasses-the-ssh-limits sends 20 SSH connects
#   from it and 20 from 192.0.2.2 in a namespace on the node (p8nb): 20 of 20 in, 5 of 20 (firewall_secure's overall burst);
# - prod (ssh_strict true, acl with 192.0.2.3): prod-strict-ssh-admits-a-listed-source-drops-an-unlisted-one;
# - prod (run_puppet_on_boot true): the set gains `reboot:`, and prod-after-a-reboot-the-boot-ran-the-agent reads, after a
#   reboot of the prod run's node, puppet_boot_run's unit, its log and the agent's last run (puppet_boot_run's own probe).
# The RedHat chrony arm the review also named goes to HQ (not changed here).
# 2026-12-04, authoring error (author run 20261204T074953Z): the-firewall-is-firewall-secure-with-the-acl counts one
# '100 SSH whitelist' rule per address of Hiera's whitelist and the acl; with 192.0.2.3 in the base acl that is 3.
# 2026-12-04, review 20261204T084038Z FAILed on the RedHat NTP arm (:135-148, include ::chrony): its only reading was
# `systemctl is-active chronyd`, already active on a clean RHEL 9. One clear fix: on-redhat-chrony-keeps-the-time reads the
# module's managed /etc/chrony.conf (its header and default servers, read from puppet-chrony on the master: 0-3.pool.ntp.org
# iburst, where RHEL ships `pool 2.rhel.pool.ntp.org iburst`), a selected source and the synchronised clock, as
# ntp-keeps-the-time does on Ubuntu. The static sweep had routed this arm to HQ; it is fixed here as round 2 and reported.
# 2026-12-10, authoring correction (26.04 author run 20261210T051214Z, INVALID_SET: dns-is-left-alone did not hold on
# the clean node): the invariant expected the 24.04 node's own nameservers (1.1.1.1, 8.8.8.8); the 26.04 node's
# resolv.conf names systemd-resolved's stub, 127.0.0.53. A Puppet-header test cannot replace it: the 24.04 node's clean
# resolv.conf already says "File managed by puppet". The check now proves "left alone" as dns_client's empty run does:
# the applied catalog declares dns_client and no resolv_conf resource, and resolv.conf is older than that catalog. That
# fails on a clean node (no catalog), so it is a negative control now.
# 2026-12-10, authoring correction (26.04 after-run 20261210T054758Z for local change #30: ntp-keeps-the-time timed out
# at 120 s). Measured on p8lab-ubuntu2604 with node_base applied:
# - `localhost` resolves to ::1 first on 26.04 (127.0.0.1 on 24.04), and ntpd opens its ::1 socket only some time after
#   start, so `ntpq -pn` timed out at 10 s a call (12 calls overran the probe). The probe now asks 127.0.0.1.
# - ntpd had selected a server within a minute (`*`, offset about 20-54 ms) but stayed in freq_mode (status 0014: no
#   drift file yet, ntpd's first-start frequency training), so the kernel kept STA_UNSYNC and timedatectl said not
#   synchronised for at least 200 s more. The clean 24.04 node already carries ntpsec 1.2.2 with its drift file, which
#   is why the flag came within 60 s there. The check now shows time kept as a selected source with an offset under 1 s,
#   which holds on both; the kernel flag depends on a drift file the class does not manage.
