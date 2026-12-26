# filesystem_apt: authoring notes (the comments of .codex_state/checks/filesystem_apt.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::filesystem_apt (class; node ubuntu; Ubuntu 24.04). Fixture: defaults
# (server_mode true, relevant_updates_method 2, relevant_updates_no_kernel false; no Hiera prio/hour/minute keys, so
# High at 00:00). The class installs update helper scripts, openscap-scanner (24.04) and a daily cron that keeps the
# list of updates of priority >= High in /var/lib/apt-check-updates/list. Probes read the node's own files; mutating
# checks run the helpers as an operator or the cron would, against the Ubuntu archive and Canonical's OVAL data.
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1): the desktop mode, relevant_updates_method 0, no_kernel and a custom
# surface list are checks in the variant runs `desktop`, `method0` and `custom` (composites pass them); the Hiera
# keys name what is missing.
# 2026-11-23 correction round 1 (review FAIL 42b65dd, purpose): relevant_updates_no_kernel's effect, the daily list
# leaving out kernel packages, was checked only as the rendered NO_KERNEL line; the custom variant now runs the job and,
# for contrast, a copy without --no-kernel (check the-no-kernel-job-lists-no-kernel-package). Its first run (20261123T160957Z)
# left it not run behind the custom list's finding; it moved to its own variant `nokernel` (relevant_updates_no_kernel only).
# Its second run (20261123T162415Z) showed the copy without --no-kernel listing no kernel package either: measured the same
# day, the reverted node has 9 kernel-related packages upgradable, but Canonical's OVAL data marks none of them at any
# priority (68 packages listed at Negligible, none kernel-related), so real data cannot show the filter. The check now
# traces the installed job (it hands --no-kernel to the tool) and runs the installed tool on a p8test results fixture.
# Outcomes table added 2026-11-19 (backfill batch 3, HQ batch-10 ruling 2); the set-level uncovered list moved into it.
  # 2026-11-19 correction round 1 (review 20261119T025241Z): the list could be empty and still pass; the reverted node
  # has pending upgrades, so the job's list must now be non-empty with every listed package installed below its
  # candidate, and the next check installs the job's own list (the job, list and install chain end to end).
  # 2026-11-18 purpose correction (review 20261118T121418Z): apt-update-relevant.sh (manifest lines 183-191), the
  # script that installs the updates on the daily list, was missing from the purpose and the checks; it is in both now.
  # 2026-11-18 derivation correction (after filesystem_yum's review 20261118T131226Z, same pattern): the run checks
  # computed their evidence (versions after the run, the pending-upgrade count) inside the action; the actions now
  # record only what they changed and what the wrapper reported, and each effect reads the node's state itself.
  # 2026-11-18 purpose correction (review 20261118T122159Z): the surface, kernel and full update scripts were checked
  # as installed files only; the next three checks run each one (the full update last, as it upgrades everything).
  # 2026-11-25 authoring correction (after run 20261125T224123Z-author, local change #24): the probe strips SURFACE=
  # with sed, but the expectation kept it, so the check could not pass; the node rendered "vim less", as the fixed
  # code makes it. The expectation now matches the probe's output.
