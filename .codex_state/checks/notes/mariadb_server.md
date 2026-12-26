# mariadb_server: authoring notes (the comments of .codex_state/checks/mariadb_server.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::mariadb_server (class; per-class baseline exception 874f854; migrated with
# the ruled certificate-exec guard (upstream_defects.md mariadb_server) and the HQ batch-7 ruling-4 module-compatibility
# change: the module's File['/var/log/mysql'] carries the class's mode and ordering through a collector override).
# Fixture (params, never committed): a fake root password and, since 2026-11-21, the users p8test_mrw (rw) and p8test_mro
# (ro) with ed25519 hashes of p8test passwords (p8test-mrw-not-a-secret, p8test-mro-not-a-secret); generate_certificates
# default true. The hashes were computed by the lab's MariaDB 10.11 itself (CREATE USER ... IDENTIFIED VIA ed25519 USING
# PASSWORD(...), then mysql.user's authentication_string): the class header's `SELECT ed25519_password(...)` does not
# exist on 10.11 (ERROR 1305), a documentation note.
# Lab Hiera: db::organization 'My Company', db::cname 'example.com', db::email 'user@example.com' (the upstream example
# common.yaml, first in the hierarchy; the p8test_fixtures.yaml keys of the same names come after it and never win).
# Probes run as root, so the mysql client authenticates as root@localhost through /root/.my.cnf (puppetlabs-mysql).
```
# 2026-12-13, HQ 2026-12-12 ruling 5: an open row for the 18.04 client package (:68-71), lifted by the planned, not built kind ubuntu1804; the-users-log-in-with-their-grants also cites the libmariadb3 arm (:72-75): its logins from the node's own client authenticate ed25519 users, which is what that package is for. os_branches: 2 arms, 0 NOT COVERED.
# 2026-12-13, correction round 1 of 2 (prod 0), after review 20261213T075848Z FAILED (purpose gap): the ro user's grant
# (:149, SELECT and SHOW VIEW on *.*) was cited but shown only by a refused CREATE DATABASE, which a user with no grant also
# gets; the GRANT option of both grants (:139, :149) was in no row. New check the-grants-take-effect: ro reads a table and a
# view's definition and cannot insert; each user grants a privilege it holds to a scratch account p8test_mgx@localhost,
# root's SHOW GRANTS shows both; ro granting INSERT, which it lacks, is refused. The outcome row names it.
# 2026-12-14, authoring correction: certificate-subject-from-hiera expected OpenSSL 3.0's display (`C = PT, ...`); 26.04's
# OpenSSL prints `C=PT, ...` for the same certificate (author run 20261214T170429Z, the first 26.04 run past the apply,
# the subject otherwise identical). The probe now drops the spaces around `=`, and the expectation is the compact form.
# 2026-12-14, authoring correction: another-host-logs-in-over-tls pinned MariaDB 10.11's refusal of the login without TLS
# (ERROR 1045, access denied, the user's REQUIRE SSL). MariaDB 11.8 (26.04) refuses it earlier, at the transport, as
# require_secure_transport demands (ERROR 3159, run 20261214T172757Z). Both are the refusal the outcome names; the
# expectation takes either. The TLS login and its answer are unchanged.

## 2026-12-26 — HQ 2026-12-26 items 4-6: the before checks of a policy B change
- Changed for HQ 2026-12-26 (items 4-6). The new or changed checks fail on today's code (the before run), then pass after
  the change (local changes #53 mariadb_server, #54 openvpn_server, #55 and #56 filesystem_apt).
- certificate-files-owner-and-mode now expects the key root:mysql 640; new the-server-key-is-private-and-the-server-restarts-with-tls
  (nobody cannot read it; mariadb restarted, a TLS login reports Ssl_version).
# 2026-12-26, HQ 2026-12-26 (2) item 1 (finding 1): new variant owncert (generate_certificates false: the site's own files from the server's extra_files/ssl/db, the lab master's throwaway set) with checks owncert-the-site-key-drifts (node_agent after it) and owncert-the-agent-run-that-restores-the-key-reports-none-of-it; apply.requires server for that mount. An agent run that replaces the deployed key printed a content diff of it (`puppet agent -t`), and the report it sends (the master stores it) kept it; the check reads the node's last-run report after the node's agent run and prints counts only. Before the fix it must FAIL.
