# packages_base: authoring notes (the comments of .codex_state/checks/packages_base.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::packages_base (class; node ubuntu; required_external none of its own: it
# declares class apt itself). Fixture: defaults (unattended_upgrades false). On Ubuntu the class declares
# `class { 'apt': update => { frequency => 'always' } }`, installs the Debian package list, removes supervisor and
# cloud-init and keeps unattended-upgrades off. The clean node has cloud-init, unattended-upgrades, vim and wget, and
# lacks aptitude, acl, monitoring-plugins-standard, ecryptfs-utils and iptables-persistent (node inventory
# P8NODE_BASELINE_GREEN_v4). Probes read the node's own packages, tools and Puppet's last run report.
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1): unattended_upgrades true (a production node sets it) and the RedHat
# branch on rhel9 are checks in the variant runs `unattended` and `rhel`.
# Correction round 1, 2026-11-23 (review 20261123T120924Z, purpose): the RedHat run also checks vim (vim-enhanced) and
# dnf makecache on every run; unattended_upgrades true on RedHat (dnf-automatic) is the variant run `rhel-unattended`.
# Outcomes table added 2026-11-19 (backfill batch 3, HQ batch-10 ruling 2); the set-level uncovered list moved into it.
  # 2026-11-19 authoring correction (run 20261119T011742Z): Puppet 8 leaves unchanged resources out of the run report
  # (exclude_unchanged_resources true, read on the node), so the exec is looked for in the catalog's resource list and
  # its absence from the report means it made no change.
```
# 2026-12-09, correction round 1 on 26.04 (review 20261209T025225Z, --platform ubuntu2604, FAIL): the unattended run
# showed unattended_upgrades (production 1) only as the package's dpkg state. New check unattended-upgrades-run-when-asked:
# apt enables the daily unattended-upgrade step and a dry run of unattended-upgrade completes and names its allowed
# origins. The lab baselines keep apt-daily-upgrade.timer off, which the class does not manage, so the dry run stands in
# for the timer's run; nothing is installed. The review's other gaps (the RHEL arms and the rhel-unattended parameter)
# were runs this platform does not map: the coverage step now records them as not run on this platform.
# 2026-12-09, correction round 2 (review 20261209T034251Z, 26.04, FAIL on derivation): the dry run downloads the
# archives of the packages it would upgrade (measured on ubuntu2604: 84 -> 128 archives), which mutates did not declare,
# and the effect read only the action's captured output. mutates now declares the download and the log; the action
# records the log's length, and the effect reads the lines the run appended to unattended-upgrades' own log on the node
# (start, allowed origins, the dry-run notice, the decision).
# 2026-12-09, HQ 2026-12-09 (2) ruling 1: the RedHat side is recorded as a behaviour finding, not an open row. New check
# on-redhat-unattended-upgrades-are-turned-on-when-asked (rhel-unattended run): dnf-automatic installed and one of its
# timers enabled. Measured on rhel9 the same day: the install leaves all four timers disabled, so the check is expected
# to fail after apply (the finding, accepted as known).
