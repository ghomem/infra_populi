# The Ubuntu 26.04 pass — plan for HQ review (2026-12-01)

Status: a plan only (Salatiel's Phase 1 approval, 2026-12-01, item 3). Nothing in it has been started. The lab stayed
down while it was written. Every figure below was measured on 2026-12-01 from the laptop, or comes from a recorded
file; where nothing was measured, the plan says so and names the step that measures it.

## 1. What 26.04 is today (measured 2026-12-01)

- **Release:** 26.04.1 LTS.
  - changelogs.ubuntu.com/meta-release-lts lists `resolute` with `Supported: 1`, so `do-release-upgrade` offers
    24.04 → 26.04.
  - The kernel is linux-generic 7.0.0-44.44, and Python is 3.14.3.
- **Base-system choices a fresh install makes:** from the server ISO's package manifest
  (`ubuntu-26.04.1-live-server-amd64.manifest`, 728 packages).
  - Time sync is chrony 4.8, with no systemd-timesyncd. `ubuntu-minimal` depends on `chrony | time-daemon`.
  - Coreutils come from Rust: `coreutils-from-uutils`, with rust-coreutils 0.8.0 beside gnu-coreutils.
  - Both `sudo` 1.9.17 and `sudo-rs` 0.2.13 are installed; `ubuntu-minimal` depends on both.
  - Both dracut 110 and initramfs-tools are present.
  - OpenSSH is 10.2p1 and cloud-init is 26.1.
- **Canonical's archive is unreachable from this uplink.**
  - At 15:05-15:11Z, archive.ubuntu.com answered on none of its nine IPv4 addresses (port 80, 12 s connect limit).
    security.ubuntu.com's first address did not answer either.
  - releases.ubuntu.com, cdimage.ubuntu.com, mirrors.edge.kernel.org and ftp.halifax.rwth-aachen.de did answer.
  - No VPN or tunnel interface was up.
  - This is the condition of escalations/lab-uplink-2026-11-19.md: a node revert's apt refresh, and
    do-release-upgrade's UpgradeTool (an archive.ubuntu.com URL), fail while it lasts.
- **The uplink's rate:** the Wi-Fi link "Mar Azul" (not metered). Eight index downloads from mirrors.edge.kernel.org
  measured 99,279-1,201,328 B/s; the two largest (15.0 MB and 16.0 MB) measured 1,144,791 and 1,201,328 B/s. These
  are a sample, not a forecast of a multi-GB download.

## 2. The toolchain change: one recorded change, with a canary

**Why the lab must move.** The lab runs openvox-agent 8.24.2 and openvox-server 8.11.0, and neither exists for 26.04.

| apt.voxpupuli.org, openvox8 (Release dated 2026-11-20) | ubuntu24.04 | ubuntu26.04 |
|---|---|---|
| openvox-agent | 8.11.0 … 8.34.0 | 8.25.0 … 8.34.0 |
| openvox-server | 8.8.0 … 8.18.0 | 8.13.0 … 8.18.0 |
| openvoxdb | 8.9.0 … 8.18.1 | 8.13.0 … 8.18.1 |

openvox-agent 8.34.0 also exists for el9 (yum.voxpupuli.org openvox8/el/9).

- openvox-server 8.18.0 depends on openvox-agent ≥ 8.32.0 on the same machine.
- openvox-server 8.13.0, the earliest built for 26.04, depends on openvox-agent ≥ 8.26.2.

**Recommendation:** openvox-server 8.18.0 with openvox-agent 8.34.0, the current release on all three platforms.
- One version then serves the 24.04 master, the 26.04 nodes and the RHEL node.
- The alternative is the smallest step that supports 26.04: server 8.13.0 with agent 8.26.2. It would need a second
  move later.
- **Decision for HQ, with Salatiel:** the lab's version should be the one production's cutover will install.

**The change, as one record:**
1. Snapshot the master offline first (`snapshot_master.sh P8MASTER_PRE_OPENVOX_8_18`).
2. On the master, install openvox-server 8.18.0 and openvox-agent 8.34.0 from the openvox8 repo, pinned.
3. Restart puppetserver. Check that 8140 is up and that `puppet module list` shows nothing `invalid`.
4. Leave the 24.04 nodes' agents at 8.24.2, and the RHEL node's agent at its held 8.24.2. An older agent against a
   newer server is supported, and their baselines stay unchanged.
5. The 26.04 nodes are born with agent 8.34.0.

The record is a DESIGN_DECISIONS entry, nodes.yml (the puppetserver kind's own server version), and the `Fact:` line on
the lab versions.

**Canary.** The 24.04 pass is the reference. A FAIL stops the plan and is escalated with its evidence; there is no
automatic rollback.
1. `composite_compile.py --defaults`: every standing composite must match `compile/composites.txt`.
2. `test_class.sh --compile-only` of all 90 classes, compared with the same compile under 8.11.0 just before the
   change. The difference is reported, not judged by me.
3. Phase 3 author and reviewer runs of four sets:
   - node_base, the largest closure;
   - ssh_secure, a pilot;
   - hashman_base, which runs on the puppetserver kind and its second server;
   - one RedHat-variant class, rsyslog_client.
   Each must read PASS.

## 3. The 26.04 nodes

**Which kinds.** By the plan's node column and the sets' peers (approval report), 26.04 clones are needed for four
kinds:

| kind | its sets |
|---|---|
| ubuntu (server) | 72, of which 17 have the ubuntu2 peer and 1 has the dc peer |
| kubuntu | 5, plus hashman_base's desktop client |
| gnome | 3 |
| puppetserver | 4 |

The peers (ubuntu2, dc) stay on 24.04 in this pass. A 26.04 node talking to a 24.04 peer is what the fleet will see
during its own upgrade.

**Recommendation: upgrade clones of the 24.04 baselines.**
1. Clone with `lab_vm.sh clone`; the source is never modified.
2. Over lab_exec, run `do-release-upgrade -f DistUpgradeViewNonInteractive`, reboot, and install agent 8.34.0.
3. Take the baseline snapshot.

The reasons:
- **It uses the tools the lab has.**
  - lab_vm.sh clones, modifies and starts, but cannot create a VM from an ISO. Raw mutating VBoxManage is denied.
  - A fresh install would need a new `create` verb in lab_vm.sh (a tool change with tests), or Salatiel building the
    VM by hand.
- **It is the company laptops' path.** An in-place upgrade keeps an ecryptfs home; a fresh install does not. The
  desktop kinds should be upgrades for that reason alone.
- **The download goes through the lab's apt cache** (p8lab-cache2), so the four clones fetch each package once.

The server clone then gets the base-system choices a fresh install makes, as listed in section 1: chrony,
coreutils-from-uutils and sudo-rs. An upgrade keeps systemd-timesyncd and may keep GNU coreutils. The remaining
difference between `dpkg -l` on the clone and the server ISO's manifest is recorded with the baseline.

**Decision for HQ:** if production's new servers start from a fresh 26.04 image (e.g. at Hetzner), a fresh-install
server node is the faithful one. I would then add the `create` verb first, and the server kind becomes a fresh install.

**Download sizes.**

| path | size | how known |
|---|---:|---|
| fresh install, server ISO (ubuntu-26.04.1-live-server-amd64.iso) | 2,927,861,760 B | Content-Length, measured |
| fresh install, Kubuntu ISO (kubuntu-26.04.1-desktop-amd64.iso) | 5,072,990,208 B | Content-Length, measured |
| fresh install, Ubuntu desktop ISO for the gnome kind (ubuntu-26.04.1-desktop-amd64.iso) | 6,482,409,472 B | Content-Length, measured |
| upgrade of a clone | — | not measured yet |

The upgrade's download size is not known before the first clone's upgrade:
- do-release-upgrade prints the total ("… MB will be downloaded") before it asks to continue.
- The first clone, the server, records that figure and the measured time.
- The desktop clones' figures are recorded the same way.
- At the sampled rates in section 1, I give no time for any of these.

**Prerequisite: a mirror that answers.**
- While Canonical's archive is unreachable, the upgrade and every revert's apt refresh fail.
- **Decision for HQ:** point the apt cache's upstream at a mirror that answered today (mirrors.edge.kernel.org), as a
  recorded lab change, or wait for Canonical's archive.

**Checks on each new baseline before any class runs:**
- `modinfo ecryptfs` on the 7.0 kernel. ecryptfs-utils 111-8build2 is in 26.04's universe, as it was in 24.04's.
  Upstream proposed phasing the kernel module out in February 2026.
- The agent's run against the master.
- Clock sync under the hyperv paravirt provider.
- The host-only address, the node inventory refresh, and pregate's prerequisite probe.

## 4. Hashman's `crypt` fix

**The defect.** Python 3.13 removed the `crypt` module (PEP 594), and 26.04 ships Python 3.14.3.
- Three templates import it: `templates/hashman/pp_auth.py.erb:10`, `libhashman/dbutils.py.erb:7` and
  `libhashman/interface.py.erb:7`.
- dbutils.py.erb:199 and :589, and interface.py.erb:115 (mk_info's hash) call `crypt.crypt(password, '$6$…$')`.
- On 26.04, hashman_base's CLI, the generator and anything importing libhashman stop at `ModuleNotFoundError`. That
  covers hashman_base, hashman_web and user_lock.
- No other template or file imports a module removed in Python 3.12-3.14 (grep of templates/ and files/).

**The fix (recommended):**
- Each of the three imports becomes:
  ```python
  try:
      import crypt
  except ModuleNotFoundError:  # Python 3.13+: the same module, packaged as crypt_r
      import crypt_r as crypt
  ```
- hashman_base installs `python3-crypt-r` (26.04 universe, 3.13.1-2build2, which depends on python3 ≥ 3.14 and
  < 3.15) where the OS ships it. The guard is `versioncmp($facts['os']['release']['major'], '26.04') >= 0` on Ubuntu.
- crypt_r is the 3.12 module renamed, over the same libcrypt. The `$6$` hashes Hashman writes stay the same.
- On 24.04, `import crypt` still succeeds and nothing changes.

**Alternatives, not recommended:**
- `python3-legacycrypt` (0.3-4) is a reimplementation, not libcrypt.
- An `openssl passwd -6` subprocess changes more code.

**Evidence, by policy B's shape:**
1. **Before:** a hashman_base check on the 26.04 puppetserver clone runs the CLI. It fails on the import.
2. **After:** the same check passes. The hash Hashman writes matches `openssl passwd -6` of the test password, with the
   existing mismatch control.
3. **On 24.04:** hashman_base, hashman_web and user_lock are re-run there unchanged and still pass.
4. **Record:** a local_changes.md row and a reviewer pass.

**Decision for HQ:** policy B's target release is Ubuntu 24.04 (HQ 2026-11-18). This fix, and those in section 5,
need policy B extended to 26.04. The condition would be that a change keeps the 24.04 behaviour, proven by a 24.04
re-run.

## 5. Classes expected to differ

From comparing 26.04 with 24.04 (main and universe, release + updates, amd64; mirrors.edge.kernel.org, 2026-12-01) and
reading the manifests. "Expected" means a reason in the code or the archive, not an observation. The runs decide.

**Fails as written (a fix is needed):**

| class (sets that include it) | reason | evidence |
|---|---|---|
| filesystem_apt (node_base) | `if $major_release == '24.04'` picks `openscap-scanner`; any other release gets `libopenscap8`, which 26.04 does not have (openscap-scanner 1.4.3 is there) | manifests/filesystem_apt.pp:121-128; the lab's node_base run installs Package[openscap-scanner] |
| openvpn_domain | its dependency list installs `ntpdate`, which 26.04 does not have (`ntpsec-ntpdate` 1.2.3 is) | manifests/openvpn_domain.pp:14 |
| hashman_base, hashman_web, user_lock | `import crypt` (section 4) | the three templates |
| postfix_smtp_base | Dovecot 2.3.21 → 2.4.2. The class ships Dovecot configuration (10-master.conf, 10-auth.conf), and 2.4's configuration format differs from 2.3's. To be confirmed by the run | archive versions; the templates |

**Expected to behave differently; the checks decide:**

| class | change in 26.04 |
|---|---|
| mysql_server, mysql_db | MySQL 8.0.46 → 8.4.13 (mysql_native_password no longer loaded by default). puppetlabs-mysql 17.3.0 declares Ubuntu up to 22.04 |
| mariadb_server | MariaDB 10.11 → 11.8 (`libmariadb3` is still the client package, so the class's branch holds) |
| node_base (time sync) | ntpsec conflicts with chrony (both provide time-daemon). On a fresh-install base, applying node_base removes chrony; on 24.04 it removed systemd-timesyncd. The checks on ntpsec should hold, but the run-1 events differ |
| ssh_secure, node_base | OpenSSH 9.6 → 10.2 (sshd split into sshd-session and sshd-auth; DSA removed). The class's ≥ 9.2 idle-timeout branch applies as on 24.04 |
| letsencrypt_base | local change #28's virtual environment pins certbot and certbot-dns-hetzner 3.0.0 under Python 3.12. Each pin must install under 3.14 |
| user_sudoer, user_desktop_sudoer, user_base, filesystem_sec | sudo-rs is the base system's `sudo` on a fresh install. Every check that runs sudo with the password exercises it |
| user_base, hashman_base, user_desktop, user_desktop_sudoer (ecryptfs variants) | the ecryptfs kernel module on 7.0 (section 3) |
| user_kde_lock_screen, user_desktop, user_desktop_sudoer, linux_policies_user, openvpn_set_vpn_passwd_file | Plasma 5.27 → 6.6 (kde-config-screenlocker 6.6.5) |
| node_base_desktop, mount_shares_desktop, openvpn_nm_connection | GNOME 46 → 50 |
| openvpn_server, network_vpn | OpenVPN 2.6.19 → 2.7.0; compression (the known, accepted finding) is to be re-observed |

**Modules.** Of the 27 pinned modules, only puppet-chrony 6.0.0 declares Ubuntu 26.04 (Forge metadata, 2026-12-01).
The 24.04 pass ran several modules that did not declare 24.04 (puppetlabs-mysql 17.3.0, saz-ssh 13.1.0,
puppetlabs-docker 10.4.1). A declaration is a lead, and the runs are the evidence. No module change is planned unless a
run demands one.

**The rest of the 90 classes:** no reason found. They re-run like the others.

**RHEL:** not affected by 26.04, only by the toolchain change (the canary's RedHat set).

## 6. Run order and lab time

1. **HQ rulings on this plan:**
   - the version;
   - the node build;
   - the mirror;
   - policy B for 26.04;
   - peers on 24.04.
2. **The toolchain change and its canary (section 2).** A canary FAIL stops the plan.
3. **Tool changes, each with tests and the full suite:**
   - nodes.yml gets the four 26.04 kinds as `planned`.
   - The runner and the reviewer run a set on another node kind, keeping the 24.04 results apart, so a class has a
     behaviour state per release.
   - `--compile-only --facts` gets a 26.04 fact set.
   - The approval report gets a 26.04 column.
4. **Compile-only of all 90 classes with 26.04 facts,** no node needed. This catches compile-time differences before
   any build.
5. **The server clone:**
   - build it;
   - record the upgrade download and time;
   - align its base system;
   - take its baseline;
   - run the baseline checks;
   - canary: node_base and ssh_secure.
6. **The 72 server sets on 26.04,** each by author and reviewer:
   - first the node_base closure;
   - then section 5's classes, so that differences surface early;
   - then the rest.
   - A fix under policy B (if extended) follows the rule as on 24.04: before-check, minimal change, after-check, a 24.04
     re-run, and a reviewer pass.
7. **The puppetserver clone:** Hashman's fix (section 4), then its four sets.
8. **The kubuntu and gnome clones:** the eight desktop sets, with hashman_base's client.
9. **The report:** the approval report with the 26.04 column. Then stop for HQ.

**Lab time.** There is no measured figure for the 26.04 pass, and none is given.
- **What is recorded:** the latest author and reviewer runs of the 90 sets on 24.04 (`duration_s` in
  `checks/results/*/`) add up to 18.48 h of runner time over 95 records. RHEL variants run inside those records are
  included.
- **By the records' node:**

  | node | author | reviewer |
  |---|---:|---:|
  | ubuntu | 8.00 h | 7.81 h |
  | kubuntu | 0.66 h | 0.66 h |
  | puppetserver | 0.27 h | 0.32 h |
  | gnome | 0.17 h | 0.16 h |
  | rhel9 | 0.23 h | 0.22 h |

- **Not measured:**
  - the node builds (clone, upgrade, alignment, snapshot);
  - the toolchain change;
  - the canary;
  - correction rounds.
  Each is recorded when it happens.
- **Constraints:** the lab runs on mains only, with the VPN off, and goes down at every stop.
