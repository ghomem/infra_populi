# hashman_web: authoring notes (the comments of .codex_state/checks/hashman_web.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::hashman_web (class; node puppetserver, the master-role node p8lab-puppetserver,
# a Puppet server whose code tree holds hashman's database; required_base hashman_base (with postfix_smtp_node, the
# local MTA hashman mails through) and nginx_base; node_fixture hashman_master_standin: placeholder files at the lab
# Hiera's example logo paths /path/to/logo.png and /path/to/logo-email.png, the site's own images).
# Fixture: class defaults (letsencrypt_certificate false) and the lab Hiera (hashman::customname 'Hashman',
# hashman::company 'My Company', hashman::address = puppet::address puppet.example.com, hashman::sslprefix
# star.example.com, served by the master's fixture PKI).
# 2026-11-18 (HQ batch-10 rulings 6 and 9): the backend binds 127.0.0.1 (local change #2), checked from the peer and
# through a drift that the next agent run corrects; the logo placeholders are a test asset, not a stand-in.
# 2026-11-18 (HQ ruling C2): Hashman end to end. The administrator adds the fixture user p8hashuser with hashman's CLI
# (SILENT: no mail to the user) and copies the role line hashman prints into a node definition of the master-role
# server, as production copies it into the node definitions. The user changes the initial password in a headless
# Chromium on the peer (ubuntu2), through nginx. Hashman writes the new record. The peer's agent run against the
# master-role server, as p8test-hashman-client, applies the user, and PAM on the peer then accepts the new password
# and refuses the initial one. The initial password goes from the node to the peer as a handed-over file. Node probes
# name no lab host; peer probes name only the class node's host-only address.
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1d): the three one-off rows name what is missing, with their evidence.
# Correction round 1 of the swept set (2026-11-25, review 20261125T083339Z, purpose): two rows were uncovered for reasons
# the lab disproves. Mail: the peer plays the relay host as in postfix_smtp_node's set (submission 587, SASL account
# p8test-relay; the lab Hiera gives p8lab-puppetserver its relay keys), and a help request sent through nginx and the
# mail of a non-SILENT useradd leave the node's postfix and arrive there. Signatures: a lab-generated key pair placed
# at the paths the code reads (a test asset, as the logo placeholders, HQ batch-10 ruling 9) lets /sign and /verify run
# through nginx. These checks come last, after both agent runs.
# 2026-11-25 authoring correction (run 20261125T083822Z-author): the mail fence also rejected loopback, so hashman's
# own SMTP connection to 127.0.0.1:25 was refused (reqhelp 500, useradd failed); and the mails hashman sent during the
# /sign and /verify calls, before the pin, were deferred and kept the queue from emptying. The fence now leaves the
# loopback interface alone and the queue is flushed after the pin. Hashman sent as the baseline makes it.
  # 2026-11-18 (HQ batch-10 ruling 6, policy B): the backend binds to 127.0.0.1 (local change #2); this check expected
  # the baseline's 0.0.0.0 before.
  # 2026-11-18 purpose correction (review 20261118T162830Z): /checkpwd is tested, /sign and /verify and session expiry
  # are listed as uncovered with their reasons.
  # 2026-11-25 (correction round 1 of the swept set): no baseline class deploys the key pair (files/hashman/ssl ships
  # only a public key no manifest installs); a site provides it, so the check places a lab-generated pair where the code
  # reads it, a test asset like the logo placeholders.
```

## 2026-12-22 — full pass, correction round 1 (review FAIL on 24.04, 20261222T230731Z; run 20261222T225915Z-reviewer)
- **The mail check read the peer's mailbox too early.** The node's queue empties once the peer has accepted the mail,
  but the peer's postfix still has to deliver it locally. In the failed run the help request (peer queue id ADCDA84D8E)
  was accepted at 23:05:51 and delivered at 23:05:52 (delays 0.01/1/0/0.01), after the check had read
  /var/mail/p8testuser. The node's journal shows the /reqhelp POST (302) and its mail sent to the relay, and the peer's
  mailbox held "Subject: Help request from p8test-helper" afterwards. The class behaved as the baseline makes it. The
  peer check now waits up to 60 s for the peer's own queue to empty before it reads the mailbox.
- **Gap: the class's only parameter, letsencrypt_certificate.** It is set by the fleet's one hashman_web node statement
  (names and counts, fleet_variant_usage.md). New variant `letsencrypt` with params {letsencrypt_certificate: true}, and
  the check letsencrypt-portal-served-with-the-pem-pair:
  - nginx names the .nginx.bundle.pem chain and the -key.pem key;
  - the .crt and .key pair is absent;
  - it serves two certificates that verify;
  - the portal's title comes back over HTTPS, trusting only the served chain.
  The mismatch control swaps in the system CA bundle as the trust anchor.
- **New uncovered row: the bundled-logo arms (hashman_web.pp:107-115, 128-136).** These run only with the logo Hiera
  keys unset, and the lab's common.yaml sets both. Lifting it needs a Hiera variant per run (capability), the same as
  the session-expiry row.
- Authoring correction (run 20261222T231155Z-author): the title fetch trusted only the served chain with curl's name
  check. The lab certificate's names do not include puppet.example.com (master_fixtures.sh SANs), so curl refused it
  (60). The rest passed in that run: nginx named the .pem pair 4 times, served 2 certificates, and the chain verified.
  The title is now fetched with -k, as frontend-proxies-the-domain-over-tls does, and trust is shown by openssl verify,
  which the mismatch breaks.
