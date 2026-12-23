# user_base: authoring notes (the comments of .codex_state/checks/user_base.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::user_base (define; harness title p8testuser, the user-identity fixture).
# Fixture (params): myname "P8 Test User", myhash the SHA-512 hash (salt p8testsalt) of the test password
# p8test-user-not-a-secret, mykey a test RSA public key, ignorekey false; defaults: mygrouplist [], myhome ''
# (/home/p8testuser), myhomemode '', user_shell /bin/bash, no ecryptfs passphrase (the ruled exec-guard branch,
# user_base.pp:108-135, needs an ecryptfs home that the lab node lacks). Until 2026-11-19 the fixture had a fake hash
# and ignorekey true.
# Purpose and outcomes added 2026-11-19 (backfill batch 5, HQ batch-10 rulings 2 and C1). The fixture moved closer to
# the defaults: ignorekey false (the default) with a test RSA public key as mykey (the class always writes ssh-rsa;
# the private half is not kept anywhere in the repository), and myhash is now the SHA-512 hash (salt p8testsalt) of
# the test password p8test-user-not-a-secret, a lab fixture like the relay password, so the password can be used.
# The login with the password runs su as an unprivileged account in a pty (root's su asks no password), the password
# sent 2 s in (su flushes earlier input: measured 2026-11-19, both passwords refused without the delay).
# Correction round 1, 2026-11-19 (review 20261119T172145Z FAIL, purpose): the empty-hash refusal (:19-22) was in the
# purpose but in no outcome row. It is a row of its own now, uncovered (compile time), with a compile-only run as its
# evidence (the params fixture's myhash blanked for that one compile and restored, sha256 unchanged).
# 2026-11-23 (the sweep, HQ 2026-11-23 ruling 1): a locked hash with other home, shell and groups, and an empty key
# (undeterminable production use: the passwd/ layer) are checks in the variant runs `locked` and `emptykey`; the
# compile refusal, the key login and ecryptfs name what is missing.
# 2026-11-23 authoring correction (sweep run 20261123T130519Z-author): the key-prefix probes of the locked and emptykey variant
# printed field 2 of every line of authorized_keys, the three `# HEADER:` comment lines Puppet's ssh_authorized_key
# provider writes included; they now skip comment and empty lines, as the set's other key probes do. The keys were as
# the baseline makes them (userlocked..., emptykey...).
# Correction round 1 of the swept set, 2026-11-25 (review 20261125T063430Z FAIL, purpose): the ignorekey branch
# (user_base.pp:93-102, for encrypted homes) was in no row. The purpose names it, and the variant run `ignorekey` (the
# base fixture with ignorekey true) checks that no key is then written.
```

2026-11-28, correction round 1 (review 20261128T220745Z, purpose gap): variant sudogroup (mygrouplist [sudo, users]): the
primary group stays the user's own (user_base.pp:24-27) and the user is a member of both; its outcome row. The locked
variant's check also reads the home's owner and group (the myhomemode file resource: user and primary group).

2026-12-01 authoring correction (review of user_desktop_sudoer 20261201T110445Z, derived_from; the same check text in
user_base, hashman_base, user_desktop and user_desktop_sudoer): the opens-the-home check's mutates said the passphrase
goes to "a throwaway session keyring", but ecryptfs-add-passphrase adds the mount and filename keys to root's user
keyring (libecryptfs's add_key with KEY_SPEC_USER_KEYRING; the probe's `keyctl link @u @s` relies on it), where they
stayed after the run, and the /run/p8test-ecr files were not named. The action now unlinks both keys from root's user
keyring after the umount, the effect shows none is left, and the mutates names what the action leaves.

# 2026-12-04, HQ 2026-12-03 ruling 4 (static review 20261204T044105Z: the ecryptfs run's ignorekey, the case it exists for,
# shown by no check of that run): ecryptfs-with-ignorekey-no-key-is-written-into-the-home reads the home's unmounted stub.
## 2026-12-23: full pass, correction round 1 (review FAIL on 24.04, 20261223T123002Z, coverage)
Two gaps, both state reads where the effect is testable:
- The locked run showed the hash and the key only as passwd -S and the authorized_keys field.
- The emptykey run showed mykey only as the field's first 8 characters.
New checks:
- locked-the-password-and-the-given-key-are-refused: su with the base password is refused; the throwaway private key the
  locked fixture passes is refused over SSH (rc 255).
- emptykey-no-key-logs-in-and-the-password-does: the throwaway key is refused (rc 255); the unlocked password still logs
  in.
These are the same probes the wrapper set user.yml gained in its round 2 (5618400f). user_base is used in production
(cap 3).

## 2026-12-23: full pass, correction round 2 (review FAIL on 26.04, 20261223T132203Z, coverage)
The ignorekey run showed the parameter only as an authorized_keys line count. The ignorekey fixture passes the base
run's mykey and hash, so its effect is testable. New check ignorekey-the-given-key-does-not-log-in-and-the-password-does:
- the throwaway private key, which logs in under the base run, is refused (rc 255);
- the password still logs in.

## 2026-12-23: full pass, correction round 3, the last under the cap of 3 (review FAIL on 24.04, 20261223T134932Z, coverage)
The locked run's mygrouplist, myhome, myhomemode and user_shell, and the sudogroup run's mygrouplist, were shown only as
state. New checks:
- locked-the-passed-home-shell-and-groups-in-effect, the probes of user.yml's round 1:
  - a login lands in /srv/p8testhome as -sh;
  - a new file gets group users;
  - another member of users is refused the 0700 home.
- sudogroup-a-session-uses-the-listed-groups:
  - a login session creates files in its own group;
  - it reads root-owned 0640 files of groups sudo and users;
  - it is refused one of group adm.
A further FAIL is past the cap and escalates.