```

2026-11-28 (the re-verification after the rename, results/filesystem_apt/20261128T035659Z-author), authoring correction
round 1: the-daily-job-lists-relevant-updates assumed "the reverted node has pending security updates". P8NODE_BASELINE_GREEN_v6
(option A, ruled 2026-11-26) is up to date, so the High list was empty (job rc 0) and the check and the one after it
failed. Measured on a fresh v6 node: with wget and libexpat1 at their noble release versions the job lists both at
Medium and neither at High (Canonical rates their fixes Medium); five more candidates (libtiff6, libarchive13t64,
libssh-4, libsqlite3-0; libgs10 would not downgrade) gave no High entry either. The set now makes the two packages
pending itself: the-high-job-leaves-medium-updates-out (a run at High, the cron's default, lists neither although both
are behind) and the-daily-job-lists-relevant-updates at Medium (both listed, each behind its candidate); the script that
installs the job's list follows unchanged. The dist-upgrade check passed on v6 (option A lifted that item).

2026-11-28, correction round 2 (results/filesystem_apt/20261128T121604Z-author): the High check passed and the Medium
run listed wget and libexpat1, but the check also required every listed package to be behind its candidate, and
liburiparser1 was listed at its candidate (0.9.7+dfsg-2build1): its fix ships only through Ubuntu Pro (esm-apps), the
node is not attached to Pro, and the job evaluates Canonical's USN OVAL file, which carries the Pro fixes too. That is
the job's behaviour at the baseline on any release, not this check's subject; the check now judges the two packages it
made pending. The observation went to escalations/filesystem_apt.behaviour.md for HQ (documentation list).
# 2026-12-09, authoring correction (26.04 after-run 20261209T231156Z for local change #29: the High and Medium job
# checks failed, wget and libexpat1 "not behind"): the setup picked each package's release version as the first madison
# line whose suite is not `noble-*`, a 24.04 codename written into the probe. On 26.04 every suite is resolute*, so it
# "downgraded" to the installed version. The codename is now read from /etc/os-release. Measured on ubuntu2604: wget
# 1.25.0-2ubuntu4.4 (resolute-security) -> release 1.25.0-2ubuntu4; libexpat1 2.7.4-1ubuntu0.5 -> 2.7.4-1.
# 2026-12-09, authoring correction (26.04 run 20261209T233702Z, the-full-update-script-leaves-nothing-to-upgrade:
# "0 upgraded ... and 2 not upgraded"): apt 3 on 26.04 defers apt and libapt-pkg7.0 for phasing (`apt-get -s
# dist-upgrade`: "The following upgrades have been deferred due to phasing"), which any dist-upgrade, the class's
# included, leaves. The expectation of exactly 0 not upgraded held only while no update was phasing. The effect now
# requires 0 upgraded, newly installed and removed, and no package left behind other than ones apt defers for phasing.
# 2026-12-10, correction round 1 (review 20261210T010920Z, 24.04/RHEL 9, FAIL on coverage):
# - the desktop run's server_mode false was shown only as rendering. New check
#   the-desktop-surface-script-updates-the-desktop-list-only runs apt-update-surface-desktop.sh and shows a desktop-list
#   package brought to its candidate while rsyslog (server list only) stays behind. server_mode cannot be an accepted gap:
#   node_base passes it to the class (the validator refuses), although no production statement runs it false
#   (fleet_variants.py on-default: 37 declare the class, all through node_base).
# - the three other parameters production does not use (relevant_updates_method, relevant_updates_no_kernel,
#   apt_surface_list) get their accepted_gap row now (Salatiel, HQ 2026-12-09 ruling 5).
# - the pre-24.04 libopenscap8 arm is not changed here: its open row waits on HQ 2026-12-09 (2) ruling 3 (the 18.04/22.04
#   entries, decided from production's OS counts).
# 2026-12-13, HQ 2026-12-12 ruling 5: an open row for the pre-24.04 openscap arm (baseline :123-126, local change 29's :127-130), lifted by the planned, not built kind ubuntu2204; it says that by version number RHEL 9 would take the arm too, while no composite declares the class on RedHat. os_branches: 4 arms, 0 NOT COVERED.

## 2026-12-23: full pass, correction round 1 (review FAIL on 24.04, 20261223T181732Z)
Authoring correction. After apt-update-dist.sh, "not upgraded other than deferred for phasing" was 1, because the node
baseline (v7, installer-built) holds openvox-agent:
- status hi, at 8.24.2-1+ubuntu24.04, with 8.34.0-1 the candidate;
- measured on a reverted node, `apt-mark showhold`.
dist-upgrade never upgrades a held package, so the class behaved as its script says. The effect now subtracts kept-back
packages that are on hold, as it subtracts phased ones.

The previous review (20261223T173853Z) failed on uplink timeouts. The kernel script hit the 600 s probe limit while
downloading. Before the rerun, the cache was warmed with the reverted node's `apt-get -d dist-upgrade`: 122 packages,
259 MiB, 1159 s.

## 2026-12-26 — HQ 2026-12-26 items 4-6: the before checks of a policy B change
- Changed for HQ 2026-12-26 (items 4-6). The new or changed checks fail on today's code (the before run), then pass after
  the change (local changes #53 mariadb_server, #54 openvpn_server, #55 and #56 filesystem_apt).
- Item 5: surface-list-and-daily-job's list expects libssl3t64 (measured 2026-12-26 on 24.04.5 and 26.04.1:
  `dpkg -S /usr/lib/x86_64-linux-gnu/libssl.so.3` -> libssl3t64); new the-surface-list-names-the-installed-openssl-library.
- Item 6 (variant method0): method-0-a-machine-that-had-the-job-loses-it plants the job as a method 2 run writes it, the
  node's agent runs once more (node_agent), and method-0-has-no-relevant-updates-job finds no job.
