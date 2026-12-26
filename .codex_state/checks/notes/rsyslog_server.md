# rsyslog_server: authoring notes (the comments of .codex_state/checks/rsyslog_server.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::rsyslog_server (class; required_base filesystem_base; it includes
# rsyslog_base itself). Fixture: class defaults (port 6514, log_root /var/log, active/retention 7 days, rotation 00:00,
# retention 03:17, max_sessions 2000, notify_on_connection_close false); the lab Hiera binds rsyslog_base's ssldir to
# /etc/puppetlabs/puppet/ssl (master_fixtures.sh). The node's own Puppet certificate (CN/SAN puppet8node) is the
# listener's certificate.
# 2026-11-20 (backfill batch 7): purpose and outcomes (HQ rulings 2 and C1); exercises for the certificate check (a
# self-signed client is refused), the rotation (forced, then a new message lands in a fresh file: rsyslog reopened
# it after the postrotate HUP) and the retention script (planted files of known dates and ages).
# Correction round 1, 2026-11-20 (review 20261120T232205Z, purpose): the server's own logs in its host directory, the
# unknown-program branch, and rsyslogd's own refusal entry as the self-signed check's evidence (prototyped on the node).
```

# 2026-12-04, HQ 2026-12-03 ruling 4 (static review: active_days and retention_days of the custom run shown only in
# the rendered script): custom-the-retention-script-keeps-to-the-custom-days runs the script with files on both sides of
# 3 and 30 days (5 and 1 day for compression, 40 and 20 days for deletion), where the defaults (7, 7) would differ.# 2026-12-11, authoring correction (26.04 run 20261211T214014Z): systemd on 26.04 prints the properties asked of systemctl show in another order than 24.04's (values identical); the probe sorts them.

# 2026-12-17 (HQ 2026-12-15 (5) item 8): variants firewall (manage_firewall) and apparmor (log_root /srv/p8test-logs,
# manage_apparmor), and the base run's invariant by-default-no-firewall-rule-and-no-apparmor-exception. The plan's
# required_external firewall (hazard 14, manage_firewall's rule) is in the harness's catalog, so the set's apply lists
# `external: firewall` too: run 20261217T062908Z refused to apply on the difference (MANIFEST DIFFERS, every run).
# 2026-12-17: runs 20261217T064009Z and (26.04) 20261217T064240Z refused again: the harness renders the required_base
# classes, then the externals, then the target; the set's catalog follows that order now (authoring correction 2).
# 2026-12-17: run 20261217T065208Z: the apparmor variant's message did not land (no /srv/p8test-logs/hosts/...). Measured
# on puppet8node v7: rsyslogd runs as syslog ($PrivDropToUser syslog) and /srv is root:root 0755, so rsyslog cannot
# create the log root; the AppArmor exception alone does not make it writable. The operator prepares that directory
# (the old page's mounted volume); the variant gets it from node fixture p8test_log_root_dir (syslog:adm 0755), and the
# page says so (authoring correction 3: the fixture stood for less than the operator's step).
# 2026-12-26, D (the six set texts accepted after E, HQ 2026-12-25): apparmor-the-exception-names-the-log-root's 'what' said the loaded profile is reloaded, but its probe reads only the file (reviewer note 20261224T184132Z); the 'what' now names the check that shows the reload's effect. Text only.
