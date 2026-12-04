# sysmon_puppet_cert_status — its RHEL variant cannot run (HQ 2026-12-03 ruling 6, first group) — for HQ

**Status: open; the class's RHEL variant is not authored. The rest of the first group continues (run rule: a finding with
more than one reasonable design is escalated for its class).**

## What was measured
- `test_class.sh --compile-only --facts redhat sysmon_puppet_cert_status` (2026-12-04): `Error: Could not find resource
  'Exec[apt_update]' in parameter 'require' (file: .../manifests/sysmon_puppet_cert_status.pp, line: 8)`. The same
  compile with Debian facts is OK (the class is Done, behaviour ruled with local change #19).
- The baseline (cf477c6) `manifests/sysmon_puppet_cert_status.pp:3-7` declares `package { ['python3-yaml']: require =>
  Exec['apt_update'] }`. That exec comes from puppetlabs-apt's class, which nothing declares on RedHat. The class has no
  OS branch of its own (escalations/os-branch-sweep-2026-12-02.md, Table B; escalations/rhel-variant-groups-2026-12-03.md,
  first group).
- Production use: 0 (migration_order.md). The fleet's OS per node is not read (names and counts only).

## Why it is not fixed under policy B
The class cannot compile on RedHat at all, and there is more than one reasonable design:
1. Guard the requirement by family (`Exec['apt_update']` on Debian only). This is a manifest change, and the RedHat
   package name `python3-pyyaml` differs from `python3-yaml`, so a second change follows (the package list per family).
2. Declare the class Debian-only: an `accepted_gap` / `uncovered` row in its set ("RedHat: the class does not compile,
   production 0"), with no code change.
3. Leave it to Phase 5 (the backlog of RedHat arms), recorded in the approval report.

Recommended: 2. The class has no production use, and its own behaviour finding (certregen missing on OpenVox 8) already
limits what it can do on the target release.

## What HQ is asked
Which of 1-3. Until then, the set's rows carry no rhel run and the approval report shows "not run on this platform".
