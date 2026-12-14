# letsencrypt_certificate: authoring notes (the comments of .codex_state/checks/letsencrypt_certificate.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 for puppet_infrastructure::letsencrypt_certificate (define; harness title letsencrypt_certificate): DEFERRED.
# The define's whole behaviour is one certbot run: letsencrypt::certonly with the domain list it builds and a DNS-01
# authenticator (DigitalOcean or Hetzner) reading API credentials from credentials_path. The lab has no ACME CA and no
# DNS provider API; Phase 1 went GREEN as mock-apply (node fixture letsencrypt_cert_standin: a self-signed stand-in
# certificate satisfies puppet-letsencrypt's domain-validation guard, so certbot never runs). Nothing the define does
# can be observed on the lab node: the only evidence there is the stand-in the fixture wrote.
# 2026-11-20 (backfill batch 7): purpose added (HQ ruling C1); the deferral stands until the stand-in lifts that follow
# the backfill (a test ACME CA with a DNS-01 stand-in on ubuntu2).
```
# 2026-12-14, authoring correction after the 26.04 deferral review FAILed (20261214T144120Z): the deferral named ubuntu2
# as its lift, and its why suggested a Pebble CA with a DNS stand-in on a second node. ubuntu2 supplies neither an ACME CA
# nor a DNS-01 API, and HQ ruled out a mock DNS API (2026-11-23 ruling 3); the recorded lift is a delegated sandbox zone
# and token against Let's Encrypt staging (DESIGN_DECISIONS 2026-11-27, item 10). lifted_by removed, why rewritten.
# No `needs` fitted an outside account, so the schema gained `outside-service`, lifted by `capability: <what is
# missing>` as an uncovered row can be (tools, 2026-12-14); the set uses it. HQ is told in the report.
