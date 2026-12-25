# HQ 2026-12-24 C and D: the script batch and the paste-only rehearsal

Written 2026-12-25 after D. As HQ 2026-12-24 (2) ruled, E starts after this report without waiting; this report does not
stop the lab. Every time and number is measured; a cause not measured is marked as a hypothesis.

## 1. C: the script batch (done)

| item | state | commits |
|---|---|---|
| Script changes 1-5, with the option names proposed (accepted, HQ 2026-12-24 (2) 2) | done, 49 installer tests pass, shellcheck clean | 2ed6f3f9 |
| puppet_backup fix, policy B (local change #51): backup dir 0700, archives 0600 (`umask 077` in the cron command) | every gate passed on 24.04 and 26.04 | 08532075 ... |
| rsyslog classes install rsyslog-check.sh (ruled additions #2 client, #3 server; `install_check_script`, default off) | every gate passed on 24.04 and 26.04 | da76d2bf, aca1cf52, eae05eb9, e1937d3c ... 37bc9034 |
| Page fixes (answers heredoc; follow-up 1 into script change 5 with the admin-name refusal; node step 1 guard over all of nodes/) | committed in the wiki, locally | wiki 950df86, d31f4b9, 3858969 |
| One compile showing what two statements for one node do | done in D (section 2), page corrected | wiki 93ea090 |

- **#51 (puppet_backup):**
  - Before: 20261224T115036Z / 114756Z.
  - After: 20261224T123123Z (24.04) and platforms/ubuntu2604 20261224T123305Z, both ALL_PASS.
  - Two authoring corrections to the new check, each in its own run:
    1. The archive name stops at the minute, so a second archive in the same minute overwrote an earlier 0644 file. The
       check now waits for a minute with no archive.
    2. The deletion check then saw two dated archives. The checks were reordered.
  - Reviews:
    - Phase 1: two records FAILs (20261224T124318Z escaped pipes in the row; 125121Z notes inside the check ids), then
      PASS 130003Z.
    - Phase 3: PASS on 26.04 130851Z and on 24.04 131630Z.
- **Ruled additions #2 and #3.**
  - Off, the catalog is IDENTICAL to the one before (diagnosis/ruled_additions/rsyslog_client.64c550e4.txt,
    rsyslog_server.9cd952ef.txt). Row #1's off-proof was compared again at 776ef7c1.
  - On, the client passed 20261224T171145Z (24.04, its rhel variant included) and 26.04 170208Z. The server passed
    150601Z and 26.04 165449Z.
  - Every review is PASS: Phase 1, then Phase 3 on 26.04 and on 24.04, for both classes.
  - The proof tool counted "a required parameter unset on both sides" as a difference. Fixed and tested (64c550e4).
- **Errors of mine on the way, kept as records:**
  - A zsh loop passed `--platform ubuntu2604` as one word, so rsyslog_server 20261224T151303Z is a second 24.04 run.
  - rsyslog_client 165134Z is ENVIRONMENT_FAILED on the uplink's DNS. Both 26.04 runs were redone.
- **The apt cache served corrupt InRelease files** (noble-updates, noble-security: BADSIG). Three before-runs of #51
  failed on them (110506Z, 111209Z, 113325Z, ENVIRONMENT_FAILED). The files were moved aside to /var/tmp on
  p8lab-cache2, not deleted, and every InRelease the lab uses then verified Good. Proposal (not done): the cache path
  of revert_node.sh checks InRelease signatures and names the bad entry.
- **Open for HQ from C** (raised in the stop report, now ruled in HQ 2026-12-24 (2) 2 and 3; nothing more to ask):
  - The ' refusal in hashman_company and hashman_mailfrom stays, said in the answers block's comment. The template fix
    is on the clean-up list.
  - filesystem_base as rsyslog_client's required base comes after E.

## 2. D: the paste-only rehearsal

Machines:
- the master p8lab-inst2604 (26.04, puppet.example.com);
- the node p8lab-inst2404 (24.04, node1, project `rehearsal`), which also stood in for "your computer".

A delegated rehearsal ran the master page and node step 1. I ran the rest from node step 2's interruption on, pasting the
page's blocks unchanged apart from the values. Where a step needs a second terminal while the first waits, the lab lock
allows one terminal at a time. Each time, the page's own interrupted-wait path was used: Ctrl-C, then step 3, then step
2 again.

| page / step | UTC | result |
|---|---|---|
| Master: answers + installer | 12-24 18:51:18-18:59:19 | exit 0, `Done: ... OpenVox 8 master with infra_populi ubuntu2604-confirmed-169-g37bc9034`; puppet_backup turned on from the answers |
| Master 3: `--set-password` | 18:59:45, 19:10:17-19:20:21 | **FAILED** (below) |
| Master 4: agent run, ca list, module list | 19:21:41-19:22:03 | as the page says (exit 2, `Applied catalog`, alt names, no `invalid`, the two known warnings) |
| Master 5: admin ssh login | 19:22:12 | `Permission denied (publickey)`: expected while step 3 has not passed |
| Master 6: status | 19:22:18 | `running` |
| Node 1 | 19:22:29 | the node statement, as the page says |
| Node 2 | 19:22:52-19:25:11 | the page's wait line and the request's fingerprint |
| (interruption) | 19:25 to 12-25 03:39 | the rehearsal's stand-in for Ctrl-C signalled only `sudo` and `bash`, not the process group, so the installer went on waiting (below) |
| Node 2, real Ctrl-C (SIGINT to the process group) | 03:39 | installer gone; request and key kept |
| Node 3: sign | 03:39:34 | `Successfully signed ... node1` |
| Node 2 again | 03:39:49-03:42:52 | `Keeping this node's pending certificate request ...`, `The certificate is signed.`, first run exit 2, `Done: node1 is a node of puppet.example.com ...` |
| Node 4-5 | 03:43:00-03:43:35 | reboot; `Applied catalog in 8.16 seconds`, exit 2, no `Error:` |
| Rsyslog 2-3: server block on node1, agent | 03:43:51-03:44:19 | `Firewall[201 accept rsyslog]` and `rsyslog-check.sh` (sha256 b0f8e499...) created; exit 2 |
| Rsyslog 4-5: client block in the master's node file, agent | 03:44:31-03:45:00 | `target_ip` used (the master does not resolve node1; the page's Parameters); rsyslog-gnutls, Host, 40-forward.conf, the script; exit 2 |
| Rsyslog 6 (master), tag rehearsal1 | 03:45:08 | every line `ok`, last `sent a test line tagged rehearsal1` |
| Rsyslog 7 (node1) | 03:45:11 | every line `ok`, last `the line tagged rehearsal1 is in /var/log/hosts/puppet/rsyslog-check.log` |
| Remove a node (node1) | 03:45:25 | `Certificate for node1 has been revoked`, `Cleaned files ...`; node file removed |
| Register again: step 1 | 03:45:26 | the node statement |
| Step 2 on the machine that still has its old certificate | 03:45:50-03:46:51 | the installer removed the old SSL directory (old cert dated 03:40) and asked again: new fingerprint EE:B4:..., not the old 30:EE:...; Ctrl-C at the wait: exit 130, nothing left running |
| Step 3, step 2 again, 4, 5 | 03:47:02-03:49:10 | signed; `Keeping ... pending request`, `Done: ...`; after the reboot `Applied catalog in 6.63 seconds`, exit 2 |

**Re-registering a machine that still has its old certificate works with the page as it is.** The page says "start
from step 1". The installer finds a signed certificate, which is not a pending request, so it removes the SSL directory
and asks for a new certificate.

### The two statements for one node (C item, measured here)
With a second file `nodes/rehearsal2/node1.pp` declaring `node 'node1'`:
- **The step 1 guard** (project `rehearsal3`) printed `node1 is declared already, in:` with both files, and did not
  write a third.
- **node1's agent:** `Error 500 on SERVER: Server Error: Node 'node1' is already defined (file: .../nodes/rehearsal/node1.pp,
  line: 1); cannot redefine (file: .../nodes/rehearsal2/node1.pp, line: 1) ... on node node1`, exit 1.
- **The master's own agent** failed with the same error ("on node puppet"), exit 1. **The duplicate stops every node's
  compile, not only that node's.** The page said "for that node". That sentence is corrected (wiki 93ea090).
- After the duplicate was removed: node1's run exited 2 and the master's run exited 2.

### Page defects
1. **Master page, step 3 and "If a step stops": nothing covers an interrupted `--set-password`.**
   - Hashman's `setpwint` takes its lock (`/tmp/pp_auth.lock`, a directory) before it prompts. Killed at a prompt, it
     leaves the lock behind, dated 18:59:45 here.
   - Every later `--set-password` then prints `ERROR could not acquire a lock` three times, then the installer's
     `admin1's Hashman password was not set (the entry is still expired or locked)`.
   - The page has no recovery for this, and the message points at the account, not at the lock.
