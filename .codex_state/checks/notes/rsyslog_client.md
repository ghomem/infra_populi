# rsyslog_client: authoring notes (the comments of .codex_state/checks/rsyslog_client.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::rsyslog_client (class; node ubuntu; it declares rsyslog_base itself).
# Fixture (params, never committed; changed 2026-11-18 for these checks, and 2026-11-24): target = the peer's host
# name, target_ip = the peer's host-only address (so the class pins it in /etc/hosts), forward_auth_log true; no
# ssldir_override (rsyslog_base's default, the AIO agent's own ssldir, local change #23); port 6514, check_names
# false, no failover at their defaults.
# The peer (ubuntu2) plays the remote log server: an rsyslog TLS listener on 6514 with the peer's own Puppet
# certificate from the same lab CA (x509/certvalid on both sides). Node probes name no other host; peer probes name
# only the class node's host-only address.
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1): forward_auth_log, check_names and a failover target are a check in
# the variant run `options`; the failover switch itself names what is missing.
# 2026-11-24 (HQ resume rulings 1 and 2): local change #22 removes deleteStateOnFileMove, which rsyslog 8.2312 (Ubuntu
# 24.04) and 8.2310 (RHEL 9.5) reject (escalations/rsyslog_client.behaviour.md). The base run now sets
# forward_auth_log and no ssldir_override: rsyslog must start with no configuration error, a line appended to
# /var/log/auth.log (which only the imfile input reads) must reach the peer, and the TLS files come from the default
# ssldir (#23). The variant `rhel` checks the configuration on RHEL 9.5.
# Outcomes table added 2026-11-19 (backfill batch 3, HQ batch-10 ruling 2), with the restart on a changed rule (line
# 40's comment) the table showed untested; the set-level uncovered entry moved into it.
  # 2026-11-18 authoring correction (run 1, 20261118T111532Z): the peer's server kept its TLS files in
  # /etc/p8test-rsyslog, which Ubuntu's AppArmor profile for rsyslogd does not let it read ("apparmor=DENIED ...
  # /etc/p8test-rsyslog/ca.pem"), so no listener came up. They now live under /etc/rsyslog.d, which the profile allows
  # (the class's own /etc/rsyslog.d/tls is there for the same reason). The behaviour is unchanged.
  # 2026-11-18 authoring correction (run 2, 20261118T111830Z): the class applied (and rsyslog first tried the target)
  # before the peer's server existed, so rsyslog suspended the forward ("Connection refused", next retry in 30 s) and
  # the token line, logged 5 s after the server came up, fell into that suspension and was dropped (the template's
  # legacy action has no queue). The action now restarts rsyslog first, as a client would start with its server up.
  # The behaviour is unchanged; the loss of lines logged while the target is unreachable is noted for Phase 5.
  # 2026-11-24 authoring correction (before run 20261124T163235Z): the journal count ends the probe, and grep -c exits 1
  # when it counts 0, so on rhel9 the check failed with the expected output (1, 1, active, 0); the count now ends in
  # `|| true` (here and in the rhel check). In that run rhel9's rsyslog was 8.2604.0-4.el9_9.1, not the baseline's
  # 8.2310.0-4.el9: installing rsyslog-gnutls upgrades rsyslog from the repository (dnf.rpm.log), and 8.2604 accepts
  # deleteStateOnFileMove (rsyslogd -N1 on a one-input file, measured by hand). The Ubuntu base run failed as before.
# 2026-11-30 (HQ 2026-11-30 ruling 3): wording only. The rhel variant, its outcome and its check named RHEL 9.5 (rsyslog
# 8.2310); the rhel9 baseline is RHEL 9.9 since 2026-11-29, with rsyslog 8.2604.0 (rpm -q rsyslog and dnf repoquery on a
# fresh rhel9 node, 2026-11-30). No probe or expectation changed.
# 2026-11-30 authoring correction, round 1 (review 20261130T183916Z FAIL on purpose): the failover outcome was uncovered
# because "a variant run has no peer", which stopped holding on 2026-11-28 (peer.runs). New variant `failover` (params
# fixture, never committed: target p8test-dead.invalid pinned to 127.0.0.2, where nothing listens on 6514, so rsyslog
# suspends that action at once and no other host is touched; failover = the peer's host name and host-only address;
# no forward_auth_log, check_names false), in peer.runs: the peer runs its TLS server, three logger lines 2 s apart go
# out, rsyslog's only established 6514 session is to the peer, and the peer wrote a line under the node's name. The rhel
# variant's why rested on the same premise: rhel is in peer.runs too, the rhelauth fixture's target is now the peer (was
# p8test-logserver.invalid / 203.0.113.78), and a logged line must reach the peer from RHEL 9.9. Nothing else changed.
  # 2026-11-30 authoring correction (run 20261130T185036Z-author, within round 1): on RHEL 9.9 the peer received the
  # line as `p8lab-rhel9 p8test-rsyslog[3385]: p8test-rsyslog-rhel-token`: RHEL's logger puts its process id in the tag,
  # Ubuntu's does not. The expectation now allows an optional `[pid]`; the line arrived under the node's name as
  # required. Every other check of that run passed (failover and options ALL_PASS; base FINDINGS only through rhel).
