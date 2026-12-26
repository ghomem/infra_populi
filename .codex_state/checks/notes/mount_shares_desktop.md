# mount_shares_desktop: authoring notes (the comments of .codex_state/checks/mount_shares_desktop.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::mount_shares_desktop (define, title p8testuser; node gnome, Ubuntu 24.04
# GNOME; until 2026-11-23 MOCK-APPLY: node fixture p8test_desktop_home supplied /home/p8testuser/Desktop). Fixture (params, never
# committed): username p8testuser, one share {share_server: ubuntu2's host-only address, share_name p8share, domain "",
# cifs_version "3.0"} (Samba 4.19 refuses the template's SMB1 default), explorer False (gnome has no dolphin), symlinks
# False; auth_user, cache and delay at their defaults ('$USER', True, 0.5).
# HQ batch-8 ruling 5: ubuntu2 serves a test share (Samba, account p8testuser with a fake password). The node then runs
# the generated scripts as a desktop user would, with the password in $PASSWORD (the script asks kdialog only when it
# is empty) and USER=p8testuser; the scripts run as root here, so the template's `sudo` needs no sudoers rule.
# Node probes name no lab host: the server address reaches the node only through the rendered script.
# 2026-11-20 (backfill batch 7): purpose and outcomes (HQ rulings 2 and C1); checks unchanged.
# Correction round 1, 2026-11-21 (review 20261121T020700Z, purpose): the scripts ran as root, so the mount was private to
# root. They now run as p8testuser, whose sudo for the template's two commands comes from a declared fixture drop-in
# (/etc/sudoers.d/p8test-shares); the mount is checked as the user's own and denied to nobody. The explorer row's
# evidence now names the plan node, not the lab.
# 2026-11-23 (HQ after batch 20, item 6, the stand-in lift "the desktop login"): node fixture p8test_desktop_login
# (a test asset) declares p8testuser and logs it in to GNOME once through GDM's automatic login (removed again);
# the session's xdg-user-dirs creates ~/Desktop with the other XDG directories, owned by the user. The checks are
# unchanged: they never relied on how ~/Desktop came to exist.
```
# 2026-12-12, correction round 1 after the 26.04 review FAIL (checks/platforms/ubuntu2604/reviews/mount_shares_desktop/20261212T131146Z: coverage gap, the explorer default untested and its uncovered reason not holding for it): the params fixture no longer sets explorer (the class default True renders, as in production, which sets no parameter of this define); scripts-render-the-share-and-options expects EXPLORER="True"; the-mount-script-mounts-the-share runs the script with a dolphin stand-in first on PATH that records its arguments, and its effect expects the mount directory /tmp/p8testuser/mnt-manual (as openvpn_set_vpn_passwd_file's set stands kdialog in); the uncovered row keeps the kdialog password prompt only.
# 2026-12-12, correction round 2 (runs 20261212T132356Z on 26.04 and 20261212T133008Z on 24.04: 'file manager not started'): the dolphin stand-in was under /run, which is mounted noexec (measured on puppet8node: the backgrounded stand-in failed with 'Permission denied'); it now lives in /usr/local/lib/p8test-shares/bin.
# 2026-12-13, correction round 3 (HQ 2026-12-12 ruling 3: one more round, the last was lost to the helper's location): after the 24.04 review FAIL 20261212T140706Z (purpose gap: the kdialog password prompt is testable by a stand-in), a kdialog stand-in in /usr/local/lib/p8test-shares/bin records every call and answers --password from a file the check writes. The wrong-password and mount checks run with PASSWORD unset: the prompt for p8testuser is recorded, the mount uses the answer, a wrong answer shows the --error box naming the share; the unmount check records the closing --msgbox. The uncovered kdialog row is gone. If this round fails, the set goes to the approval report as it stands (ruling 3).
# 2026-12-13, HQ 2026-12-13 ruling 5: after round 3's 24.04 review FAILED (20261213T033635Z) on the already-mounted path
# and two share-data variants, Salatiel accepts the already-mounted path as a gap (the class is not used in production):
# an open row with `accepted:`. The share-data variants (a share's domain; an empty cifs_version, 1.0) are an accepted
# gap of the shares parameter, for Salatiel's acceptance. No check changes; one re-review.
# 2026-12-26, D (the six set texts accepted after E, HQ 2026-12-25): the-server-serves-the-test-share's peer action (apt-get install samba) ran past the default 120 s once (reviewer run 20261223T014115Z, rc 124, smbd inactive); timeout 300. Nothing judged changes.
