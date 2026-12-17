# HQ 2026-12-15 (5): report, stopped for HQ on a Phase 1 FAIL (rsyslog_server)
Every number is measured or copied from a result file. The lab is down. Nothing was pushed to the wiki.

## Why it stopped early
rsyslog_server's Phase 1 review FAILed. The two opt-in parameters HQ ruled (item 8) match the ruling exactly, but the
reviewer rubric has no form for an HQ-ruled interface addition: it admits only upstream defects and policy-B rows
(escalations/rsyslog_server.ruled-interface-addition.md, three options, option 1 recommended). Under batch-12 ruling 5
a Phase 1 FAIL stops everything. Not done because of the stop:
- the master rehearsal's pass 3, the clean pass, after pass 2's minor fixes;
- 11 of the 14 changed sets' re-runs (item 7);
- rsyslog_server's Phase 3 reviews, and the check script's lab measurement.

## 1. The compile run (item 2)
Run as authorised: the master only (`lab_power.sh up --master-only`, new), `fleet_compile_bundle.sh` on Salatiel's
bundle, then `fleet_compile.sh`. The bundle and labels.tsv were never read on the laptop.
- **Five passes.** Each pass installed the bundle, compiled 82 machines under three fact sets and removed everything.
  Every removal was checked, and every pass printed `REMOVED: ... verified absent`. Passes 1-4 found faults of the
  run, not the fleet; diagnosis/fleet_compile_2026-12-15.md lists them.
- **The environment:**
  - infra_populi at HEAD; meaningful_puppet; puppet-nodes' 38 node files by the existing filter, plus common.pp.
  - common.pp holds 40 of the 41 site variables the node files read. Its 4 secret-looking values were replaced leaf by
    leaf.
  - Stand-ins: 9 passwd-layer classes, 15 Hashman variables, 1 generated meaningful_puppet file.
