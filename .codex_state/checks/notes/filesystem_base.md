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
