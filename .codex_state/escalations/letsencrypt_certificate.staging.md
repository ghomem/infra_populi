# letsencrypt_certificate — Let's Encrypt staging test: the class side is prepared (WAITING 2026-11-29 for Salatiel's test zone and token)

HQ 2026-11-27 item 10: "prepare the class side for a Let's Encrypt staging test (staging server through a fixture; the
DNS token read from outside git). Salatiel will supply a delegated test zone and a token; wait for them." This replaces
the stand-in lift of `letsencrypt_certificate.standin.md` (a lab ACME endpoint), and documentation_list.md row 8 asks
for the same proof before the new master takes over renewals.

## Prepared

1. **The staging server through a fixture.** The lab Hiera on the master (`master_fixtures.sh`, section hiera) sets
   `letsencrypt::config: {server: 'https://acme-staging-v02.api.letsencrypt.org/directory'}`. The letsencrypt module
   (13.4.0 on the master) takes the ACME directory from that hash (`Hash $config`, default the production directory),
   and `letsencrypt_base` declares the class without passing `config`, so the key applies. Every lab run that declares
   the letsencrypt class asks the staging CA, never the production one. The master's own Hiera data has no
   `letsencrypt::` key, so the lab level, appended last, takes effect. No class file changes.
2. **The token from outside git.** The token reaches the run as `letsencrypt_base`'s `dns_api_token` parameter, from a
   params fixture in the operator's directory (`~/.config/infra_populi/params`, never committed; the pre-commit hook
   refuses params). Both the harness and the public runner read that directory before the suite's fake fixtures, and the
   `for/<target>/` level applies only when `letsencrypt_base` is a base of `letsencrypt_certificate`, so no other set
   sees it.
3. **The set**, drafted below. It stays `deferred` until the material is in place. Its probes never name the zone: the
   certificate is stored under the fixed name `p8test-staging` (`certificate_path`), and the checks read the issuer, the
   names' count, the key's mode, the renewal configuration and a renewal dry run.

## What Salatiel supplies

- **A delegated test zone at Hetzner**, the DNS provider production uses (HQ 2026-12-01 item 4). From the fleet data,
  as a variant and a count only (`fleet_variants.py variant letsencrypt_base provider`, 2026-12-01): production's
  letsencrypt_base statements set provider `hetzner-cloud` 1, `hetzner` 0, `digitalocean` 0 (other 0, not a literal
  0). The Hetzner plugin installs since local change #28 (certbot and certbot-dns-hetzner 3.0.0 in one virtual
  environment, HQ 2026-11-29 ruling 3), and it provides the `dns-hetzner` authenticator the define asks for.
  (Superseded: the DigitalOcean recommendation of 2026-11-29, made while the Hetzner plugin could not be installed.)
- **An API token** that can write TXT records in that zone. A dedicated token, revoked after the test, is recommended:
  during a run it is on the lab node in `dns-creds.ini` (0600) and in the node's catalog cache, both reverted after the
  run.
- **The two files**, mode 0600 (names and keys exactly as here; values are Salatiel's):
  - `~/.config/infra_populi/params/for/letsencrypt_certificate/infra_populi::letsencrypt_base.json`:
    `{"email": "...", "dns_api_token": "...", "domains": ["<name in the zone>"], "provider": "hetzner-cloud"}`
  - `~/.config/infra_populi/params/infra_populi::letsencrypt_certificate.json` (today a fake fixture of the harness):
    `{"domain": "<name in the zone>", "provider": "hetzner", "certificate_path": "p8test-staging"}` (the define's
    Enum has `digitalocean` and `hetzner`; `hetzner` gives `--authenticator dns-hetzner`, the plugin letsencrypt_base
    installs for `hetzner-cloud`)

## Then

The set's deferral is replaced by the checks below, run on the class's plan node (ubuntu) without the stand-in node
fixture (`letsencrypt_cert_standin` makes certonly skip the issuance); the run goes through the public runner, and the
reviewer judges it (`letsencrypt_certificate --phase3`). Without the two files the run would apply the suite's fake
fixtures and certbot would fail: the set is not changed before they exist. The record carries no token: probes print the issuer,
counts and modes, and the resource titles use the fixed name. The approval report's row for the class changes from a
stand-in to a staging pass, or to a finding.

## Draft checks

- the certificate and its key are under /etc/letsencrypt/live/p8test-staging; the key is root-only;
- the issuer is Let's Encrypt's staging CA (an issuer organisation starting `(STAGING)`), and the certificate is valid now;
- with include_root false, the certificate carries exactly one name, the one asked for;
- the renewal configuration names the staging server and the define's authenticator with the credentials path;
- `certbot renew --dry-run --cert-name p8test-staging` succeeds against the staging CA (mutating: a staging order);
- a second agent run changes nothing (the harness's gate already holds this).
