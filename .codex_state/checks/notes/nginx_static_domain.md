# nginx_static_domain: authoring notes (the comments of .codex_state/checks/nginx_static_domain.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::nginx_static_domain (define, harness title `nginx_static_domain`).
# Fixture (params): domain p8test.example.com, www_root /var/www/html, static_sslprefix p8test, ssl, manage_ssl,
# redirect_to_https = true; redirect_to_www, server_default_create, allow_directory_listing, letsencrypt = false.
# Resulting servers (lines 136-205): static_main_redirector (HTTP, 301 to https://<domain>) and static_https (HTTPS,
# www_root); static_http, static_default and static_https_www_redirector are absent. Required base: nginx_base
# (2048-bit DH group at /etc/nginx/dhparams.pem). Probes talk to the node's own nginx on 127.0.0.1 only.
# 2026-11-20 (backfill batch 6): outcomes table (HQ 2026-11-18 ruling 2); checks unchanged.
```

2026-11-27 (HQ 2026-11-27 item 1, the prod variant's first trial, `.codex_state/checks/public/harness/nginx_static_domain/20261127T232602Z.json`):
authoring correction. prod-serves-the-letsencrypt-shaped-files failed on its expectation's whitespace only: `nginx -T`
prints `ssl_certificate           /etc/ssl/certs/p8test.nginx.bundle.pem;` (column-aligned) and the probe kept that
spacing while the expectation has one space. The behaviour matched the baseline (the bundle and key are the
Let's Encrypt-shaped ones, and the served certificate is the bundle's). The probe now collapses the spacing
(`sed -E 's/^\s*//; s/\s+/ /'`); the expectation is unchanged.

2026-11-28, correction round 1 (review 20261128T190827Z, purpose gap): the accepted-gap row now lists every parameter the
fixtures do not vary (servers_create, adhoc_configs, the ports and the base TLS settings were missing; the fleet usage
shows production sets only the eight the fixtures use). The Let's Encrypt row's evidence was stale: the prod variant
serves the Let's Encrypt-shaped files; what stays uncovered is a certificate actually issued.
# 2026-12-03 (HQ 2026-12-02 (2) ruling 5, the OS-branch sweep's decision 1): the RedHat arm (manifests/
# nginx_static_domain.pp:63-67, the key directory /etc/pki/tls/private) had no run and no row. New variant `rhel` on
# rhel9 with its own params fixture: the set's fixture but www_root /usr/share/nginx/html, the directory RHEL's nginx
# package ships with content (the define serves www_root and never creates it; Ubuntu's /var/www/html does not exist on
# RHEL). Two checks: nginx's server takes its key from /etc/pki/tls/private/p8test.key and the certificate it serves
# over HTTPS carries that key's public key (mismatch: a freshly generated key), and HTTPS serves the www_root files byte
# for byte (mismatch: /etc/hostname). The RedHat catalog is nginx_base and the define, as nginx_frontend's. And the
# default arm's citation (63-72) is added to the certificate row at this run (ruling 5: the five arms tested in effect
# without a citation get it at the set's next run).
# 2026-12-12, authoring correction (26.04 run 20261212T220507Z): OpenSSL 3.5 (26.04) labels the key exchange 'Peer Temp Key:' where 3.0 (24.04) says 'Server Temp Key:' (measured on p8lab-ubuntu2604 with the class applied: Peer Temp Key: DH, 2048 bits / ECDH, prime256v1, 256 bits; secp384r1 alone still refused); the four TLS probes accept either label and print it as Server Temp Key.
