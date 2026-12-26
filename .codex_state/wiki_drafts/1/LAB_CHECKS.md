# Batch 1: lab checks (HQ 2026-12-25 (3) item 1), 2026-12-25 23:43 to 2026-12-26 00:12 UTC
Each page ran on a fresh restore of both machines (P8LAB_INST2604_PAGES_v1 and P8LAB_INST2404_PAGES_v1). Logs are in
logs/ and the *.log files beside them, with temporary passwords masked.

| page | examples | blocks run | failed as written | page fixes | held |
|---|---|---|---|---|---|
| Hashman web configuration | logos: applied; session timeouts (900, 3600): applied; Let's Encrypt variant: compiled only (it needs an issued certificate; exit 0, 330 resources) | 6 of 7; the own-certificate block needs the reader's real files, and the page says to use the test block instead | none | the second 26.04 run changes nothing "but apt's package lists (every agent run updates them: `Exec[apt_update]`)" | none |
| User management with hashman | user1 in passwd_common (sudo): applied, logged in; user2 `infra_populi::user` with ssh_in: applied, logged in (settles README's unverified ssh_in item) | 17 of 17 | none | (a) "ends with `INFO action success ...`" becomes "shows": the last line is `INFO running ondbchange hooks ...` (3 places, also on Launching); (b) Move a user: the export prints a heading, the base64 data (with `+`, `/`, `=`) and an import hint | none |
| Launching agent runs from the puppet master using SSH | remcmd user_sudoer plus the sudo::conf rule: applied (/etc/sudoers unchanged, sudoers.d not purged; /etc/sudoers.d went 0750 -> 0550) | 8 of 8 | the run command: `bash: .../util/run-puppet-agent.sh: No such file or directory` (rc 127): the master's module (eea39107) predates the script (32b69744). Re-run on a master at main: see the re-run below | "ends with" -> "shows" (above) | none |
| Moving from puppet_infrastructure to infra_populi | none on the page | 15 of 16; the VPN gateway block was not run (node1 is not a gateway) | none | localdir: the page listed `filesystem::localdir` among what the conversion does not change, but its step 3 changes it to /opt/infra-populi (by design: the tool's docstring and test). The page now says so: set it back to keep the old path and move nothing, or keep the new one and move the data | the Puppet 5 agent step (as ruled) |

**Lab arrangements:**
- On the master: `192.168.56.36 node1.example.com node1` in /etc/hosts (the Launching page).
- node1's agent was run on node1 itself.
- On node1: a synthetic old nodes checkout and Hiera for the Moving page (the lab has no old site data). It held a
  firewall `action`, an old mysql_server, a node-named class and a user_sudoer line.
- The ssh check after locking a user used BatchMode.

**Found on the way, not page defects:**
1. **convert_consumers.py `convert` rewrote three files inside the checkout's `.git/`** (logs/HEAD,
   logs/refs/heads/master, COMMIT_EDITMSG). Its os.walk has no .git exclusion; 3 of the 9 reported changes were git
   internals, and git kept working. This is a tool bug, fixed with a test (see the commit).
2. **lab_exec.sh's detach guard (hooks/lab_ssh_guard.py) read the comment `(at most 20)` as the `at` command.** The
   values block ran without that comment, which leaves the commands the same. This is a false positive in a lab tool.
3. **A throwaway initial password reached one tool output unmasked once.** Hashman's `import` prints one before it
   replaces it with the imported one. It was removed from the logs and is not in effect.
4. On node_base nodes every agent run exits 2 (the apt update), so run-puppet-agent.sh's "no changes (exit 0)" line will
   rarely be seen.

## HQ 2026-12-26 item 2
The "If a step stops" block for `ERROR could not acquire a lock`, run as written on the rehearsal master
(P8LAB_INST2604_PAGES_v3, main at 87f48783), each case on its own fresh restore, 2026-12-26 07:05-07:07 UTC. Driver:
lockdrv.py (beside this report): `sudo pp_auth.sh setpwint admin1` under a python3 pty, held at its first prompt
(`Current password:`); nothing is ever typed. The block ran as the lab user through `bash -c`. Logs:
logs/item2_a.log, logs/item2_b.log.

**(a) A lock left behind, no Hashman command running: works as written.**
- setpwint waiting: `pgrep -af 'pp_auth[.]py'` -> `1718 pp_auth.py`; `/tmp/pp_auth.lock` present.
- `sudo pkill -KILL -f 'pp_auth[.]py'` (rc 0): setpwint exit 137, its terminal shows
  `/opt/infra-populi/bin/pp_auth.sh: line 4:  1718 Killed  /opt/infra-populi/hashman/common/pp_auth.py "$@"`.
  pgrep then finds nothing (rc 1); `/tmp/pp_auth.lock` is still there.
- **`pp_auth.sh listusers` did NOT fail:** it printed the user table (rc 0) with the stale lock in place. listusers
  never takes the lock (pp_auth.py's `listusers` case calls `listusers()` with no `lockdb()`; every other command
  does). The read-only command that shows the symptom is `pp_auth.sh printinfo admin1`: `ERROR could not acquire a
  lock` (rc 1).
- The block: prints nothing, rc 0. `ls -d /tmp/pp_auth.lock*` -> `/tmp/pp_auth.lock.stale-20261226T070550Z` (the killed
  command's database backup moves with it: it lives inside the lock directory).
- After: `printinfo admin1` -> `INFO action success for user admin1` and the details (rc 0); `listusers` rc 0; no new
  lock left.

**(b) A Hashman command running: works as written.**
- setpwint waiting at `Current password:`; `/tmp/pp_auth.lock` present.
- The block prints `1705 pp_auth.py` (rc 0) and moves nothing: `ls -d /tmp/pp_auth.lock*` -> `/tmp/pp_auth.lock`
  only.
- Ctrl-C through the driver: the terminal shows `INFO exiting on signal 2`, setpwint exits 1. Then pgrep finds nothing,
  `ls -d /tmp/pp_auth.lock*` -> `No such file or directory` (no lock left), and `printinfo admin1` succeeds.

**Page:** no fix; the block did not fail. Two observations for the page's text, not made:
- what pgrep prints is the process number and `pp_auth.py` (the process's own name), not the Hashman subcommand
  (`setpwint admin1`);
- the page's stale-lock symptom needs a command that takes the lock: `listusers` (named in the bullet above it, for
  checking names) keeps working with a stale lock, so a reader who checks with listusers sees no error.
