# HQ 2026-12-25: A, B and C done; the stop for HQ

Written 2026-12-25 after C. Every time and number is measured. The wiki batches of HQ 2026-12-25 (2) are reported in
.codex_state/wiki_drafts/README.md. As HQ allows, D and the wiki's lab checks go on while HQ reads this.

## 1. The accepted items
| item | state | commit |
|---|---|---|
| REVERT_METRICS in the run record | done: each node entry has `revert_metrics`, the whole line, or null | 9679b371 |
| the InRelease signature check in the revert's cache path | done: `BAD_INRELEASE <url> ...` names the URL and the cache's file, also in the cache-failure log and `apt_bad_inrelease` | 9679b371 |
| caching_nameserver closed as environment | done; the journal diagnostic stays | c422227b |
| the approval summary for Salatiel | regenerated (section 6); the tag waits for his approval | c422227b |
| the two process fixes | applied in C (below) and recorded | DESIGN_DECISIONS 2026-12-25 |

**The cache auto-start, exercised for real.**
- **The first revert after power-up did not exercise it.** `lab_power.sh up` starts the lab's service VMs, the cache
  among them, before it reverts the node, so that revert found the cache running: `cache_started:false`, `apt_proxy`
  the cache, 36.1 s.
- **A real run.**
  - I stopped p8lab-cache2 (lab_vm.sh stop) and reverted puppet8node.
  - The revert printed `Starting the lab apt cache VM p8lab-cache2 (state: poweroff)...`, then `The lab apt cache
    p8lab-cache2 answers (apt-cacher-ng active).`
  - Its metrics: `cache_started:true`, `apt_proxy` the cache, `total_s` 33.284, `apt_bad_inrelease` [].
- **So the auto-start matters when only the cache is off**, as on 2026-12-24. After a full power-down, lab_power.sh
  starts the cache itself.

**The process fixes, applied in C.**
- The delegated rehearsal ran every lab call under a laptop-side `timeout -k 30 <limit>` of its own.
- During C I checked `lab_lock.sh holder` against its progress. It held the lock only for the installer's call, and
  nothing held it when it handed back.

## 2. A: scripts
### A.1: --set-password and a stale Hashman lock (70b69438)
- **The change.**
  - Before each setpwint attempt, and before the install's Hashman step, a lock with no pp_auth.py process running is
    moved aside to `/tmp/pp_auth.lock.stale-<UTC>`, never deleted, with one line.
  - When the password is still not set and a lock is held, the message names the lock and how to see its holder.
  - Both password paths go through one function.
- **In C, step 3 over a lock made on purpose:**
  - The lock was made by SIGKILL of setpwint at its prompt.
  - The run printed `Hashman's lock /tmp/pp_auth.lock was left by a Hashman command that stopped (none is running):
    moved aside to /tmp/pp_auth.lock.stale-20261225T212455Z.` and then `admin1's Hashman password is set.`, exit 0.
- **Does a reboot clear the lock? Yes, on both releases.** Measured with a lock-shaped directory
  (/tmp/pp_auth.lock/db/probe), then `systemctl reboot`:
  - On p8lab-inst2604 (26.04) and p8lab-inst2404 (24.04), the boot IDs changed and the directory was gone on both.
  - **26.04:** /tmp is a tmpfs (`findmnt`: tmpfs), with tmpfiles `q /tmp 1777 root root 10d`. The real stale lock of D
    was already gone after the lab's power-down.
  - **24.04:** /tmp is on the root disk, with tmpfiles `D /tmp 1777 root root 30d`; its contents are removed at boot.