# 2026-11-30 authoring correction, round 2 (review 20261130T193401Z FAIL on purpose): ssldir_override, which one
# production node sets (diagnosis/fleet_variant_usage.md), had no outcome row, and variant options set it to the AIO
# default, so no run showed it honoured. The options fixture (local and suite) now sets /etc/puppetlabs/puppet/./ssl, whose
# text differs from the default (as rsyslog_base's override variant does), and a new check reads the catalog's sources
# and compares the copies with the node's identity. The same fixture now sets port 10514 (36 production statements set
# port; every run used the default): the options check counts the two *.* rules and the auth.log ruleset's two
# actions on 10514.
```
# 2026-12-03 authoring correction, round 3 of 3 (review 20261202T175157Z FAIL on purpose; HQ 2026-12-02 (2) ruling 2;
# recorded as a false PASS of the coverage judgement: approved 2026-11-30 with check_names and port only rendered).
# The options variant's run had no peer, so check_names (x509/name with PermittedPeer) and port 10514 were only rendered
# and -N1-accepted. options is now in peer.runs: the peer listens on 10514 only (nothing on 6514), a logged line and an
# auth.log line arrive there under the node's name (the rule's AuthMode x509/name and its PermittedPeer the target, the
# established session on 10514), and a permitted peer the peer's certificate does not carry is refused: the first
# PermittedPeer line changed to p8test-wrong-peer.invalid, rsyslog logs "peer name not authorized", holds no session on
# 10514, and the peer never gets that line. The validator refuses a `mismatch` on a mutating check, so the wrong name is
# its own pair of checks. Measured by hand first on puppet8node and p8lab-ubuntu2 (2026-12-03 00:15Z): "error: peer name
# not authorized - not permitted to talk to it. Names: DNSname: p8lab-ubuntu2; CN: p8lab-ubuntu2;", 0 lines received.
# The options outcome row's "the peer name enforced" became "the peer name required" (render level); the new row holds
# the effect. Nothing else changed.

# 2026-12-03, HQ 2026-12-03 ruling 3 (after round 3's review 20261203T015904Z FAILed past the cap): Salatiel accepts the
# two failover paths the reviewer found only rendered as gaps, since production sets no failover. A new `uncovered` row
# with `accepted_gap: [failover]` names them: the auth.log ruleset's own failover action, and the failover reached under
# check_names. Its why carries the reviewer's lead for Phase 5 (the legacy PermittedPeer of :17 staying in force for
# the legacy failover action of :23), not observed. No check changed; no round 4. Then an author run (the row changes
# the set's content hash) and one reviewer run with the uplink free.
# The same edit cites the failover row's first-target line (forward_simple.conf.epp:20, `*.* @@<target>:<port>`): its
# checks show the dead first target and the session to the failover, so the failover run's `target` was shown in effect
# but uncited (HQ 2026-12-03 ruling 4, group A: cited at the set's next run).
# 2026-12-04, HQ 2026-12-03 rulings 4 and (2) 1 and 3, rsyslog_client's one ruling-4 cycle:
# - forward_auth_log's default (35 production statements run on it; no check showed it): the failover run (which keeps
#   the default) appends a token line to /var/log/auth.log and logs a syslog line after it; the peer, its log server,
#   received the syslog line and not the auth.log line (failover-a-line-is-written-to-auth-log,
#   failover-the-auth-log-line-is-not-forwarded-by-default; a new outcome row).
# - ssldir_override: the options run passed the default directory spelled differently, so the copy could not show its
#   source. It now passes /var/tmp/p8test-ssldir, a copy of the node's ssldir whose CA file ends with a marker comment
#   (node fixture p8test_ssldir_copy, in the suite and the engine); the deployed CA file ends with the marker and the
#   cert and key are the copy's, and the run's TLS sessions use them.
# 2026-12-26, D (the six set texts accepted after E, HQ 2026-12-25): filesystem_base is the class's required base in the plan (as rsyslog_server's), so every run applies it with the class, as node_base does in production; the failover run's node fixture p8test_site_bindir (the bindir stand-in it named as lifted by exactly this) is dropped and removed.
# 2026-12-26, D: the author runs 20261226T094131Z (24.04) and 20261226T094912Z (26.04) stopped at apply with MANIFEST DIFFERS (the harness renders the plan's new required base filesystem_base, the runner built the set's catalog without it): the plan change d294fd3e did not add it to the set's apply catalog. Added on both families, as rsyslog_server has it. Authoring error; nothing judged changes.
# 2026-12-26, D: the re-runs 20261226T104233Z (24.04) and 20261226T105356Z (26.04) FAILED options-copy-the-tls-files-from-the-ssldir-override on order alone: the three catalog lines and sources were the expected ones, but the probe's plain sort now runs under the locale filesystem_base writes (local change #49), whose collation puts ca.pem before NODE.key. The probe sorts with LC_ALL=C, as the other sets do; the three ss address lists the same, for the same reason (they passed). Authoring error; nothing judged changes.
