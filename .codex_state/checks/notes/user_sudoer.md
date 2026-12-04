# user_sudoer: authoring notes (the comments of .codex_state/checks/user_sudoer.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::user_sudoer (define; harness title p8testuser, the user-identity fixture).
# The wrapper appends the admin group to the group list (sudo; wheel on RedHat) and passes everything to user_base.
# Fixture (params, never committed): myname "P8 Test User", myhash the SHA-512 hash (salt p8testsalt) of the test
# password p8test-user-not-a-secret (user's fixture hash; a fake hash until 2026-11-20), mykey = the body of a throwaway
# RSA public key (private half discarded); defaults otherwise (ignorekey false: the key is pushed).
# Node: ubuntu (Debian branch). The RedHat branch (wheel) is an uncovered row.
# 2026-11-20 (backfill batch 7): purpose and outcomes (HQ rulings 2 and C1), and the purpose as behaviour: the user
# becomes root with sudo and its password, a wrong password is refused, and an account outside the admin group is too.
```

2026-11-28, correction round 1 (review 20261128T235148Z, purpose gaps): variant forwarded (mygrouplist [users], myhome,
myhomemode 0700, user_shell /bin/sh, ignorekey true): the given list comes before sudo (users primary, users and sudo
memberships), the home, mode and shell as given, no key; variant ecryptfs (node fixture p8test_ecryptfs_home, the suite's
throwaway values): the forwarded wrapped passphrase is pushed and decoded. These parameters' production use is in the
passwd layer (undeterminable), so they are checks, not accepted gaps; each has its outcome row.

# 2026-12-04, HQ 2026-12-03 ruling 4 (static review 20261204T050951Z): mykey (base) was shown only as a key line, and the
# ecryptfs run's ignorekey and myppwrapped by no check of their own. The base fixture's key is now the suite's throwaway
# key (user_base's), whose private half logs the sudoer in while another key is refused (the-pushed-key-logs-in); the
# ecryptfs run reads the home's stub for no key file and unwraps the forwarded passphrase with the login password, as
# user_base's ecryptfs run does.
# 2026-12-04, correction round 1 (review 20261204T173331Z FAIL: the forwarded run's mygrouplist, myhome, myhomemode and
# user_shell shown only by state reads): forwarded-the-sudoer-logs-in-to-its-home-and-shell-and-is-root logs in with su
# (home and shell), creates a file (primary group users), becomes root with sudo (sudo appended after the given list), and
# shows another member of users refused the 0700 home.
