# HQ 2026-12-24: stop report after the interrupted full pass

HQ 2026-12-24 A. The full pass is recorded as HQ ruled; the final compile pass and the recursive_file_permissions apply
are done. Part C (the script batch) follows this report without waiting; B, D and E come after. Every number below is
measured.

## 1. The full pass, as recorded (HQ 2026-12-24)
| leg | result |
|---|---|
| 26.04 reviews | 88 of 88 PASS |
| 24.04, sets without RHEL runs | 62 of 63 PASS; docker_container **not run: link** |
| sets with RHEL runs (22) | caching_nameserver reviewed (open finding, below); extra_packages_el and 20 others **not run: link** |

- **Corrections accepted (HQ 2026-12-24).** Six sets, every one a gap in the checks; no class misbehaved:

  | set | rounds | what was missing |
  |---|---|---|
  | hashman_web | 1 | a mail race; the letsencrypt_certificate parameter |
  | openvpn_domain | 1 | WINS resolution through the hosts line |
  | sftp_only | 2 | the start directory; forwarding refused in effect |
  | user | 2 | the locked/emptykey runs' parameters and key in effect |
  | user_base | 3 (the cap) | the same, plus ignorekey, and the home/shell/group/mode in a login session |
  | filesystem_apt | 1 | a package held by the node baseline (openvox-agent), which dist-upgrade never touches |

- **Ruled findings reproduced:**
  - firewall_secure_extra's RST limit (HQ batch-11 ruling 2);
  - openvpn_server's compression (escalations/openvpn_server.behaviour.md).
- **Open finding: caching_nameserver** (escalations/caching_nameserver.behaviour.md).
  - On 24.04, local change #9's no-retry cold-resolution check got SERVFAIL for www.debian.org, while named ran `-4`.
  - The same name resolved moments later, and rhel9 resolved both names cold.
  - The cause is either the lossy uplink or an incomplete #9. It goes to the E re-run with named's log lines in the check.
- **Not run: link.**
  - docker_container: its Docker packages come over HTTPS, so the cache cannot hold them, and at about 120 KB/s they
    cannot install within the 600 s agent-run limit.
  - extra_packages_el: the RHEL revert's makecache hit the 5400 s cap.
  - The 20 RHEL sets not started: filesystem_base, filesystem_sec, filesystem_yum, hello_world_flask,
    hello_world_flask_common, nginx_base, nginx_frontend, nginx_frontend_domain, node_base, packages_base,
    postfix_smtp_node, rsyslog_base, rsyslog_client, ssh_secure, ssl_base, ssl_nginx, ssl_nginx_domain, ssl_postfix,
    sysmon_base, user_sudoer.
- **The RHEL metadata report** (HQ 2026-12-19 (2); DESIGN_DECISIONS 2026-12-23):
  - Every revert downloads the same metadata again: P8LAB_RHEL9_BASELINE_v6's cache (315 MB, refreshed 2026-12-15) is
    always past its one-day metadata_expire.
  - One refresh took 3281 s for 330 MiB.
  - With the dnf timeout at 5400 s and dnf's transfer limit loosened (minrate 1, 300 s), one of the three reverts that
    night worked; two did not.
  - HQ chose option (b) (B below).

## 2. COMPILE RESULTS (final pass; diagnosis/fleet_compile_2026-12-24.md)
Sources: infra_populi 8f48d798 (tools at 8f48d798), meaningful_puppet d542780, puppet-nodes 4e82a65. 82 machines;
lab master OpenVox 8.34.0, strict_variables on; nothing applied; master only.

| fact set | compiled | pass 12 |
|---|---|---|
| as exported (Puppet 5 agent facts) | 73 of 82 | 41 of 82 |
| without legacy facts (OpenVox 8 agent) | 76 of 82 | 44 of 82 |
| as Ubuntu 26.04 (Debian family) | 73 of 79 | 41 of 79 |

**What changed for this pass (HQ 2026-12-19 (5)):**
- Splunk placeholders: 2 lookup forms, 83 keys, per machine on the master.
- The `_config` rule (cutover row 26): 2 classes renamed, the node statements unchanged.
- recursive_file_permissions 0.6.2, as it is.
- The laptop's meaningful_puppet clone has moved since pass 12.
- The first run of this pass stopped every machine on a syntax error in a stand-in: a renamed class is declared with
  `name =>`. Fixed in 8f48d798, with a test.

**Remaining failures.** The causes are identical under all three fact sets, except row 1:

| cause | labels | owner |
|---|---|---|
| openvpn_server.pp:125 notify of a Service the openvpn module declares only under systemd | m004 m018 m038 (exported set only) | cutover row 27 (move them to the OpenVox 8 agent) |
| duplicate declaration of a package at packages_base.pp:54 (`supervisor`/`cloud-init` absent; unchanged from baseline line 51) | m063 | site, new: one node file mentions `supervisor` |
| ssl_base.pp:89 notify of a Service the machine's catalog does not manage (unchanged from baseline) | m069 | site, new: shown once the class rename let it compile further |
| node file:115 notify of an undeclared Service | m011 | site, new: same reason |
| no node statement | m046 | Salatiel |
| pg_hba_rule `address` type mismatch, meaningful_puppet postgresql_server.pp:66 | m017 | cutover row 28 |
| a site variable assigned nowhere in the copied code (node file:37) | m056 | Salatiel |

