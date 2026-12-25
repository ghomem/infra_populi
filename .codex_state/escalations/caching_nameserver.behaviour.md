# caching_nameserver: behaviour finding on 24.04 (full pass, 2026-12-24)

## What was seen
The first reviewer run (20261223T225500Z-reviewer, review 20261224T002855Z) lost its rhel variant to the RHEL revert (see
the 2026-12-24 decision). The verdict comes from the next review, 20261224T022038Z, whose result is in
`.codex_state/checks/results/caching_nameserver/`.

The ubuntu run's check `the-names-that-failed-resolve-cold` failed. It is local change #9's after-check. After `rndc
flush` it asks each name once with `dig +time=5 +tries=2 @127.0.0.1`, with no retries by design, so an intermittent
SERVFAIL cannot hide. It got:

```
www.debian.org SERVFAIL
www.kernel.org NOERROR
```

Expected: NOERROR for both.

## What else the same run showed
- named was running with `-4`: `named-runs-ipv4-only-without-global-ipv6` passed, so local change #9 was in effect.
- www.debian.org resolved soon after, in `the-node-resolves-through-it-and-the-cache-answers-again`. That probe retries
  up to 10 times, 3 s apart.
- On rhel9, in the same reviewer run, both names resolved cold (NOERROR, 3 and 2 answers).
- Every other check passed on both arms, including the peer's allowed/refused pair and the drift restore with one
  restart.
- The uplink was slow and lossy throughout:
  - about 105-120 KB/s measured that evening;
  - the same night's rhel9 revert lost a transfer to Curl error 28 (dnf's below-1000 B/s-for-30 s abort).
- The previous 24.04 and 26.04 passes of this check passed:
  - 24.04 reviewer run 20261209T022744Z;
  - 26.04 in the full pass, 2026-12-18.

## Why this is escalated, not corrected
There are two readings, and the evidence left does not separate them:
1. **Environment.** named's own recursion for www.debian.org, with its long delegation chain and DNSSEC, timed out on
   the lossy uplink inside dig's 10 s. Any resolver on that link would show this; it says nothing about the class.
2. **The class.** Local change #9 (IPv4-only named) does not remove every cold SERVFAIL for this name. The fix would
   then be incomplete, for example for max-recursion-queries on long chains.

The ubuntu node was powered off after the run. Its journal (named's resolver errors) could only be read by starting it,
and the node can only be started by a revert, which discards that state. Loosening the probe would hide the defect the
check exists to catch, so the expectation is not changed.

## Options
- (a) Re-run the set on a stable uplink. A pass there points to reading 1; a fail points to reading 2.
- (b) Add a diagnostic to the check's effect: the node's named log lines for the query (`journalctl -u named` since the
  flush). The next failure would then show whether named timed out on its upstream servers or hit
  max-recursion-queries. This does not change the expectation.
- (c) Accept reading 1 for this run and keep the set as it is.

Recommendation: (b) now, then (a) when the link allows. The behaviour state stays FINDING until then. Phase 1 is not
affected.

## The re-run (HQ 2026-12-24 E, 2026-12-25)
- **Option (b) is in** (2e3076f2): both cold checks write named's journal since the flush to stderr. The expectations
  are unchanged.
- **Author runs on a stable link:**
  - 24.04 20261225T132817Z, ALL_PASS: `www.debian.org NOERROR`, `www.kernel.org NOERROR` at the first attempt;
  - rhel9 in the same run: NOERROR with 3 and 2 answers;
  - 26.04 20261225T133625Z, ALL_PASS.
- **named's journal since the flush:** only the flush lines (and on RHEL the priming query); no resolver errors.
- **Reviews:** PASS on 24.04 (20261225T134807Z, rhel included) and on 26.04 (20261225T135202Z).
- **Reading:** option (a)'s answer is reading 1, environment. The check passes on a stable link, as it did on 2026-12-09
  and 2026-12-18, and the class is unchanged.
- **Proposed to HQ:** close the finding as environment, and keep the diagnostic in the checks.

## Closed (HQ 2026-12-25)
HQ 2026-12-25 closed the finding as environment: the cold check passes on a stable link (reviews 20261225T134807Z on
24.04 and 20261225T135202Z on 26.04), and the class is unchanged. The journal diagnostic (2e3076f2) stays in both cold
checks for any future failure.
