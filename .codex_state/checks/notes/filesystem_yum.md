# filesystem_yum: authoring notes (the comments of .codex_state/checks/filesystem_yum.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::filesystem_yum (class; node rhel9 since 2026-11-18: production declares it
# only in node_base's RedHat branch, and its scripts call /usr/bin/yum, which Ubuntu lacks). Fixture: defaults (the
# class has no parameters); filesystem_base's lab Hiera puts the scripts in /opt/puppet-infrastructure/bin. The rhel9
# node is registered (BaseOS + AppStream), so the update scripts reach Red Hat's repositories. Probes read the node's
# own files and run its package manager.
# Outcomes table added 2026-11-19 (backfill batch 4, HQ batch-10 ruling 2).
  # 2026-11-18 authoring correction (run 1, 20261118T125339Z): on RHEL 9, `yum update` (dnf) exits 1 for a package
  # that is not installed ("Package nginx available, but not installed"), so the script prints "error updating
  # package" for nginx and httpd, which the node lacks; the installed ones were updated. The expectation now allows
  # error lines only for packages that are not installed. The behaviour is unchanged (noted in the purpose triage).
  # 2026-11-18 derivation correction (review 20261118T131226Z): the pending-update query ran in the action, so the
  # effect only repeated the action's output; the effect now queries dnf itself.
  # 2026-11-29 purpose correction (review 20261129T220500Z, FAIL on purpose): on P8LAB_RHEL9_BASELINE_v4 every package
  # is current, so the surface check's effect held before the script ran and a script that updated nothing would pass.
  # The action now downgrades ca-certificates (noarch, no dependants; the previous BaseOS build) first and records that
  # it is pending (dnf check-update rc 100) before the script; the effect requires that line, then nothing pending
  # after. Tried by hand on a fresh v4 node: pending rc 100 after the downgrade, rc 0 after the script's own
  # `yum update -y ca-certificates`, 19 s. The script and its expectation are otherwise unchanged.
  # 2026-11-29 purpose correction, round 2 (review 20261129T222909Z, FAIL on purpose): the surface script's filtered
  # report (files/yum/yum-update-surface.sh:12-14) was in no outcome. New outcome and check
  # the-surface-script-reports-what-it-updated: ca-certificates one version behind, the script's output must name it
  # in one filtered update line. Measured by hand on a fresh v4 node: dnf 4 prints `  Upgrading        :
  # ca-certificates-...  1/2`, and the only `Updating` line is `Updating Subscription Management repositories.`,
  # which the `/` filter drops, so the report is empty: expected to fail on the baseline script (a finding).
```