2. **Master step 5 does not mention the first-connection host-key question.** It is minor.
3. **Remove a node does not say what stays.** The removed node keeps what its classes configured; here node1 kept the
   rsyslog listener. Clients that name it go on forwarding to it. This is an observation; no fix proposed until HQ
   says whether the page should say so.

### Script defects and findings
1. **util/install-puppet-master.sh `--set-password` (its setpwint loop) does not recognise a stale Hashman lock.** It
   retries three times without saying why, then blames the entry. Proposed, as a minimal fix: before the loop, if
   `/tmp/pp_auth.lock` exists and no pp_auth process runs, say so and say what to do. **What to do is HQ's to rule**:
   - Hashman keeps a copy of the database inside the lock; here it was identical to the live one.
   - Removing the lock was refused to the rehearsal by the session's permission classifier, and I have not worked
     around that.
   - **The lock is still on p8lab-inst2604**, so admin1's password is not set there and master step 5 was not
     rehearsed.
2. **Hashman (upstream code, not ours): `pp_auth.py setpwint` locks before it prompts** (dbutils `lockdb`, signals
   ignored while it holds the lock).
   - From reading the code, not tested: "Passwords do not match" exits without unlocking.
   - For the clean-up list.
3. **The first `--set-password` attempt hung.** The rehearsal typed all its input ahead of the prompt (`printf ... |
   script`). The input was echoed, then setpwint waited at `Current password` until it was killed.
   - Hypothesis: getpass discards input typed ahead of the prompt.
   - This was the harness's way of typing, not the page's. A person types after the prompt.
