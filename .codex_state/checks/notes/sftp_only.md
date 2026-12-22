# sftp_only: authoring notes (the comments of .codex_state/checks/sftp_only.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::sftp_only (define; harness title sftp_only; required_base ssh_secure). It
# writes two sshd Match blocks for one user: from the whitelisted addresses, a chroot to the directory's parent with
# internal-sftp forced into the directory and a umask; from every other address, DenyUsers. Fixture (params, never
# committed): user_name p8testuser, ip_whitelist [127.0.0.1], directory /srv/p8test-jail/upload (/var/lib until
# 2026-11-21, a jail the user cannot write into); umask 007 and password_authentication no at their defaults. Lab Hiera:
# ssh_secure's AllowGroups includes p8testgroup (master_fixtures.sh). The define manages neither the user nor the
# directories (its warning 1), so the exercise creates them; the unlisted address is the node's own ::1. The upload
# uses curl as the SFTP client (an sftp:// URL to 127.0.0.1): the runner's host rules forbid the sftp, scp and rsync
# commands as copies to another host, and this transfer stays on the node.
# 2026-11-21 (backfill batch 10): first set, with purpose and outcomes (HQ rulings 2 and C1).
  # 2026-11-21 authoring corrections: run 1 (20261121T154535Z) expected 660, but curl asks for mode 0644 and umask 007
  # removes the others' bits, giving 640 (the umask's effect: nothing for others); run 2 (20261121T154957Z) asked for
  # 0666 with --new-file-perms, which this curl does not have (the upload never started). The expectation is now 640
  # from curl's 0644. The behaviour was as expected in run 1.
```

# 2026-12-04, HQ 2026-12-03 ruling 4 (static review 20261204T034147Z: the open run's ip_whitelist and
# password_authentication shown only by sshd -T): the open run creates the user with a throwaway password and logs in by
# password over SFTP from ::1, which the base run's whitelist refuses: it lands in the jail and gets no shell.
# Correction (run 20261204T160640Z): /run is mounted noexec, so ssh could not run the askpass helper there (exec
# Permission denied, even as root); the helper is now /var/tmp/p8test-sftp-pass.
# 2026-12-21/22 the full pass (HQ 2026-12-17 ruling 6), correction round 1 (review FAIL on 26.04, 20261222T045630Z:
# coverage gap, param base directory): 'placed in the directory' (internal-sftp -d, sftp_only.pp:53-54) was shown only as
# sshd -T's forcecommand string, while the lab can show it in a session. sftp-works-in-the-jail-and-nothing-else now, from 127.0.0.1,
# puts a file to the SFTP home ~ (the directory curl resolves at login, which internal-sftp -d sets) and lists ~: the file
# lands in /srv/p8test-jail/upload (0640 under the umask) and ~ lists the directory's files. (OpenSSH's sftp client is
# refused by the validator's no-copy-to-another-host rule even on loopback; curl's sftp:// is the set's client.) The set changed, so it gets author and
# reviewer runs on both platforms.
# 2026-12-22 correction round 2 (review FAIL on 26.04, 20261222T053352Z: purpose gap): 'no forwarding' (sftp_only.pp:56-57)
# was shown only as sshd -T's rendering, while sshd's global defaults allow TCP and X11 forwarding and ForceCommand governs
# only session channels. sftp-works-in-the-jail-and-nothing-else now asks, from 127.0.0.1 with the key, for a TCP forward
# (ssh -W 127.0.0.1:22: expected 'administratively prohibited'; a stream from sshd would show SSH-2.0-) and an X11
# forward (ssh -X with DISPLAY set, -v: expected 'X11 forwarding request failed'). Author and reviewer runs on both
# platforms follow.