- **COMPILE RESULTS (pass 5):**
  - **28 of 82 machines compile, the same 28 under all three fact sets.** Those are: as exported (Puppet 5 facts), without
    legacy facts, and as Ubuntu 26.04 (79 Debian-family machines; 3 RedHat are not applicable).
  - No machine compiles under one fact set and fails under another. Legacy facts and the 26.04 rewrite change nothing
    for the 28 that compile. The 54 that fail stop at the same first error in every set.
  - Compiled catalogs hold 74 to 295 resources. 21 infra_populi classes appear; firewall_secure and packages_base are
    in all 28.

  The 54 failures by first cause:

  | cause | machines | what it means |
  |---|---|---|
  | `firewall` with `action` (unknown parameter) | 34 first, 35 in all | node files still write `action =>`; puppetlabs-firewall 8 knows only `jump`. convert_consumers.py does not translate it. **A cutover item**: a conversion rule is proposed below |
  | no node statement | 7 | machines that check in but match no node statement in the filtered files (they may be in deleted/, tests/ or passwd/) |
  | `postgresql::globals` (unknown class, meaningful_puppet's postgresql_server.pp:42) | 6 | puppetlabs-postgresql is not in the lab's Puppetfile |
  | `require => User[...]` not found (node file:66) | 2 | users are declared in the passwd/ layer, which is never read: the stand-ins' limit, not judged here |
  | `vcsrepo`, `recursive_file_permissions` (unknown types) | 1 + 1 | modules missing from the Puppetfile |
  | `meaningful_puppet::log_scanner` has no parameter `hour` | 1 | the site's own code: a node file passes a parameter its class lacks |
  | an unknown class (one of no known module; one named like its machine) | 1 + 1 | site classes outside the filtered files |
- **Production modules not on the lab master:** 13 of production's 34 (the list is in the record): archive,
  boolean, certregen, gitlab, posix_acl, postgresql, powershell, pwshlib, rabbitmq, reboot, recursive_file_permissions,
  translate, vcsrepo. The compile names only 3 of them (postgresql, vcsrepo, recursive_file_permissions).
- **Proposed for HQ:**
  - (a) A conversion rule `action =>` -> `jump =>` inside `firewall { }` bodies, in convert_consumers.py, with its cutover
    row. It is the same translation the module's own classes had.
  - (b) Each missing module's OpenVox 8 version, chosen under the module rules, then a second compile.

## 2. Items 1 and 3 to 7
- **Item 1:** the inventory points at P8NODE_BASELINE_GREEN_v7. The clean-node inventory is refreshed.
- **Item 3:** prod_compile_export.sh hands the directories it creates to the caller. A test covers it.
- **Item 4, local change #49, filesystem_base:**
  - The form without a release condition, `links => follow`, did not pass. Puppet replaces the link with a regular
    file, measured.
  - The fallback: on Ubuntu 24.04 and later the setting goes to /etc/locale.conf, and /etc/default/locale is systemd's
    link.
  - Before: after a real reboot, `LC_ALL=` empty and 1 change in the first run, on 24.04 and on 26.04. After: ALL_PASS
    on both.
  - Reviews: Phase 1 PASS; Phase 3 PASS on both platforms, after one coverage correction (the RHEL branch).
  - Cutover row 24 records it as a defect production has today.
- **Item 5, local change #50, mariadb_server:**
  - The class writes its own AppArmor rule for a moved data directory. It passed in the first round.
  - The 26.04 datadir variant is ALL_PASS, and so is 24.04. Phase 1 PASS (after a records FAIL on the after cell's
    order); Phase 3 PASS on both platforms.
  - The 26.04 review first could not record its verdict. Fixed in os_branches.py (64c797b0): an exec's `unless =>` was
    read as a branch, and an OS-and-parameter condition was left undecided.
- **Item 6:** the export tests already skip when the agent's Ruby is absent.
- **Item 7:**
  - filesystem_base: done (item 4).
  - mariadb_server on 26.04: done (item 5).
  - dns_client: ALL_PASS.
  - packages_base: FINDINGS, only the known RHEL 9 dnf-automatic finding, as before.
  - **Not run** (the stop): filesystem_base_desktop, firewall_addon_hosting, nginx_static_domain, node_base,
    puppet_boot_run, rsyslog_client, ssl_nginx, ssl_postfix, sysmon_base, user_desktop, user_desktop_sudoer.

## 3. Leg 2
### The master installer: the rehearsal's passes
util/install-puppet-master.sh was drafted by a subagent from the proposal: the repository-root Puppetfile (the lab's 27
pins) and util/master/common.yaml.template (every Hiera key the module looks up without a default). Two decisions of the
draft, kept:
- The Forge modules go to /etc/puppetlabs/code/modules, apart from the infra_populi checkout, so r10k never purges
  the module. The lab's own layout lets it.
- r10k is pinned at 5.0.3.

Each pass: a fresh agent given only the page, the script and the lab's access rules built a master on a stock 26.04 cloud
image and registered a stock 24.04 node with the node installer.

| pass | outcome | defects found (all fixed) |
|---|---|---|
| 1 | master built on its 4th run; node signed by hand, first run clean | **apt-daily restarted every ~20 s by apt's udev rule (a VM's virtual battery)**: 3 runs failed on apt's lock. Both installers now mask the jobs (`--runtime`) for their whole run. Also: only 15 error lines shown; rust-coreutils' `install` cannot copy /dev/stdin over an existing file (the answers were never updated); `--show-common-yaml` failed with a downloaded script; the node installer wiped a pending request on a rerun; 4 page gaps (firewall whitelist, the deployment user's commands, a wrong link, the locale sentence) |
| 2 | **master built on its first run**, node signed (through the page's rerun path), both first runs clean, reboot check clean | the CA lacked `puppet.DOMAIN` (`ca setup` took only the certname and the FQDN, the certname twice); `--help` listed no answer keys; minor page gaps (optional keys, the stale temporary-password file, the module-list warnings, `Exec[apt_update]` on the master) |
| 3 | not run (the stop) | — |

From the first master run to a clean node: 32 min 52 s in pass 1. In pass 2 the master installer took 9 min 28 s and
the node's run after signing took 3 min 07 s.

Open questions from the draft, for HQ:
- Should the installer put the first administrator into passwd_common? Today it creates it empty.
- After the first run, ssh and scp are restricted commands, so `deployment` cannot pull a nodes repository over SSH.
  What does production do?
- puppet_backup is left commented out: by reading, its archives of /etc/puppetlabs would be world-readable.
- Hashman runs in test mode (`testenv 'True'`) until `--relay`.
- Which tag form will releases use?
- Is `--ref NEWTAG` the update procedure?

The rehearsal noted that the lab's SSH guard refused a read-only command naming manifests/nodes on the rehearsal
master, while the page's own write through the `/home/deployment/nodes` link passed. Whether the guard should cover a
rehearsal master is HQ's call.

### rsyslog
- **util/rsyslog-check.sh:**
  - On a client it checks the service, the TLS files and their CA, the session and a TLS handshake with the server,
    then sends a tagged line.
  - On the server: the listener, the host tree, `--find TAG`, `--self-test`.
  - Static tests only. Its lab measurement was lost: the runner powers its nodes off at the end of a run. It is not
    redone (the stop).
- **rsyslog_server's two parameters:**
  - In place, GREEN and recorded. ALL_PASS on 24.04 and 26.04, after three authoring corrections:
    - the external's place in the catalog, twice;
    - the log root's directory.
  - The apparmor variant measured that rsyslog runs as `syslog` and cannot create a log root in a root-owned
    directory. That is the operator's step: the page names it, and a node fixture stands for it.
  - The Phase 1 FAIL above.

### The drafts (local wiki commits only)
In ~/work/infra_populi.wiki:
- Puppet-Master-Configuration.md: new, after passes 1-2.
- Node-Configuration.md: corrected after the passes (the deployment user's commands, the rerun path, the locale
  sentence gone).
- Rsyslog-Centralized-Logging.md: new, with the two parameters and the check script; it waits on the rsyslog_server
  ruling.

## 4. For HQ
1. The review form for HQ-ruled class changes (escalation above).
2. The `action` -> `jump` conversion rule for the node files, and the missing modules' versions (section 1).
3. The draft's open questions (section 3).
4. Whether to resume where this stopped: rehearsal pass 3, the 11 re-runs, then the full pass.
