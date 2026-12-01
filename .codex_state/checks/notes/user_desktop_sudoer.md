# user_desktop_sudoer: authoring notes (the comments of .codex_state/checks/user_desktop_sudoer.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::user_desktop_sudoer (define; harness title p8testuser, the user-identity
# fixture; node kubuntu, Kubuntu 24.04, which carries the lpadmin and sambashare groups). The wrapper builds the group
# list [<given>, <title>, cdrom, dip, plugdev, lp, lpadmin, sambashare, adm, sudo], passes everything to user_base and
# declares user_kde_lock_screen for the user. Fixture (params, never committed): as user_desktop's: myname "P8 Test
# User", a fake SHA-512 hash with salt p8testsalt, mykey = a throwaway RSA public key body; defaults otherwise.
# Adapted from user_desktop's reviewed set, plus the sudo right the extra groups grant. Since 2026-11-17 the set's
# `session` block logs p8testuser in to Plasma after the apply, then two agent runs (Phase 3 desktop sessions), so
# the KDE lock settings the wrapper declares (formerly an uncovered note) are checked too.
# 2026-11-21 (backfill batch 9): purpose and outcomes (HQ rulings 2 and C1). The fixture hash is now the user classes'
# known test password (p8test-user-not-a-secret), so the password and sudo are exercised for real. The params fixture
# gives mygrouplist ['users'] (an existing Ubuntu group), so the wrapper's prepending and user_base's primary-group rule
# are exercised (as user_desktop's set after its review 20261121T135622Z).
```

2026-11-28, correction round 1 (review of user_desktop 20261128T223955Z, the same gaps in this set): myhomemode and
user_shell join the accepted-gap row (no production statement sets them); the groups row says the first given group
becomes primary unless it is sudo or wheel, and variant sudofirst (mygrouplist [sudo]) checks that branch through this
define: the user's own group stays primary, the user is a member of sudo.

2026-12-01 (HQ 2026-12-01 ruling 2): production's desktop users are declared by Hashman, not in node files, so the
accepted-gap row's "no production node uses" rested on node files alone. Hashman's generator
(templates/hashman/libhashman/interface.py.erb, mk_info) writes for user_desktop_sudoer: myname, myhash, ignorekey => true, myppsigs,
myppwrapped. New variant `hashman` (params exactly those five; node fixture p8test_ecryptfs_home, the encrypted home
company laptops have) with four checks through this define: the account, its hash and no managed key; the wrapped
passphrase pushed and decoded; the login password unwraps it (mismatch: a wrong one); it opens the home. The gap row
keeps only what Hashman never writes: screenlock_timeout_minutes, screenlock_grace_seconds, myhomemode, user_shell.

2026-12-01 authoring correction (review of user_desktop_sudoer 20261201T110445Z, derived_from; the same check text in
user_base, hashman_base, user_desktop and user_desktop_sudoer): the opens-the-home check's mutates said the passphrase
goes to "a throwaway session keyring", but ecryptfs-add-passphrase adds the mount and filename keys to root's user
keyring (libecryptfs's add_key with KEY_SPEC_USER_KEYRING; the probe's `keyctl link @u @s` relies on it), where they
stayed after the run, and the /run/p8test-ecr files were not named. The action now unlinks both keys from root's user
keyring after the umount, the effect shows none is left, and the mutates names what the action leaves.
