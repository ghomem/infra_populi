# The 26.04 behaviour pass stops at its first class: saz-sudo 9.0.2's fact fails on sudo-rs — for HQ

**Status: the pass is stopped (HQ 2026-12-03 ruling 9) after 0 of its first ten classes, and the lab is down. Every
26.04 harness run is refused while this stands, so the run rule's "escalate the class and continue" does not apply: no
class can continue.**

## What happened
`phase3.py run packages_base --platform ubuntu2604` (author run 20261204T184708Z,
`checks/platforms/ubuntu2604/results/packages_base/`):
- **The base run is RED in the harness.** The agent run logged
  `Error: Facter: Error while resolving custom fact fact='sudoversion', resolution='<anonymous>': undefined method '[]'
  for nil:NilClass`, and the gate refuses a run that logs an error (`ERROR: A run logged an error.`). The checks did not
  run.
- **The unattended run's apply failed** at `E: Unable to acquire the dpkg frontend lock (/var/lib/dpkg/lock-frontend),
  is another process using it?` (agent run 1, exit 6). Which process held the lock was not observed: the runner had
  powered the node off by the time it was read. A second item, below.
- The rhel and rhel-unattended runs show "not run on this platform", as ruled.

## Cause of the first item (measured and read)
- The fact is saz-sudo 9.0.2's `lib/facter/sudoversion.rb` (the master's Puppetfile pins `mod 'saz-sudo', '9.0.2'`).
  It runs `sudo -V` and takes `%r{^Sudo version ([\w.]+)}.match(...)[1]` with no nil check.
- Ubuntu 26.04 installs sudo-rs by default (escalations/ubuntu-2604-build-2026-12-03.md: "the fresh-install choices"),
  and sudo-rs does not print "Sudo version". The build doc recorded this error as a lead ("The agent run still
  succeeds"). It did not note that the harness gate turns it RED.
- pluginsync puts the fact on every node, whatever class is applied, so every 26.04 run logs it.
- Upstream (saz/puppet-sudo, read 2026-12-04): v10.0.0 (2026-09-29) changed the regex to
  `%r{^(?:Sudo version|sudo-rs)\s+([\w.]+)}i` with `match[1] if match` ("Update facter regex to work for Rust sudo variant
  (sudo-rs) #334"). The newest release is v10.0.1 (2026-10-02), whose metadata requires `openvox >= 8.19.0 < 9.0.0` (the
  lab runs openvox 8.24.2). The voxpupuli/puppet-sudo paths returned 404; the module is still published from saz's
  repository.
- Classes that declare saz-sudo resources: sysmon_fs_health and sysmon_puppet_cert_status (`sudo::conf`).

## Options for the first item
1. **Upgrade saz-sudo to 10.0.1 on the master** (a recorded master step with a snapshot, `puppet module list` clean,
   `puppet generate types`), then the 24.04 canary: the two classes that use `sudo::conf` re-run on 24.04, plus a
   24.04 harness run to show the fact resolves there as before. A major version: its other changes (the Facter API
   change #340, the openvox requirement #329) are read before the step.
2. **Classic sudo on the 26.04 nodes:** install the `sudo` package (sudo.ws) in each 26.04 baseline, so `sudo -V` prints
   "Sudo version". It changes four baselines and moves the nodes away from 26.04's default, which production nodes
   built on 26.04 would have.
3. **A gate exception for this one fact on 26.04.** It weakens the gate, and production 26.04 nodes would still log the
   error on every agent run.

Recommended: 1. It is the module's own fix, it keeps the nodes at 26.04's defaults, and it matters for production too:
every production node that moves to 26.04 with saz-sudo 9.0.2 logs this error on every run.

## The second item: the dpkg lock in the unattended run
Not diagnosed. The build doc found that a first boot runs apt-daily (`unattended-upgrade --download-only`, 6 min 30 s,
holding apt's locks), and the bring-up now disables those timers. Whether the 26.04 server baseline
(P8LAB_UBUNTU2604_BASELINE_v1) still starts an apt job after a revert is the first thing to read when the lab is up again
(`systemctl list-timers` and the journal after a revert, before any apply).

## What HQ is asked
- Which option for saz-sudo.
- Whether the pass restarts from packages_base once it is in place. The pass's first ten classes are, in fleet order:
  packages_base, filesystem_base, firewall_secure, extra_packages_el, rsyslog_base, rsyslog_client, dns_client,
  filesystem_lib64, firewall_ipv6_drop, filesystem_sec.
