# filesystem_base: authoring notes (the comments of .codex_state/checks/filesystem_base.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::filesystem_base (class; node ubuntu). Fixture (params, never committed):
# customize_syslog_mode true, syslog_mode 'u=rw,g=r,o=' at its default. The lab Hiera's filesystem::* keys put the
# local tree at /opt/puppet-infrastructure (bin, etc, backup, pkgsdir). On the clean node /etc/default/locale is
# Ubuntu's link to /etc/locale.conf and /var/log/syslog already has 0640 syslog:adm, so the syslog mode is shown by a
# drift that the class's next agent run corrects. Probes read the node's own files and run its tools.
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1): the default variant (customize_syslog_mode false, node_base's
# default) and the RedHat branch on rhel9 are now checks in the variant runs `default` and `rhel`.
# Outcomes table added 2026-11-19 (backfill batch 3, HQ batch-10 ruling 2); the set-level uncovered list moved into it.
```

# 2026-12-04, HQ 2026-12-03 rulings 4 and (2) 3: the default run (customize_syslog_mode false; node_base's 37 production
# statements run on this default) showed the default only in the catalog (no syslog File resource). Two checks of the
# default run now show its effect: the syslog file is made 0644 by hand, and the node's next agent run leaves it 0644
# (the base run, customize_syslog_mode true, restores 0640). node_agent.after is a list of both drift checks. The
# outcome row "by default ... left alone" maps them too. Nothing else changed.

# 2026-12-15 (HQ 2026-12-15 (5) item 4): the locale across a reboot. The node installer's foolproofing passes found that
# on Ubuntu 24.04 and 26.04 systemd's tmpfiles rule `L+ /etc/default/locale - - - - ../locale.conf` (debian.conf:15)
# replaces the module's file with a link at every boot (escalations/filesystem_base.locale-reboot.md). The set gains
# `reboot:` and two after_reboot checks: the-locale-setting-holds-after-a-boot (the file's content read through the link,
# and a shell's LANG/LC_ALL, before any agent run) and the-first-agent-run-after-a-boot-changes-nothing (the node's
# agent run after the first, from this boot, with no change and no failure). the-locale-setting-works reads the content
# through a link instead of failing on one (`test -L ... && echo link`): with the fix the path stays systemd's link and
# the module's content is its target's. The before run is on the current code (no fix).

# 2026-12-17: review 20261217T004319Z FAILed coverage: local change #49's other branch (the baseline's /etc/default/locale
# file, taken on every release but Ubuntu 24.04 and later) is taken by the rhel run, and no check of that run read it.
# Added on-redhat-the-locale-setting-is-the-modules-file (variant rhel) and its outcome row.