None of the remaining causes is an infra_populi regression: both infra_populi lines named are as at the baseline.

**rsyslog_client declared on the log server** (compile-only, puppet8node's facts):
- Server declared first: `Duplicate declaration: Class[Infra_populi::Rsyslog_base]` at rsyslog_client.pp:18.
- Client declared first: it compiles, with both 30-listener.conf and 40-forward.conf in one catalog. The listener's
  imtcp input has no ruleset of its own, so received messages run the default ruleset's forward and `stop`. If the
  target is the server itself, that is an endless loop.
- Page warning, for the C batch: never declare rsyslog_client on the log server. Its own logs already land under
  `<log_root>/hosts/<its hostname>/`.

**recursive_file_permissions 0.6.2, one lab apply** (puppet8node, OpenVox 8.24.2):
- The module is a pure-Puppet defined type (an `exec` of find/chmod/chown guarded by `onlyif`), with no Ruby type or
  provider. Only its metadata says Puppet < 8.
- The test tree started with directories 0777 and files 0666, owned by nobody. The apply used the parameters production
  uses: file_mode 0640, dir_mode 0750, owner root.
  - First apply: exit 2; every directory 750 root, every file 640 root; 0 warnings, 0 errors.
  - Second apply: exit 0 (idempotent).
- It also compiles in the fleet compile (m033, m052). The node was restored and powered off afterwards.
- No replacement proposed; the choice is in FOR SALATIEL.

## 3. FOR SALATIEL
1. **m046:** no node file names this machine. Is it retired, or is its statement elsewhere?
2. **m056:** a node file reads a site variable that the copied code never assigns. Does it come from the passwd/ layer
   (never read here), or from somewhere else?
3. **m063 (new):** its node file mentions the package `supervisor`, which packages_base removes (unchanged since the
   baseline). Which should win: the node's package, or packages_base's removal?
4. **m069 and m011 (new):** each notifies a service its catalog does not declare. m069 does it through ssl_base, and
   m011 at its node file line 115. Shown now that the `_config` rename lets them compile further. Is the service
   managed elsewhere, or should the notify go?
5. **recursive_file_permissions:** 0.6.2 works on OpenVox 8 as it is. Should the site keep it pinned at 0.6.2 (with its
   `< 8` metadata waived), or vendor its one defined type into meaningful_puppet?
6. **meaningful_puppet:** the laptop's clone is now at d542780 (2026-12-17), and the stale-clone failures are gone.
   Please confirm d542780 is what production runs.

## 4. Part C items (HQ 2026-12-19 part C and (4)), for the batch that follows this report
**Script changes 1-5: proposed names.** HQ reviews the names here; a rename is cheap.
1. rsyslog-check.sh: its hints say `sudo bash rsyslog-check.sh ...`. No option.
2. The rsyslog classes install rsyslog-check.sh. This is a ruled addition, so it must be opt-in, with the catalog
   identical when it is off (rules/ruled_additions.md; corrected 2026-12-24 from "no new class parameter"):
   - rsyslog_client and rsyslog_server each get `Boolean $install_check_script = false`;
   - when it is true they install `<bindir>/rsyslog-check.sh`, root 0755, from the module's single copy of the
     script;
   - the page sets it and calls `sudo /opt/infra-populi/bin/rsyslog-check.sh --tag ...` instead of downloading the
     script.
3. The installer enables hashman_web and puppet_backup:
   - answers key `enable` (space-separated class names; accepted: `hashman_web`, `puppet_backup`);
   - on an installed master, `install-puppet-master.sh --enable hashman_web|puppet_backup`, in the style of `--relay`.
     It uncomments the class's include in the master's node file and runs the agent.
   - hashman_web is refused until its certificate is in `extra_files/ssl` (the installer says which file is missing).
4. `install-puppet-master.sh --set-password [USER]` (USER defaults to the first administrator):
   - sets the Hashman password interactively, as master step 3 does by hand today;
   - deletes the temporary password file once the change succeeds;
   - refuses without a terminal.
5. The installer writes the first administrator into passwd_common when it writes that class (no option). Master
   follow-up 1 leaves the page; what remains of it refuses an empty admin name.

**Proposals (no change before HQ rules):**
- **An HTTPS nodes repository that asks for credentials.** Code reading, util/install-puppet-master.sh at HEAD, lines
  740-757:
  - Today the clone (`runuser -u deployment -- git clone URL`) leaves git's prompt on the terminal, unannounced. Without
    a terminal it fails with "Cloning ... failed (see log)", and the deploy-key hint only applies to SSH URLs.
  - Nothing stores the credential. But a nodes_repo with `user:token@` embedded would land in the answers file, the log
    and `.git/config`.
  - Proposal:
    - refuse a nodes_repo that carries credentials;
    - for https, announce "git asks for the user and token of <host>; they are not stored", and clone with
      `-c credential.helper=` on the terminal;
    - without a terminal, stop with a clear error naming the interactive run;
    - the page shows the deployment user's pull command, which asks every time.
  - Rule: such a credential is never read from a file and never stored.
- **No `--ref`:**
  - Today only release tags are looked at. With releases as branches (release-X.Y.Z), the installer finds "no release
    tag yet" and deploys main.
  - Proposal: no default guess, since the highest release-* branch may be unreleased. A first install without --ref stops
    and lists the release-* branches. A re-run without --ref leaves the checkout where it is, as today.
- **`--ref` naming the same branch on an existing checkout:**
  - It does fetch, checkout, then `merge --ff-only origin/REF`, so yes, it moves to the branch's newest commit.
  - It stops with an error when it cannot fast-forward.
- **puppet_backup's policy-B fix** (HQ (4) answer 3):
  - Design (corrected 2026-12-24): the shared backup define declares the directory through stdlib's `ensure_resource`
    at 0755. A second declaration at 0700 would fail as a duplicate, not defer to the first one as first written here.
    So puppet_backup overrides its own two resources through collectors:
    - `File <| title == $backdir |> { mode => '0700' }`;
    - its cron's command runs under `umask 077`, so new archives are 0600.
    Neither the define nor any other backup changes.
  - BEFORE check (fails on today's code): after a run, `nobody` cannot list the directory or read the new archive (tested
    by running as nobody, never `/usr/bin/test` on 26.04); the directory is 0700 and the archive 0600.
  - AFTER: the same check passes; root's restore (the existing a-run-writes-a-restorable-gzip-tar) still works; an
    archive left at 0644 from before is unreachable through the 0700 directory.
  - The set changes, so author and reviewer runs follow on both platforms.

**Other part C items:**
- **The four verdicts recorded before 3bfcafed** (dns_client, filesystem_base_desktop, firewall_addon_hosting,
  nginx_static_domain on 24.04) are unaffected by the nodes.yml fix.
  - `os_branches.py coverage` gives identical output with nodes.yml from 3bfcafed^ and at HEAD (0, 0, 0 and 2 OS arms).
  - Control: node_base differs in exactly its line-157 arm. Measured 2026-12-19.
- **The rehearsal after the batch (D)** will register again a node that still has its old certificate under
  `/var/lib/puppet/ssl`.

## 5. The lab and the tools (proposals, after B and C)
- **B, ordered:** the revert keeps the snapshot's metadata (makecache with the expiry off).
  - The baseline's metadata is dated 2026-12-15 (BaseOS revision 1797332471, AppStream 1797333509). The rule and the
    date will be recorded with the change.
  - A set whose packages cannot come from a cache gets a raised agent-run limit, recorded per run.
- **The apt cache VM and the idle watcher:** lab_idle_down.sh's `lab_power.sh down` stops p8lab-cache2, and a revert
  does not start it again, so reverts went direct on the slow link. During the pass the cache was started by hand
  before each review. Proposal: revert_node.sh starts stopped service VMs and waits for the cache port, with fake-lab
  tests.
- **Warming the cache before heavy sets:** filesystem_apt needed a download-only `dist-upgrade` first (24.04: 122
  packages, 259 MiB, 1159 s; 26.04: 345 MB). Proposal: a documented warm-up step for sets whose actions download.
- **variant_params.py:** it misses parameters read through `scope['...']` (postfix_smtp_base) and parameters consumed by
  a conditional declaration (rsyslog_server). Each reviewer showed them in effect from the checks. Proposal: teach the
  tool both forms, with tests.
- **A wrapper's correction should trigger its base class's coverage review:** user_base's three rounds mirrored the
  wrapper user's two.
- **Set texts, to change after the stop.** Each change makes its set "changed", so author and reviewer runs follow on
  both platforms:
  - nginx_base: the default 768 should be nginx's 512;
  - rsyslog_server: the apparmor check's "reloaded";
  - sync: "nobody";
  - user_kde_lock_screen: the grace row should name 30 s;
  - firewall_secure: the held-connections action's 150 s timeout;
  - mount_shares_desktop: the peer's 120 s install margin.
- **A Hiera variant per run (capability):** it would lift hashman_web's two uncovered rows (default logos, session
  expiry).
- **spot** shows the default platform's NODE_ADDR on 26.04. This is display only; the runs render correctly.

## 6. Next
- C (the script batch, page fixes, the puppet_backup fix and the rsyslog-check.sh addition through the gate on both
  platforms).
- B (the RHEL revert's metadata).
- D (the paste-only rehearsal), then stop for HQ.
- E (the unrun sets, docker_container under B, caching_nameserver with named's log lines) in lab time left over.
