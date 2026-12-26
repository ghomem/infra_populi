# user_kde_lock_screen: authoring notes (the comments of .codex_state/checks/user_kde_lock_screen.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::user_kde_lock_screen (define; harness title p8testuser, the user-identity
# fixture; required_base user_base creates the user; node kubuntu, Kubuntu 24.04 KDE Plasma 5.27, an X11 session).
# Fixture: params {"screenlock_timeout_minutes": 2} (grace at its default 0): two minutes keep the run short; the class's
# mechanism is the same for any value, and the default five minutes is an uncovered variant row. Without the class's
# settings an idle session does not lock in that time: measured on p8lab-kubuntu 2026-11-20, a fresh Plasma session of
# a user with no kscreenlockerrc was still unlocked 450 s after its login (LockedHint no).
# The define runs configure_lock_screen.sh as the user, guarded by the same script's --check mode; the script acts only
# when `who` lists the user and talks to the user's KDE session. The set's `session` block makes the runner log
# p8testuser in to Plasma after the apply and make two agent runs (the first applies the settings, the second must be
# clean), as a desktop user's next periodic agent run would; the checks then read the result.
# 2026-11-20 (backfill batch 6): purpose and outcomes (HQ rulings 2 and C1), the 2-minute fixture, the idle lock in the
# live session, the harness apply with the user logged out, and an exercise: the user turns the lock off in the live
# session, the node's next agent run turns it back on. Prototyped on kubuntu 2026-11-20: with a 1-minute timeout the
# session locked 71 s after login; with Autolock off it stayed unlocked 90 s past the timeout; restored and reloaded
# over D-Bus, it locked within 5 s (it had been idle longer than the timeout).
```
# 2026-12-12, authoring correction (26.04 pass, before the class's 26.04 run): timing-the-user-logs-in tells the session from logind's Display property instead of who, as the runner's session login now does (DESIGN_DECISIONS 2026-12-12): Ubuntu 26.04 keeps no utmp and its who prints UIDs.
# 2026-12-12, authoring correction (26.04 run 20261212T103609Z): the-agent-run-turns-the-lock-back-on waited 60 s for the lock, assuming the session, idle past the timeout, locks at once when the script reloads the screenlocker (Plasma 5). On 26.04 (Plasma 6.6) Autolock was back to true and the reload ran without the fallback, but the session was not locked 60 s later. Hypothesis: Plasma 6 re-arms the idle timer at configure, so the lock comes one timeout (120 s) after the reload. The check now waits up to 180 s and prints the wait it measured.
# 2026-12-12, authoring correction round 2 (26.04 run 20261212T105930Z): the 180 s wait in the effect hit the runner's fixed 120 s effect timeout (rc 124); the check's timeout applies to the action only. The wait moves into the action (it reads the lock state until locked, at most 180 s, and writes the seconds waited to /run/p8test-kde-lock/wait); the effect reads the lock state and that file.
# 2026-12-12, measured (26.04 run 20261212T112452Z, ALL_PASS): the session locked 120 s after the action began, one 2-minute timeout after the agent run's reload, as the round-1 hypothesis said.
# 2026-12-12, measured (24.04 run 20261212T114802Z, ALL_PASS): on Plasma 5 the session locked at once after the reload (waited 0 s). The 120 s on 26.04 is Plasma 6 re-arming the idle timer at configure.
# 2026-12-26, D (the six set texts accepted after E, HQ 2026-12-25): the grace row named only the default 0 s; the timing run sets 30 s, whose effect needs the same input injection (reviewer note 20261222T095654Z). Text only.
