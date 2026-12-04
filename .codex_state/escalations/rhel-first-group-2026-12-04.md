# RHEL variants of ruling 6's first group: two classes cannot apply on RedHat — for HQ

**Status: open for postfix_smtp_base and mysql_server; their RHEL variants are not authored. nginx_frontend_mail and
dns_client get theirs. sysmon_puppet_cert_status is in its own file (escalations/sysmon_puppet_cert_status.rhel.md: it
does not compile on RedHat).**

Ruling 6 put these classes in the first group because their own resources use a key path that ssl_base's RedHat arm
moves. Before the key path can matter, their own package names stop the apply on RedHat.

## What was measured (2026-12-04)
- `test_class.sh --compile-only --facts redhat`: postfix_smtp_base, mysql_server, nginx_frontend_mail and dns_client
  compile; sysmon_puppet_cert_status does not.
- On the rhel9 node (RHEL 9.9, BaseOS + AppStream, `dnf -C repoquery --available` on its cached metadata):

| name the class installs | on rhel9 | what rhel9 has instead |
|---|---|---|
| `mailutils` (postfix_smtp_base.pp:74-83) | not in the enabled repositories | `s-nail` 14.9.22 (AppStream) |
| `dovecot-core` (postfix_smtp_base.pp:74-83) | not in the enabled repositories | `dovecot` 2.3.16 (AppStream) |
| `mysql-server-${version}`, i.e. `mysql-server-8.0` (mysql_server.pp:48, baseline 874f854) | not in the enabled repositories | `mysql-server` 8.0.28 (AppStream) |
| `postfix` | postfix 3.5.25 (AppStream) | |
| nginx's mail module (nginx_frontend_mail, through puppet-nginx) | `nginx-mod-mail` 1.20.1 (AppStream) | |

- mysql_server's own header (line 1, baseline 874f854): "Install and configure a MySQL server using the Ubuntu
  packages"; it also writes `/etc/apparmor.d/local/usr.sbin.mysqld` and `/etc/mysql/mysql.conf.d/...` (Ubuntu's
  layout).
- Production use, as migration_order.md counts it (production machines): postfix_smtp_base 0, mysql_server 1. The
  fleet's OS per node is not read (names and counts only).

## Options (each class)
1. Make the class apply on RedHat: package names per family (and for mysql_server, RedHat's configuration layout and no
   AppArmor). A manifest change to the class's interface or behaviour on a platform it was not written for; more than
   one design.
2. Debian-only, recorded: an `uncovered` row in the class's set ("RedHat: the class's own package names do not exist
   there", lifted by an implementation for RedHat), with the measurements above as evidence; no code change.
3. Leave both to Phase 5 (the backlog of RedHat arms), recorded in the approval report.

Recommended: 2 for both. Neither class was written for RedHat (mysql_server says so), and ruling 6's question, whether
the key path moves under them, only arises once they apply there.

## What HQ is asked
Which of 1-3 for each. Until then neither set has a rhel run, and the approval report shows "not run on this platform".
