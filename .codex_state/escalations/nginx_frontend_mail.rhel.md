# nginx_frontend_mail — behaviour finding on RedHat (HQ 2026-12-03 ruling 6, first group) — for HQ

**Status: open. The base run passes in full (author run 20261204T181048Z, review 20261204T182626Z); the rhel run's apply
fails, reproduced by the reviewer. The run continues with the next class (more than one reasonable design).**

Production use 0 (migration_order.md). The class has no OS branch of its own; ruling 6 put it in the first group because
it names the mailhosts' key under `/etc/ssl/private`, which ssl_base's RedHat arm moves.

## What was measured on rhel9 (RHEL 9.9, the set's own params fixture)
- Author run 20261204T181048Z and the reviewer's run: rhel APPLY_FAILED, `Error: Systemd start for nginx failed!`,
  agent run 1 exit 6.
- Reproduced with `test_class.sh --node rhel9 --revert-first nginx_frontend_mail` (2026-12-04), then read on the node:
  - `nginx -t`: `nginx: [emerg] unknown directive "mail" in /etc/nginx/nginx.conf:48`;
  - `rpm -q nginx-mod-mail nginx-mod-stream`: neither installed (both are in rhel9's AppStream, `dnf repoquery`);
  - `/etc/pki/tls/private/p8test-key.pem` exists (0600 root); `/etc/ssl/private` does not exist.
- So two causes, the second behind the first:
  1. The mail and stream modules are never installed on RedHat. nginx_base installs the package `nginx` (nginx_base.pp:79-80)
     and prepends `include /etc/nginx/modules-enabled/*` (line 86), Debian's module layout, where Ubuntu's packages
     put the mail and stream modules; RHEL's `nginx` package does not bring nginx-mod-mail or nginx-mod-stream.
  2. The class names the key `/etc/ssl/private/<prefix>-key.pem` (nginx_frontend_mail.pp:31-36), while ssl_base writes
     it under `/etc/pki/tls/private` on RedHat (ssl_base.pp:57-62). nginx_frontend has a RedHat branch for this
     (nginx_frontend.pp:87-99); nginx_frontend_mail has none.

## Options
1. Make the class work on RedHat: install nginx-mod-mail and nginx-mod-stream there (in nginx_base or in this class), and
   choose the key directory by family as nginx_frontend does. Two changes, each with more than one place to make it, and
   the first touches nginx_base, which other classes share.
2. Debian-only, recorded: an `uncovered` row ("RedHat: the mail modules are not installed and the key path is Debian's"),
   lifted by an implementation for RedHat; the rhel run is removed from the set, with this file as evidence.
3. Leave it to Phase 5 (the backlog of RedHat arms), with the rhel run kept as a standing finding.

Recommended: 2. Production use is 0, and option 1 changes a shared class on a platform the class was not written for.

## What HQ is asked
Which of 1-3.
