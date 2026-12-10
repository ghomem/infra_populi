# The 26.04 pass after its first ten (HQ 2026-12-09 (2) ruling 6): escalations, in the order they came — for HQ

The pass continues through these; each is escalated here in full and listed in the end report.

## 1. filesystem_apt, the pre-24.04 arm (waits on HQ 2026-12-09 (2) ruling 3)
- **The item:** manifests/filesystem_apt.pp:127-130, the `else` arm of local change #29: libopenscap8 for Ubuntu releases
  before 24.04, kept for re-pointed production nodes that may still be on 22.04 (HQ 2026-12-02 (2) ruling 5).
- **The state:**
  - On 26.04 it is "not run on this platform", and the 26.04 review passed (20261210T025033Z).
  - On the default platform no lab kind runs it: os_branches lists rhel9, from RedHat facts, but no lab kind is Ubuntu
    before 24.04, and node_base declares filesystem_apt only on Debian. So the default-platform review FAILs on it
    (20261210T010920Z). Its other item (the desktop run's server_mode) is corrected (round 1).
- **What it needs:** the open row naming the arm, lifted by a planned 22.04 kind. That entry is what ruling 3 decides
  from the production counts (prod_os_counts.sh, prepared for Salatiel).
  - The rhel9 listing would also go away with a platform-scope record for filesystem_apt (Debian-only: it installs apt
    scripts; node_base declares it on Debian only). That is a ruling, as for the four classes of HQ 2026-12-04 ruling 4.
- **Recommended:**
  - Rule filesystem_apt Debian-only (rules/platform_scope.yml).
  - Add the 22.04 entry if the counts show 22.04 nodes.
  - Then one default-platform run and review of the set.

## 2. The 24.04 node's sudoers names /opt/puppetlabs/bin; nothing records why
- **Found** in sysmon_base's 26.04 run (20261210T034658Z). The class's Puppet check (nagios-puppet.sh) ran `puppet`
  through PATH and found none: CRITICAL exit 127 in three checks.
- **Measured on 2026-12-10:**
  - Under sudo, PATH is the secure_path. On P8NODE_BASELINE_GREEN_v6 (classic sudo 1.9.15p5), /etc/sudoers names
    /opt/puppetlabs/bin. The file was last changed 2026-01-12, and the node also has /etc/sudoers.d/codex-puppet-node.
  - On p8lab-ubuntu2604 (sudo-rs 0.2.13, sudo-common's /etc/sudoers as shipped) it does not. Stock Ubuntu's secure_path
    names it in neither release.
  - No record (nodes.yml, DESIGN_DECISIONS, the escalations) says who edited the 24.04 node's sudoers or why. So every
    24.04 run of a script that finds the agent through sudo's PATH passed on a lab edit, not on Ubuntu as shipped.
- **Done:** sysmon_base's script now adds /opt/puppetlabs/bin itself (local change #31, policy B). That is the class's
  own fix, needed on any Ubuntu node with a stock sudoers.
- **For HQ:**
  - Should the lab edit be recorded in nodes.yml as a fact of the 24.04 baseline, or removed in a new baseline? Removing
    it would show which other 24.04 results depended on it.
  - Add a cutover check: on a production node, which PATH does the monitoring server's invocation of the Puppet check
    get (sudo's secure_path, or another)?
- **Recommended:**
  - Record it now.
  - Remove it in the next 24.04 baseline refresh, and re-run the sets that call the agent: sysmon_base, puppet_boot_run,
    puppet_commush, puppet_backup.

## 3. Red Hat's services unreachable from the uplink (2026-12-10 from 04:37Z): the default platform's rhel runs wait
- `revert_node.sh --node rhel9` failed twice: "Could not clear the content overrides". On the node, subscription-manager
  logs 503 from subscription.rhsm.redhat.com, and `curl -4` to it and to cdn.redhat.com times out (000).
- From the laptop the same two hosts answer 000, and once with "self-signed certificate in certificate chain".
  www.google.com and forge.puppet.com answer 200. So it is this uplink's path to Red Hat, not the lab.
- **Effect:** every 24.04/RHEL 9 run with a rhel variant ends ENVIRONMENT_FAILED (sysmon_base's after-run
  20261210T043702Z, whose base run is not judged for that reason). The 26.04 pass does not use rhel9 and continues.
  - The default-platform re-runs owed by sets corrected in the pass are listed in the end report and run when Red Hat
    is reachable: sysmon_base, then each later one.
