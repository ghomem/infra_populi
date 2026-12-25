# nginx_frontend_domain: authoring notes (the comments of .codex_state/checks/nginx_frontend_domain.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::nginx_frontend_domain (define; node ubuntu; required_base per plan).
# Fixture (params, never committed): domain p8test.example.com, frontend_sslprefix p8test, manage_ssl true,
# backend_hosts_and_ports ["127.0.0.1:8080"], backend_protocol http; every other parameter at its default
# (enable_ssl true, decorate_naked false, server_https_www_create and redirect_http_www_to_https_www_create true,
# TLSv1.3 only, security_headers false, no IP whitelist, no external-redirect prevention). The lab's throwaway
# certificate (master_fixtures.sh) names p8test.example.com and *.p8test.example.com. Probes connect only to the node's
# own loopback, naming the domain with curl's --resolve.
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1): the parameters production sets are a check in the variant run
# `prod`, the RedHat branch in `rhel` (rhel9); the parameters production does not set are an accepted gap.
# 2026-11-23 authoring correction (sweep run 20261123T135839Z-author, variant prod APPLY_FAILED): the prod
# fixture set dynamic_dns_resolution and www_fix_redirect together, and the class cannot take both: the www-catcher
# location (nginx_frontend_domain.pp:461-477 at the baseline) reads $backend_name, which only the non-dynamic branch sets (:408);
# Puppet 8 refuses the catalog ("Unknown variable: 'backend_name'", :479 of the current file). No production node statement sets both
# (fleet_variants.py usage, names only: 0; both default false; Hiera is not read), so dynamic_dns_resolution moved to
# its own variant `dyn`, with a check that proxies through it. Also corrected: the prod probe's 'Let's Encrypt' echo
# broke its own single quotes; the resolver line tested nothing dynamic (the resolver is rendered in every variant,
# baseline :710) and gave way to proxy_locations_others_config (production sets it; the fixture lacked it) and www_fix_redirect.
# The combination is Phase 5 backlog #14.
# Correction round 1 of the swept set (2026-11-25, review 20261125T095356Z, purpose): decorate_naked, which production
# sets, was untested, and the render line for the www server matched whatever it is (the HTTP www server is always
# there). The line is removed and the prod variant tests decorate_naked as the naked domain's 301 to www over HTTP and
# HTTPS. The parameters no production node sets that the table left out join the accepted-gap row.
# Correction round 2 of the swept set (2026-11-25, review 20261125T101915Z, purpose): the cipher list the class sets for
# TLS below 1.3 had no row; it acts once TLSv1.2 is on, as production sets on 2 node statements and the prod variant
# does, so a prod check now handshakes TLSv1.2 with a cipher in the list and one outside it.
  # 2026-11-18 authoring correction (run 1, 20261118T215346Z): openssl s_client prints "Protocol : TLSv1.2" in the session stub of
  # a refused TLS 1.2 handshake and no Protocol line for TLS 1.3 (measured on the node: nginx answered TLS 1.2 with a
  # protocol-version alert and completed TLS 1.3); the handshake's "New, <version>" line is read instead.
```

# 2026-12-04, HQ 2026-12-03 ruling 4 (the static coverage review: the prod run's proxied-location parameters shown only in
# `nginx -T`): the prod run gains an echoing backend on the fixture's 127.0.0.1:8080 (path, X-P8test-Set, a plain-http
# redirect, a 100 s answer) and requests to the www server through it: the pass suffix and the set header reach the backend,
# the ad-hoc header (and, in the domain set, the security headers with X-Frame-Options DENY) come back, a backend redirect
# comes back as https (www_fix_redirect), the other location adds its header, a 100 s backend is waited for (read timeout
# 121s against the class's 90s), and with SYNs to the backend dropped (an nftables rule) the request ends with 504 after
# about 31 s (connect timeout). proxy_send_timeout gets an honest uncovered row: with the class's 1m body limit a request
# body fits the loopback buffers, so nginx never waits to write.
# The prod requests use curl -k: the prod run takes the Let's Encrypt-shaped bundle (.pem), and these checks are about
# the proxy, not the certificate (nginx_frontend's first run read the base run's .crt and failed on it).
# 2026-12-04, authoring error (nginx_frontend's run 20261204T103436Z): Python's http.server collapses a leading // in
# self.path; the echo backend now reports the request line's raw target, which is what nginx sent.
# 2026-12-04, review 20261204T111051Z (nginx_frontend) FAILed on www_fix_redirect's www-catcher location, exercised by
# no check. With the prod fixture's suffix /p8test-suffix the class built proxy_pass .../ /p8test-suffix and the regex
# ~ //p8test-suffix, which nginx's slash merging never lets a request match: the class adds the slash itself
# (nginx_frontend_domain.pp:470, 568), so the fixture's suffix is now p8test-suffix. The root requests' expected paths lose
# the doubled slash, and prod-a-suffixed-request-is-passed-without-the-suffix-again shows the catcher.
# 2026-12-13, correction round 1 of 3 (production class), after the 24.04 review 20261213T014020Z FAILED (purpose gap): the
# proxy_send_timeout row was uncovered on the ground that a body within client_max_body_size (1m) fits the loopback socket
# buffers; the reviewer judged it testable. New check prod-a-backend-that-stops-reading-ends-at-the-send-timeout: a stand-in
# backend (transient unit p8test-stall-backend) sets a 2048-byte receive buffer and a 536-byte MSS before listen, accepts and
# never reads, so nginx blocks writing a 1,000,000-byte body. Because the prod read timeout (121s) is one second from the
# send timeout (122s), the time alone cannot tell them apart: the check also counts nginx's error-log lines for the request
# that say "while sending request to upstream" (0 before, 1 after), and the time band leaves out 120-121 s.
# 2026-12-13, correction round 2 of 3, after the 24.04 review 20261213T094807Z FAILED (purpose gap): round 1's send timeout
# was accepted; the class's two fixed TLS settings, ssl_prefer_server_ciphers on (:305-306) and the custom DH group
# /etc/nginx/dhparams.pem (:307-308; 2048 bits from nginx_base :36), were in no outcome row. New row and check
# prod-server-cipher-order-and-dh-group, after nginx_static_domain's server-cipher-order-and-dh-group: offered DHE before
# ECDHE, the server answers with ECDHE (first in its list, line 110); offered DHE alone, it answers with a 2048-bit DH key,
# so DHE was available and the first answer was the server's order, not DHE missing. The mismatch offers ECDHE alone.
# 2026-12-13, correction round 3 of 3 (the last), after the 24.04 review 20261213T105334Z FAILED (coverage gap: param prod
# security_headers): round 2's TLS settings were accepted; security_headers adds four headers (:605-610) and only
# X-Frame-Options was read. prod-www-proxies-with-the-suffix-and-the-headers now reads all four (X-Content-Type-Options,
# X-XSS-Protection and Strict-Transport-Security added, each with its derived_from line). Past this round the set is
# escalated as it stands.
# 2026-12-25, correction round 1 of the E review (review 20261225T083619Z: coverage and purpose FAIL on
# dynamic_dns_resolution). As in nginx_frontend's round 3, the dyn fixture's backend was an IP literal, so nothing was
# resolved. The dyn fixture now names p8test-dynbackend.example.com:8080, and the check moves the name in /etc/hosts
# from 127.0.0.1 to 127.0.0.2 (a second backend). After valid=10s, the next request reaches the new address. Also:
# https-proxies-to-the-backend now cites the default OS arm (:279-282), whose /etc/ssl/private key its handshake needs.