### A.2: setpwint's lock, measured (it was left on both paths), fixed as local change #52
- **Measured on p8lab-inst2604** (Hashman from D's install), with a pty driver that types no real password:
  - "Passwords do not match": `exit=1`, lock PRESENT afterwards.
  - The terminal closed at the first prompt: the lock was held while prompting, the wrapper ended on SIGHUP (`exit=-1`),
    and the lock was PRESENT afterwards.
  - Both locks were moved aside, not deleted.
- **The fix (policy B, #52, hashman_base):**
  - pp_auth.py's setpwint releases the lock (unlockdb) on the end of input (EOFError) and on the mismatch.
  - dbutils.py's signals_handle gives SIGHUP the same handler as SIGTERM, SIGINT, SIGALRM and SIGTSTP, so a closed
    terminal ends through signal_exit, which releases the lock.
- **The gate:**
  - New check an-interrupted-interactive-password-change-leaves-no-lock (67f5b461).
  - Before: FAIL on 24.04 (20261225T191238Z, `lock left yes` twice).
  - Harness GREEN; record_green 275587c5.
  - After: ALL_PASS on 24.04 (20261225T195710Z) and 26.04 (20261225T200215Z).
    - One authoring correction came before that. The probe took "ended" from the bash wrapper, which dies on the hangup
      at once, while Hashman's python was still in its handler (20261225T194116Z, 24.04 only). The probe now waits for
      Hashman's own process; the expectation is unchanged.
  - Reviews: Phase 1 FAIL 20261225T201503Z on records. Row #41's after-check (hashman_web's set) had last run before the
    change to hashman_base's files. hashman_web then ran ALL_PASS on the current code (20261225T202058Z). Phase 1 PASS
    20261225T203845Z; Phase 3 PASS on 26.04 (20261225T204933Z) and 24.04 (20261225T210047Z).
- **"Locks before it prompts"** stays as it is (the fix releases it on every exit path). It is not on the clean-up
  list, since HQ asked for it only if neither path leaked.

### A.3: the two installer changes (70b69438)
- **The release.**
  - A new answer key, `release`; --ref wins when given. There is no default guess.
  - Without a release, the installer lists the repository's release-* branches or says there is none. A name the
    repository does not have stops it the same way. A re-run without --ref leaves the checkout.
  - In C, the page's example `release=release-1.0.0` gave `https://github.com/ghomem/infra_populi.git has no branch or
    tag 'release-1.0.0'. Its releases: none yet (no release-* branch)`, exit 1. With `release=main` it gave exit 0 in
    7 min 55 s.
- **git's prompts right after the answers.**
  - An https nodes_repo is cloned right after the answers (and the relay password), before the long steps. git asks
    for the user and token on the terminal; `-c credential.helper=` means nothing stores them.
  - The clone is staged in /root (0700), then moved into manifests/nodes for the deployment user.
  - Without a terminal git never prompts.
  - A URL carrying a user or token is refused among the answers.
- **Tests:** 66 installer tests, 19 of them new (functions run alone with fake git, pgrep and pp_auth).

## 3. B: pages (wiki f6f1201, then ffde06d after C; local, not pushed)
- Master step 5: the first-connection host-key question, one clause.
- Remove a node: "The machine keeps everything Puppet configured on it ...; it only stops being managed."
- Step 3 and "If a step stops": one bullet. A held Hashman lock means another Hashman command is running; a lock left by
  an interrupted run, the installer moves aside itself.
- **What A.3 changed on the page:** the answers' `release=` line, with its comment, the https nodes_repo comment, and
  `--ref REF`.
- **After C:**
  - step 3 names the symbols Hashman allows (`! ? # $ % & * @ + - . _ = ; : | /`, from config.py's WHITELIST_PWD) and
    ends with the installer's agent-run line, and a later run ends at `password is set.`;
  - follow-up 1 gets one more agent run on 26.04 (`http2 off;`, documentation item 5);
  - the Hashman web page: PREFIX is the master's full name, and the title check prints the title only (run as written
    on the lab, `title>Hashman @ Example Ltd`).

## 4. C: the rehearsal, paste only (p8lab-inst2604 restored to STOCK_v2 as the master; p8lab-inst2404 as "your computer" and the relay)
| step | result |
|---|---|
| fresh master, `release=release-1.0.0` (the page's example) | exit 1, the message above |
| fresh master, `release=main` | exit 0, 21:10:31-21:18:26 UTC: `Done: puppet.example.com is an OpenVox 8 master with infra_populi ubuntu2604-confirmed-195-geea39107.` |
| step 3, clean | the first try exit 1: a password with `^` was refused three times (`ERROR Invalid new password, probably it contains forbidden characters`). That is the page defect now fixed. The second try exit 0, with passwd_common and the agent run. |
| steps 4 and 6 | every line the page promises; `running` |
| step 3 after a stale lock made on purpose | exit 0, the lock moved aside (A.1), the password changed |
| step 5 from your computer | the host-key question answered `yes`; shell `admin1@puppet`, in sudo |
| hashman_web with a lab certificate | the web page's test-CA block; `--enable hashman_web`: `Done: infra_populi::hashman_web is on.`; the title check `title>Hashman @ Example Ltd` |
| --relay against the lab's relay | the relay stand-in of postfix_smtp_node's set on p8lab-inst2404. `--relay` asked five values and the password twice, then `Done: the master sends mail through relay.example.com:587 ...`. A test mail (not a page block) left the queue in about 5 s, and the relay logged `sasl_username=p8test-relay` and `status=sent (delivered to mailbox)` |

- **Page defects found and fixed** (section 3): the allowed symbols; step 3's end line and its second run; 26.04's
  extra run in follow-up 1; the web page's PREFIX comment; the title check's second line.
- **Script defects:** none. One note for the clean-up list: after Hashman's third refusal, the installer does not say
  which characters Hashman allows (the page now does).
- **My brief's own errors, not the pages':**
  - `pkill -f 'pp_auth[.]py setpwint'` matched nothing, because Hashman renames its process to `pp_auth.py`. The
    installer's pattern, `pp_auth[.]py`, works.
  - `journalctl -u postfix` is empty on 24.04, where the unit is `postfix@-`.
- **Blocks never run as written:**
  - **The HTTPS credential prompt.** The lab has no git server that asks for a token (the approval report's open row: "an
    https git server in the lab that asks for a token"). Only the unit tests cover it.
  - **Follow-up 3's `ls` check:** the backup was on from `enable=`.
  - **The node page:** not part of C, since D covered it.

## 5. Open for HQ / Salatiel
- **From the wiki batches** (README): the Node page's `BASE=node_base_desktop` cannot compile without log_target;
  network_vpn cannot drop compression; two filesystem_apt code findings; two keys at 0644.
- **REVERT_METRICS:** done. The run record keeps it from now on.
- **The six FOR SALATIEL questions** stay open.
- **Next, while HQ reads:**
  1. the wiki checks for batches 1-4 (each Puppet example compiled or applied on the lab master, every bash block run as
     written);
  2. batch 5's CA test on a rehearsal master;
  3. then D (the six set texts, filesystem_base as rsyslog_client's base, both platforms).

## 6. The approval summary for Salatiel (approval_report.md, c422227b)
(printed in full in the session's reply)
