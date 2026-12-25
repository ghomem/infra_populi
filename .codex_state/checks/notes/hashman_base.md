# hashman_base: authoring notes (the comments of .codex_state/checks/hashman_base.yml, moved here when the set moved to spec/behaviour/checks/)

```
# Phase 3 checks for puppet_infrastructure::hashman_base (class; required_base filesystem_base; a plain GREEN since
# 2026-11-17, HQ ruling 2: the agent package ships /etc/puppetlabs/code/environments/production/manifests, so the former
# node_fixture puppetserver_code_tree was dropped).
# Fixture: class defaults (debug_mode false) and the lab Hiera (hashman::company 'My Company', hashman::address via
# puppet::address puppet.example.com, hashman::testenv 'False', no minpasswordlen/relaxpassword keys -> 6 / True,
# hashman::dbdir = puppet::manifdir/01_hashman/, hashman::bindir = /opt/puppet-infrastructure/hashman).
# What the checks show: the CLI and its library rendered from Hiera, the empty database files, the Python packages, that
# the CLI starts, and (2026-11-18, HQ ruling C2: node puppetserver, the master-role node p8lab-puppetserver; hashman_base
# composed with postfix_smtp_node, the local MTA its mail needs) the database as Puppet code on a master: the
# administrator adds the fixture user p8hashuser with the CLI, sets its password with `setpw`, and copies the role line
# it prints into the client's node definition. The peer's (ubuntu2) agent run against the master-role server applies
# the user, and PAM there accepts the password. The former `uncovered` note is lifted by that.
# 2026-11-20 (backfill batch 6): purpose and outcomes (HQ rulings 2 and C1), and the server's own agent run after the
# administrator's change (node_agent), which must leave the database alone (replace => 'no').
# 2026-11-20 correction round 1 (review 20261120T104729Z, purpose gap): the CLI's revocation and key distribution were
# not covered. Added: the administrator sets p8hashuser's SSH key (setpubkey), adds p8hashlocked and p8hashexpired with
# passwords and locks one, expires the other, adds and deletes p8hashdel (userdel); the client node definition gets the
# three users' role lines. The agent runs now follow that change. Prototyped on p8lab-puppetserver 2026-11-20: lock
# prefixes the hash with '!', expire turns '$6$' into '$!6$' (the CLI's own auth still accepts an expired password;
# user_base treats any '!' as locked), userdel leaves no line of the user in any database file.
# 2026-11-20 correction round 2 (review 20261120T111006Z, purpose gap): the CLI's support-team notifications (the lab's
# MTA queues them: the fake relayhost defers them, so the queue can be read) and the hashman_web precondition for the
# mails to users. The earlier mail row's evidence was wrong (the lab's hashman::mailfrom is hashman@mycompany.com).
# Authoring error 2026-11-20 (run 20261120T105405Z): the key lines were matched with p8_count (grep -E), and a key's
# base64 body holds '+', a regex quantifier, so the present key read 0; the locked user's key-absence check read 0 for
# the same reason whatever the file held. All three now match the key as a fixed string (grep -F). The behaviour in
# that run was as expected (keys.pp held the key: the-next-agent-run-keeps-the-database passed).
  # 2026-11-18 authoring correction (run 1, 20261118T091214Z): the action ran `setpw` before `unlock`; setpw first
  # authenticates the old password (pp_auth.py.erb:146), which a locked user cannot, so `set -e` stopped the action
  # and nothing was written. The administrator unlocks first, as the web flow (unlock, then login) does. The behaviour
  # is unchanged.
```

