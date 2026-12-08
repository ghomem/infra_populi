# nginx_frontend_mail: authoring notes (the comments of .codex_state/checks/nginx_frontend_mail.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::nginx_frontend_mail (class; node ubuntu; required_base nginx_base with the
# per-target fixture my_configs {mail, stream, package_name nginx-core, nginx_version 1.24.0}). Fixture (params, never
# committed): domain p8test.example.com, frontend_sslprefix p8test, letsencrypt_certificate true, mail_backend = the
# peer's host-only address. Purpose (the class header): a mail reverse proxy, IMAPS 993, SMTPS 465 and SMTP 25, each
# authenticated by a local auth_http server that points nginx at a local stream which carries the session to the mail
# backend; plus the backend's web interface on 443 through nginx_frontend_domain.
# The peer (ubuntu2) plays the mail backend: postfix (SMTP 25; SMTPS 465 with SASL from dovecot), dovecot IMAPS 993 and
# a TLS web page on 443. Its account p8testuser has the fake password p8test-mail-not-a-secret. Relayed mail never
# leaves it (default_transport error). Node probes name no lab host: the backend reaches the node only through the
# rendered nginx configuration. Mutating checks run after the read-only ones, in file order: the peer is set up first,
# then the node's sessions go through the proxy, then the peer is asked what arrived.
# 2026-11-21 (backfill batch 8): purpose and outcomes (HQ rulings 2 and C1); checks unchanged.
  # 2026-11-18 authoring correction (run 1, 20261118T073212Z): the check sent to p8test@relay.invalid, which the
  # backend's own `default_transport = error:` refused at RCPT (550 "relays nothing") although nginx had passed the
  # login on (the peer logged auth=1). The backend's submissions service now accepts any recipient only from an
  # authenticated sender (permit_sasl_authenticated, reject), and the message goes to the local mailbox. The behaviour
  # is unchanged.
  # 2026-11-18 authoring correction (run 1): nginx does not relay the backend's 535; it closes the session after the
  # backend refuses the login (the peer logged "SASL PLAIN authentication failed"). The probe records any refusal,
  # and the peer check below proves the refusal was the backend's.
  # 2026-11-18 authoring correction (run 1): the SMTPS session logs as postfix/smtpd (not submissions/smtpd), and its
  # client= line with the SASL user appears only for a queued message; the evidence now reads both tokens in the
  # mailbox, the queued SMTPS message's SASL user, and the backend's own refusals of the wrong passwords.
```

2026-11-28, correction round 1 (review 20261128T181023Z, purpose gaps): smtp-25-greets-with-the-helo-name (the port-25
greeting and the mailhost's server_name carry smtp_helo, by default the domain; read on an applied node first:
`220 p8test.example.com ESMTP ready`) and streams-leave-the-backend-certificate-unverified (proxy_ssl_verify off in the
three streams, the default); proxy_ssl_verify joins the accepted-gap row for its true variant (no production statement
sets it). The helo name's other values stay in that row.
2026-11-28, correction round 2 (review 20261128T182731Z, purpose gap): the HTTPS interface's certificate was not checked
(the 443 check uses curl -k). The certificate check now covers 443 with SNI (nginx_frontend_domain gets the frontend's
sslprefix, lines 45-52), with 465 and 993 as before; its mismatch control likewise.

# 2026-12-04, HQ 2026-12-03 ruling 6 (first group): a rhel run (rhel9, the set's own params fixture). The class names the
# mailhosts' key /etc/ssl/private/p8test-key.pem (letsencrypt shape), while ssl_base's RedHat arm (through
# ssl_nginx_domain) writes it under /etc/pki/tls/private. The check expects the class's purpose on RedHat, a valid
# configuration and the frontend certificate on 443, 465 and 993; that the key is missing there is a lead, not observed.
# rhel9's AppStream has nginx 1.20.1 and nginx-mod-mail (dnf repoquery on its cached metadata, 2026-12-04).

# 2026-12-08, HQ 2026-12-04 ruling 4: the class is ruled Debian-only (rules/platform_scope.yml; it never worked on
# RedHat: no mail or stream module there, the key path Debian's). The rhel run, its check, its outcome row and the
# RedHat catalog are removed; phase3.py refuses a run of this set on a RedHat node kind. Its last rhel result stays in
# checks/results (author run 20261204T181048Z, review 20261204T182626Z), the evidence of the ruling.
