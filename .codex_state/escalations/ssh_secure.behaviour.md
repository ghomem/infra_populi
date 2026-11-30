# ssh_secure — behaviour findings: the idle-session timeout no longer acts (2026-11-19, CLOSED); RHEL 9.9 enforces the idle disconnect (2026-11-29, CLOSED 2026-11-30)

**Status: CLOSED 2026-11-19.** Fixed by local change #8 (ChannelTimeout session:*= and UnusedConnectionTimeout from client_alive_interval on OpenSSH 9.2+): Phase 1 PASS 20261119T170145Z, Phase 3 PASS 20261119T170844Z. RHEL 9: not enforced, approval_conditions.md #3.

**HQ ruling (batch 14, 2026-11-19):** restore the idle disconnect with sshd's own idle-timeout settings where OpenSSH has them (9.2 and later, so Ubuntu 24.04), set from the class's existing timeout value; where it lacks them (RHEL 9) record it as not enforced, no shell workaround. If the analysis finds a reason this does not work, hold the class and show HQ. The text below is the escalation as sent.

Status: OPEN, for HQ. The reviewer reproduced it (checks/reviews/ssh_secure/20261119T022504Z.json, set PASS with this
finding, purpose covered after one correction). Escalated for this class under HQ batch-12 ruling 5: a finding whose fix has more than one
reasonable design. The run continues with the next class.

## What the class means to do
- `ClientAliveInterval => $client_alive_interval` (default 14400) with `ClientAliveCountMax => '0'` (ssh_secure.pp:5,
  75-76).
- Under OpenSSH before 8.2, a count of 0 ended a session once it had been idle for the interval: a 4-hour idle
  timeout by default.

## What happens on the target release
- **The node:** OpenSSH 9.6p1, Ubuntu 24.04 (`sshd -V`).
- **The node's sshd_config(5), on ClientAliveCountMax:** "Setting a zero ClientAliveCountMax disables connection
  termination."
- **Check `an-idle-session-is-ended-after-the-interval`:** the fixture sets `client_alive_interval` to 10. A session
  that sends nothing for 30 s should end after 10 s. It stayed: `still-connected` (results/ssh_secure/
  20261119T020139Z-author). sshd -T shows clientalivecountmax 0 and clientaliveinterval 10, as the class sets them.
- **So** with the class's settings, idle SSH sessions are never ended on Ubuntu 24.04 (or on any release with
  OpenSSH 8.2 or later, Ubuntu 20.04 onward).

## Options (more than one reasonable design, so policy B needs a ruling)
- **A. `ChannelTimeout session=<interval>`** (OpenSSH 9.2+). It closes session channels with no traffic for the
  interval, the closest equivalent of the old idle timeout. It needs OpenSSH 9.2 or later.
- **B. `UnusedConnectionTimeout`** (OpenSSH 9.2+). It ends connections with no open channels; on its own it does not
  end an idle interactive shell.
- **C. A nonzero `ClientAliveCountMax` (e.g. 3).** It ends only unresponsive clients; a live but idle client answers
  the probes and stays. It is not an idle timeout.
- **D. A shell `TMOUT` (profile.d).** It ends idle interactive shells only, outside sshd.
- **E. No fix:** record that the idle timeout is not enforced on current OpenSSH, and accept it in the approval report.

**Recommendation: A** with the same interval. It keeps the class's intent (sessions idle for the interval end) on the
target release.

## Not affected
Everything else in the set passes:
- the algorithms;
- AllowGroups as login behaviour: a key login in ssh_in works, a key login outside the allowed groups is refused;
- password and root logins refused;
- host keys and the moduli file.

## 2026-11-29: RHEL 9.9 enforces the idle disconnect (CLOSED 2026-11-30 by HQ ruling 2, option A)
Found by the author run after the rhel9 baseline refresh (HQ 2026-11-29 rulings on the rename re-verification, ruling
2): results/ssh_secure/20261129T213956Z-author.json, FINDINGS on one check only. The rhel variant's
`on-redhat-an-idle-session-is-not-ended` expects the idle session to stay connected (approval condition 3: "on an older
sshd (RHEL 9) it is not enforced"). On P8LAB_RHEL9_BASELINE_v4 the session was ended: the probe waited 7 times 5 s, and
the effect printed `ended`. Every other check, in the base run and both variants, keeps its verdict from
20261128T092804Z-author.

Cause, measured on a fresh v4 node: RHEL 9.9 ships `openssh-server-9.9p1-17.el9_9` (`sshd -V`: OpenSSH_9.9p1), where
P8LAB_RHEL9_BASELINE_v3 (RHEL 9.5) had OpenSSH 8.7. The class's local change #8 adds `ChannelTimeout session:*=<n>s`
and `UnusedConnectionTimeout <n>s` whenever the sshd version is 9.2 or later, so on RHEL 9.9 the fixture's
client_alive_interval (30 s) now ends an idle session there too, as it does on Ubuntu 24.04. The class did not change;
the refreshed node now has the newer sshd.

So the class achieves its purpose on RHEL 9.9. The check and the approval condition describe RHEL before the OpenSSH
rebase. Production's RHEL nodes keep the old behaviour until they run an OpenSSH of 9.2 or later.

Options:
- **A.** The rhel variant's check becomes the Ubuntu one: an idle session on RHEL 9.9 is ended within the interval
  window. Approval condition 3 is reworded: "not enforced on an sshd older than 9.2 (RHEL 9 before its OpenSSH 9.9
  rebase)". The variant's `why` names OpenSSH 9.9p1.
- **B.** As A, and the set also keeps a check of the old branch on a node with an older sshd. No active node kind has
  one any more, so it becomes an uncovered row lifted by such a node kind.
- **C.** Keep the rhel check as it is, and record it as environment-limited until a ruling.

Reproduced by the reviewer (checks/reviews/ssh_secure/20261130T003912Z.json, run 20261130T003253Z-reviewer): the
same check fails the same way, everything else in the base run and both variants passes. The reviewer could not read
the node's sshd version and names option B: the older-sshd outcome then has no lab node and belongs under uncovered.

Recommendation: A. The behaviour now matches the purpose, and the class's version branch is the same code that was
reviewed for Ubuntu. Approval condition 3 is HQ's text, so its wording waits for HQ. The run continues; ssh_secure's
behaviour state is a finding until then.

**Closed 2026-11-30 (HQ 2026-11-30 ruling 2: option A).** Approval condition 3 now reads: the idle disconnect is enforced
wherever sshd is 9.2 or later, which includes the lab's RHEL 9.9; it is not enforced on an older sshd. The rhel variant's
check became `on-redhat-an-idle-session-is-ended-after-the-interval` (ebfebcc9). No lab node has an sshd older than 9.2,
so that case is an open uncovered row of the set (lifted_by `capability: a lab node with an sshd older than 9.2`).
Author run 20261130T120553Z and reviewer run 20261130T181229Z: ALL_PASS on the base run and both variants, rhel on
P8LAB_RHEL9_BASELINE_v4; review 20261130T182205Z PASS.
