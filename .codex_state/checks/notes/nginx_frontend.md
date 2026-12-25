# nginx_frontend: authoring notes (the comments of .codex_state/checks/nginx_frontend.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::nginx_frontend (class; node ubuntu; required_base nginx_base,
# filesystem_base). Fixture (params, never committed): domain p8test.example.com, frontend_sslprefix p8test,
# backend_hosts_and_ports ["127.0.0.1:8080"], backend_protocol http, server_monitoring_create true; every other
# parameter at its default (manage_ssl true, server_default_create true, redirect_default false). The class declares
# nginx_frontend_domain for the domain (the frontend checks below are that define's, through this class) and adds a
# default server, a monitoring server and its Nagios check. The lab's throwaway certificate (master_fixtures.sh) names
# p8test.example.com and *.p8test.example.com. Probes connect only to the node's own loopback.
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1): the parameters production sets are a check in the variant run
# `prod`, the RedHat branch in `rhel` (rhel9); the parameters production does not set are an accepted gap.
# 2026-11-23 authoring correction (sweep run 20261123T135444Z-author, variant prod APPLY_FAILED): the prod
# fixture set dynamic_dns_resolution and www_fix_redirect together, and the class cannot take both: the www-catcher
# location (nginx_frontend_domain.pp:461-477 at the baseline) reads $backend_name, which only the non-dynamic branch sets (:408);
# Puppet 8 refuses the catalog ("Unknown variable: 'backend_name'", :479 of the current file). No production node statement sets both
# (fleet_variants.py usage, names only: 0; both default false; Hiera is not read), so dynamic_dns_resolution moved to
# its own variant `dyn`, with a check that proxies through it. Also corrected: the prod probe's 'Let's Encrypt' echo
# broke its own single quotes; the resolver line tested nothing dynamic (the resolver is rendered in every variant,
# baseline :710) and gave way to proxy_locations_others_config (production sets it; the fixture lacked it) and www_fix_redirect.
# The combination is Phase 5 backlog #14.
  # Correction round 1 of the swept set (2026-11-25, review 20261125T091633Z): two lines of production-parameters-render
  # (the www server name and a `return 30x`) matched whatever decorate_naked and redirect_default are, since the HTTP
  # servers always render them. They are removed, and the prod variant tests both parameters as redirects. manage_ssl
  # and redirects_external_location, set by no production node, join the accepted-gap row.
  # Correction round 1 (2026-11-18, review 20261118T220835Z): the status page's refusal off loopback became a check.
  # 2026-11-18 authoring correction (run 1, 20261118T220129Z): nginx's return turns the \n of 'Hello World!\n' into a
  # newline, so the body ends with one; the expectation allowed only a literal backslash-n.
```

# 2026-12-04, HQ 2026-12-03 ruling 4 (the static coverage review: the prod run's proxied-location parameters shown only in
# `nginx -T`): the prod run gains an echoing backend on the fixture's 127.0.0.1:8080 (path, X-P8test-Set, a plain-http
# redirect, a 100 s answer) and requests to the www server through it: the pass suffix and the set header reach the backend,
# the ad-hoc header (and, in the domain set, the security headers with X-Frame-Options DENY) come back, a backend redirect
# comes back as https (www_fix_redirect), the other location adds its header, a 100 s backend is waited for (read timeout
# 121s against the class's 90s), and with SYNs to the backend dropped (an nftables rule) the request ends with 504 after
# about 31 s (connect timeout). proxy_send_timeout gets an honest uncovered row: with the class's 1m body limit a request
# body fits the loopback buffers, so nginx never waits to write.
# The same run adds prod-tls-1-2-is-accepted-too (base_ssl_protocols_prefix; the domain set already shows it), and the rhel
# run on-redhat-https-is-served-with-the-key-from-pki-tls-private: a TLS handshake on rhel9 serves the deployed certificate,
# which needs its key from /etc/pki/tls/private (the static sweep's arm gap, routed to HQ, fixed here in the same cycle).
# 2026-12-04, authoring error (nginx_frontend's run 20261204T103436Z): Python's http.server collapses a leading // in
# self.path; the echo backend now reports the request line's raw target, which is what nginx sent.
# 2026-12-04, review 20261204T111051Z (nginx_frontend) FAILed on www_fix_redirect's www-catcher location, exercised by
# no check. With the prod fixture's suffix /p8test-suffix the class built proxy_pass .../ /p8test-suffix and the regex
# ~ //p8test-suffix, which nginx's slash merging never lets a request match: the class adds the slash itself
# (nginx_frontend_domain.pp:470, 568), so the fixture's suffix is now p8test-suffix. The root requests' expected paths lose
# the doubled slash, and prod-a-suffixed-request-is-passed-without-the-suffix-again shows the catcher.
# 2026-12-25, correction round 1 of the E review (review 20261225T054123Z, FAIL on coverage, every check passing):
# - proxy_send_timeout's open row said the timeout could not elapse with the class's 1m body limit. The reviewer showed
#   the class's own proxy_locations_adhoc_config (production-set, raw_append into the root location) can raise it. The
#   prod fixture's ad-hoc config gains `client_max_body_size 64m;`, the echo backend never reads a POST to a
#   p8test-noread path, and prod-a-backend-that-stops-reading-ends-at-the-send-timeout POSTs 48 MB (more than the
#   loopback buffers) and expects 504 after 122-129 s. The row now names that check.
# - Ubuntu's default OS arm (manifests/nginx_frontend.pp:93-98) was exercised by the default server's HTTPS, but no check
#   named those lines. https-is-served-with-the-key-from-etc-ssl-private does: a handshake with the frontend's own
#   certificate and the key path, with a mismatch (the CA bundle's certificate).
# 2026-12-25, correction round 2 of the E review (review 20261225T062458Z: coverage 20/20, purpose FAIL): with TLSv1.2 on,
# as production sets it, the class's own cipher list, its fixed server order and the DH group (nginx_frontend.pp:43-44,
# 103, 106, 125, 199-201, 292-293) were untested. The prod run gains two checks mirroring nginx_frontend_domain's:
# - prod-under-tls-1-2-only-the-class-ciphers-are-accepted: AES128-SHA is refused with the client at SECLEVEL 0;
# - prod-server-cipher-order-and-dh-group: the server's order wins and DHE gets a 2048-bit group, on www and on the
#   default server.
# 2026-12-25, correction round 3 (the last under the cap) of the E review (26.04 review 20261225T072018Z: coverage and
# purpose FAIL on dynamic_dns_resolution). The dyn fixture's backend was the IP literal 127.0.0.1:8080, so nothing was
# resolved; the check showed the rendering and a request any static upstream would serve alike. The dyn fixture now names
# p8test-dynbackend.example.com:8080, and the check adds the name to /etc/hosts (answered by the resolver 127.0.0.53).
# It serves a page from a backend on 127.0.0.1, moves the name to 127.0.0.2 (a second backend), waits past valid=10s,
# and expects the second backend's page: resolution at request time.