4. **Minor.** After node_base's ssh hardening, the laptop's OpenSSH warns on every connection that the key exchange is
   not post-quantum. The hardened sshd offers none. This is a candidate for the clean-up list.

### Not done in D
- **Master step 3** (and so step 5): the stale lock above.
- **Follow-ups 1-2:** skipped by design (no certificate, no relay). Follow-up 3 was not needed, because the answers
  turned the backup on.

### The lab ran idle for 8 hours (my error)
The delegated rehearsal stopped waiting at node step 2 at 19:25 UTC on 12-24 and handed back without a report. Its
session still held the lab lock. I did not notice until 03:37 UTC on 12-25. For those ~8 h 14 min the master,
p8lab-cache2 and both inst VMs ran with nothing happening. The laptop was on mains, and no run was harmed.
- **The rule broken:** never leave the lab running unattended.
- **The fix in how I work:**
  - A delegated lab step that waits on another terminal gets a timeout of its own.
  - When I check a delegated lab task, I also check `lab_lock.sh holder` against the task's last log time.

## 3. E (starting now, HQ 2026-12-24 (2) 1)
- **First:** revert_node.sh starts the cache VM and waits for its port, with tests, if that takes under an hour.
  Otherwise I start the cache by hand and make the change after E.
- **Then:** the RHEL sets not run (19). rsyslog_client's rhel variant already ran and was reviewed in C: 1c10244b, 24.04
  review PASS with the rhel variant. After them, extra_packages_el and docker_container under B, raising the agent-run
  limit per set where its packages cannot come from the cache, recorded per run. Last, caching_nameserver with named's
  log lines added to the check.
- **B's first measurements**, whole rsyslog_client runs on 24.04 with the rhel variant under the kept-metadata revert:
  - 20261224T151957Z took 5495.6 s;
  - 20261224T171145Z took 700.8 s.
  - The revert's own share is not recorded: the run keeps no REVERT_METRICS. The proposal to record it in the run's
    node entry stands.
- **Rulings of HQ 2026-12-24 (2) 2** (HTTPS nodes repo prompts before the long steps; the release from an answers key):
  these are installer changes, and the order of work does not place them yet. I will do them after E, through the
  usual tests, unless HQ says otherwise.
