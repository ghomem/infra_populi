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
