# sysmon_base: authoring notes (the comments of .codex_state/checks/sysmon_base.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::sysmon_base (class; node ubuntu; required_base filesystem_lib64 [Debian];
# no parameters). The class installs the node-side Nagios checks a monitoring server runs over NRPE or SSH. Each check
# below runs one of them on the node as the monitoring server would, with thresholds chosen to reach a known state.
# Values were measured on the node after one harness apply (2026-11-18) before writing them; the netstat scripts and
# nagios-puppet.sh did not reach their intended results there (see the outcomes table).
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1b): the RedHat branch is checked in the variant run `rhel` (rhel9).
# 2026-11-23 authoring correction (sweep run 20261123T122804Z-author, variant rhel): the package-count probe piped the
# check into `head -1` and took the check's exit status from PIPESTATUS; head closed the pipe after the first line, so
# the check died of SIGPIPE (rc=141) after printing `OK -`. The probe now captures the output first and takes the
# check's own exit status.
  # Correction round 3 (2026-11-19, HQ batch-12 ruling 3; review 20261118T211242Z): the Puppet check's failed-run
  # CRITICAL branch (agent exit above 2) is exercised, and the Elasticsearch stand-in records the request it gets.
  # Sweep correction round 1 (2026-11-23, review FAIL cc10c36; the sweep's own review cycle): the RedHat package count is
  # checked against dnf's own list at a threshold it reaches (558 Important entries measured on the rhel9 node that day),
  # the RHEL install check covers every file as the Ubuntu one does, and check_os_version.sh runs on rhel9 (no lsb_release).
  # Its first run (20261123T181515Z) printed the state word of every line: the check's output carries its package list
  # over many lines (WARNING, rc=1, the count equal to dnf's, all as expected); the effect now reads the first line only.
  # Correction round 2 (2026-11-18, review 20261118T210122Z): the Elasticsearch check is exercised on the node (it
  # queries localhost:9200, so a stand-in there drives it), and the RHEL package-count branch has its own row.
  # Correction round 1 (2026-11-18, review 20261118T204912Z): every alarm path is now exercised (the Puppet check's
  # CRITICAL, the stale package list, CPU CRITICAL under load, bandwidth WARNING and CRITICAL), measured by hand on the
  # applied node first.
  # 2026-11-18 authoring correction (run 2, 20261118T201641Z): `grep -c` exits 1 when it counts 0, so the probe's last
  # line made rc 1 once netstat was present; it now ends with `|| true`.
  # 2026-11-18 authoring correction (run 3, 20261118T202120Z): the check prints its package list one name per line
  # after the status, so only its first line is compared now.
  # 2026-11-18 authoring correction (run 3, 20261118T202120Z): `grep -c` exits 1 when it counts 0; the last line now
  # ends with `|| true`.
```

2026-11-28 (the re-verification after the rename, results/sysmon_base/20261128T102222Z-author): authoring correction.
the-bandwidth-check-reports-throughput expected `in 1 sec`; the script's DURATION is the difference of two whole-second
`date +%s` readings around `sleep 1` (files/sysmon/check_bandwidth.sh:52-61, :98), so it is 1 or 2 depending on when
the second boundary falls; the run reported 2. The expectation accepts either; the behaviour matched the baseline.
# 2026-12-10, authoring correction (26.04 author run 20261210T033737Z): the-os-check-reports-the-release expected
# "OK - OS: Ubuntu 24.04", a release written into the set; on 26.04 the script correctly reported Ubuntu 26.04. The check
# now compares the report with the node's own /etc/os-release VERSION_ID. The 14 mutating checks of that run did not run
# (the runner runs them only when every read-only check passed). Every set was swept for other release-specific values in
# probes and expectations; none was found.
# 2026-12-10, authoring correction (24.04 run 20261210T035324Z: the-package-count-check-warns-at-its-threshold read
# rc=141 for the first call): the probe piped the script into `head -1`, which may close the pipe while the script is
# still writing, so the script died of SIGPIPE (141) depending on timing. The probe now captures the whole output and
# its exit code before cutting the first line.
