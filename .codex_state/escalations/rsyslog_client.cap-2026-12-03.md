# rsyslog_client: past the correction cap (round 3 of 3) — for HQ (2026-12-03)

**Status: escalated (run rule, batch-12 ruling 3: three rounds for a production class).** This is not a finding: every
check that ran passed in the author run and in both reviewer runs.

## What round 3 closed
- The gap of review 20261202T175157Z (HQ 2026-12-02 (2) ruling 2) is closed:
  - The options variant now has the ubuntu2 peer listening on 10514 only.
  - A logged line and an auth.log line arrive there under x509/name, with PermittedPeer set to the target.
  - A permitted peer that the peer's certificate does not name is refused ("peer name not authorized"), with no
    session and no line received.
- **Author run 20261203T005222Z:** ALL_PASS, 947.4 s.
- **Reviewer runs 20261203T011812Z and 20261203T013726Z:** base, options and failover ALL_PASS; the reviewer reproduced
  all of the above.

## Why the review (20261203T015904Z) still FAILed
1. **The rhel variant did not run (environment).**
   - In both reviewer runs, the rhel9 node's revert failed at `dnf makecache`.
   - Cause: my own concurrent load. I had launched the kubuntu2604 and gnome2604 release upgrades, which download
     straight from Ubuntu's archive, just before the review.
   - Measured on rhel9 after the review, with the upgrades still downloading: `dnf makecache` got only a few kB/s per
     repository and was killed by `timeout 170` (rc 124). Name resolution worked.
   - The author run before the upgrades passed rhel.
   - The rhel checks need a reviewer run with the uplink free.
2. **A new purpose gap,** which the reviewer found by reading:
   - The auth.log ruleset's own failover action (template :45-61: an omfwd with
     `action.execOnlyWhenPreviousIsSuspended`, a linkedList queue, and `StreamDriverPermittedPeers=<failover>` under
     check_names) is only rendered.
   - The failover variant has forward_auth_log false, and the options variant's failover is a dead documentation
     address.
   - Related: failover under check_names. The legacy `$ActionSendStreamDriverPermittedPeer <target>` (:17) stays in
     force for the legacy failover action (:23). So under x509/name, a failover whose certificate names only itself
     may be refused. That is a lead, not observed.

## Production use (fleet_variants.py, names and counts only)
- failover: 0 production node statements.
- check_names: 0.
- forward_auth_log: 1.
- So both untested paths need `failover`, which no production statement sets. The accepted-gap rule allows them
  (HQ 2026-11-23 ruling 1c).

## Options
1. **Accept the two paths as accepted gaps.** Recommended.
   - An `uncovered` row with `accepted_gap: [failover]` and its fleet evidence, naming the auth.log ruleset's failover
     action and failover under check_names. The lead above is recorded for Phase 5.
   - Then one more reviewer run with the uplink free, for the rhel variant. The set edit needs it anyway.
2. **HQ grants a round 4** to test them:
   - the failover variant with forward_auth_log true and an auth.log line written while the first target is down;
   - plus a check_names failover onto the peer, which would show whether the carried-over permitted peer refuses it.
3. **Leave the set escalated as it is.** Its behaviour state stays "review-failed" in the approval report.