2026-11-27 (HQ 2026-11-27 item 4: the ecryptfs row through hashman, with user_base's throwaway material; the peer is
now kubuntu, since printinfo's encrypted-home form is user_desktop). Correction round 1 after the first trial
(`.codex_state/checks/public/harness/hashman_base/20261127T234450Z.json`): the client's catalog did not compile on the
master-role server (`lookup() did not find a value for the name 'filesystem::bindir'`, from user_kde_lock_screen, which
user_desktop declares): that server's code tree holds the module and no Hiera data, and `user` needed none. The
administrator's step now writes the client's per-node data (data/nodes/p8test-hashman-client.yaml, the level the
server's hiera.yaml already has) with filesystem::bindir, and the peer setup creates the bin directory a desktop's base
provides. The mail check's expected list gains `Hashman creation SUCCESS for p8testuser` (the new useradd; setecryptfs
sends no mail). Every other result of that run matched the previous runs.

2026-11-28, correction round 2 (review 20261128T155423Z, purpose gap): the support-team check read only the mails'
subjects, though its outcome says they go from the Hiera sender to the support team. It now also compares, for every
queued mail, the From and To headers and the envelope sender and recipients with MAIL_FROM and SUPPORT_TEAM read from
the rendered config.py (config.py.erb:6-7; hashman_utils.py:37-38, 45 set them from those values), so the set names no
address; every count must be 0.
Round 2, authoring fix within it (results/hashman_base/20261128T160127Z-author: headers 0 and 0, envelopes 19 and 19):
the envelope carries addresses only (MAIL_FROM is `Name <address>`; smtplib sends the address) and Postfix delivers to a
recipient once (the lab's SUPPORT_TEAM lists one address twice), so the envelope is compared with the parsed addresses,
as sets.

2026-11-28, correction round 3 (review 20261128T162440Z, purpose gap), the last for this class: the rendered-config check
now carries MAIL_FROM and SUPPORT_TEAM with the lab Hiera's values (hashman::mailfrom, hashman::team, hashman_base.pp:21-22),
which ties the mail check's comparison to Hiera; the mail check's action runs the two notifying commands the
administrator's step did not, unexpire (p8hashexpired) and extauth (p8hashuser), after the client's agent run, and expects
their subjects; the outcome names every notifying command that runs without hashman_web and leaves reset and inform to
the hashman_web row.

2026-12-01 authoring correction (review of user_desktop_sudoer 20261201T110445Z, derived_from; the same check text in
user_base, hashman_base, user_desktop and user_desktop_sudoer): the opens-the-home check's mutates said the passphrase
goes to "a throwaway session keyring", but ecryptfs-add-passphrase adds the mount and filename keys to root's user
keyring (libecryptfs's add_key with KEY_SPEC_USER_KEYRING; the probe's `keyctl link @u @s` relies on it), where they
stayed after the run, and the /run/p8test-ecr files were not named. The action now unlinks both keys from root's user
keyring after the umount, the effect shows none is left, and the mutates names what the action leaves.

## 2026-12-25 — an interrupted interactive password change leaves no lock (HQ 2026-12-25 A.2)
- Measured first on the 26.04 rehearsal master (p8lab-inst2604, Hashman from the installer of 2026-12-24): `setpwint`
  left /tmp/pp_auth.lock after "Passwords do not match" (exit 1) and after its terminal closed at the first prompt
  (the wrapper ended on SIGHUP). Every later Hashman command then fails with "could not acquire a lock".
- New check an-interrupted-interactive-password-change-leaves-no-lock, with its outcome row. It drives setpwint on a
  pseudo-terminal through both endings, types no real password, and moves a lock left behind aside so that the later
  checks still run. Expected to fail on today's code (the before run of local change #52), then pass after the fix.
- **Authoring correction (run 20261225T194116Z, 24.04):** after #52 the mismatch path passed on both platforms and the
  closed-terminal path passed on 26.04 (20261225T194631Z), but on 24.04 the probe found the lock still there. The probe
  took "ended" from the wrapper (bash, pp_auth.sh), which dies on the hangup at once, while Hashman's python process
  goes on in its signal handler (which restores the database copy, then releases the lock). It now waits until the
  wrapper and every `pp_auth.py setpwint` process have ended (30 s at most) before it looks at the lock; a process
  still running then reads "ended no". The expectation is unchanged.
