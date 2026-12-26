# Batch 3: lab checks (HQ 2026-12-25 (3) item 1), 2026-12-26 00:33-01:01 UTC
Each page ran on a fresh restore of both machines (P8LAB_INST2604_PAGES_v2, P8LAB_INST2404_PAGES_v1), with node1 as the
web node. There were no page fixes and no HELD items. Logs are in logs/.

| page | examples | blocks run | failed as written |
|---|---|---|---|
| NGINX Static server | step 2 class: applied; "More sites" define: applied | 5 of 5 | none |
| SSL for NGINX | step 3 define: applied; "One certificate for several sites": applied (Verification OK for 3 names) | 6 of 6 | none |
| NGINX Frontend | step 2 class: applied; "More applications" define: applied | 5 of 5 | none |
| Docker container behind NGINX Frontend | step 2 statement: applied (first run 162 s); Options (network, env, volumes, command): applied | 6 of 6, plus Frontend's step 4 | none |
| Let's Encrypt certificates | letsencrypt_base: applied; certificate define: compiled only (issuance needs a DNS provider token); step 6 frontend: applied | 5 of 7 (issuance and `certbot delete` cannot run here) | step 5 lists nothing; step 6's agent run rc 6 (`Could not retrieve information from environment production source(s) puppet:///extra_fil...` for star.example.com-key.pem): the code finding below |

**Code finding, for HQ (two designs: not fixed, the page not changed):** letsencrypt_certificate's
`certificate_path` does not name the certificate.
- **The cause.** Under puppet-letsencrypt 13.4.0 it only becomes the title of `letsencrypt::certonly`, and `cert_name`
  defaults to `$domains[0]`.
- **Measured.** The compiled certbot command is `--cert-name '*.example.com' -d '*.example.com' -d 'example.com'` for
  the page's wildcard, and `--cert-name 'www2.example.com'` for a plain name with `certificate_path => 'p8x'`.
- **What follows.** certbot 4.0.0 uses an explicit cert name literally, so the lineage would be
  /etc/letsencrypt/live/*.example.com. deploy_maintained_certificates.sh then makes `*.example.com-...pem` files (shown
  against a simulated lineage), and step 6's `star.example.com` files never exist.
  - The module's own `unless` guard checks /etc/letsencrypt/live/example.com/cert.pem: a lead, not measured, since
    nothing is issued here.
- **The node side works.** With the files under the star.example.com names, step 6 applied (key 0600, bundle 0644,
  Verification OK).
- **Also affected:** escalations/letsencrypt_certificate.staging.md expects the lineage named by `certificate_path`.
- **Options:**
  - (a) the define passes `cert_name => $final_certificate_path` to letsencrypt::certonly (policy B, a class change);
  - (b) the page says the lineage is named after the first domain, and step 5's and step 6's names change with it.

**Measured beyond the pages (diagnostics):**
- The static class beside the frontend with `server_default_create` at its default compiles, but applied it breaks nginx
  (`a duplicate default server for 0.0.0.0:80`). With `false` it applies. Both pages' advice holds.
- Duplicate declarations as the pages say (two manage_ssl on one prefix; two containers of one image).
- TLS 1.2 is refused by the frontend; Docker's iptables rules survive a second run; nginx_status answers on the node and
  gives 403 from the master.

**Lab arrangements:**
- `PROJECT=pages`; editor steps done non-interactively.
- Test CAs and certificates made on the master, installed with SSL step 2's commands.
- A python test application on 127.0.0.1:8080 (Frontend).
- The master as the client, with /etc/hosts names for the sites.
