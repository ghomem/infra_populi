# mysql_server: authoring notes (the comments of .codex_state/checks/mysql_server.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::mysql_server (class; per-class baseline exception 874f854; migrated with the
# HQ-ruled module-compatibility change service_name => 'mysql', class_rulings.txt / HQ batch-5 ruling 2).
# Fixture (params, never committed): version 8.0, base_dir /srv (data dir /srv/mysql), the lab master's fixture TLS
# files p8test-chain.pem / p8test-key.pem / p8test.pem (under /etc/mysql/ssl), a fake root password.
# HQ ruling 2: the checks must show a MySQL (not MariaDB) server running from the managed config.
# 2026-11-20 (backfill batch 6): purpose and outcomes (HQ rulings 2 and C1), and the server's behaviour toward clients:
# TLS required and verified against the chain, root's password enforced, the default accounts gone. The fixture's root
# password stays in the params file: the checks use root's socket login (/root/.my.cnf, written by puppetlabs-mysql)
# and a throwaway account p8testsql. Prototyped on the node 2026-11-20: root's plugin is mysql_native_password (the
# module's); a caching_sha2 account fails a plaintext login in the client (ERROR 2061) before the server's transport
# rule, so the throwaway account uses mysql_native_password and the server answers ERROR 3159.
# Correction round 1, 2026-11-20 (review 20261120T115855Z, purpose gap): the TLS key's confidentiality (mysql reads it,
# other users cannot), with a mismatch reading it as nobody.
# Correction round 2, 2026-11-20 (review 20261120T120720Z, purpose gap): root accounts for hosts other than localhost
# (the rest of remove_default_accounts) are counted too.
```
# 2026-12-13, HQ 2026-12-13 (3) ruling 4: the package name and the running version take the run's configured version
# ({{PARAM:version}}: the params fixture with the release overlay releases/ubuntu-26.04/mysql_server.json, version 8.4,
# since 26.04's archive has no mysql-server-8.0); the prose says "the configured version". 24.04 still renders 8.0.
# 2026-12-14, HQ 2026-12-14 ruling 3: mysql_server's $version is optional (local change #44); 26.04's release overlay
# leaves version out (null), so the class installs the unversioned mysql-server there. The package check builds the
# name as the class does (mysql-server, or mysql-server-<version> when one is set; the client the same) and the version
# check takes any release version when none is set. The 26.04 runs of 2026-12-13 (overlay version 8.4) were
# APPLY_FAILED: 26.04 has no mysql-server-8.4.
# 2026-12-26, HQ 2026-12-26 (2) item 1 (finding 1): new checks the-tls-key-drifts (node_agent after it) and the-agent-run-that-restores-the-key-reports-none-of-it. An agent run that replaces the deployed key printed a content diff of it (`puppet agent -t`), and the report it sends (the master stores it) kept it; the check reads the node's last-run report after the node's agent run and prints counts only. Before the fix it must FAIL.
